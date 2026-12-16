import asyncio
from importlib.util import find_spec
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch
import warnings

if find_spec("litellm") is None:
    raise unittest.SkipTest("Run paid admission tests with the installed LiteLLM venv")

import litellm
from litellm.proxy._types import UserAPIKeyAuth
from litellm.redis.stores.spend_counters import key_window_counter

from paid_admission import PaidAdmission

_BASE = "https://work-provider.example.invalid/v1"
_PAID = "gpt-6.2-astra"
_FREE = "rits/zai-org/glm-5-3"
_TEST = "opencode-model-testing"
_PROD = "opencode-native-auto"


def deployment(alias, name, answer, rate):
    return {
        "model_name": alias,
        "litellm_params": {"model": "openai/" + name, "mock_response": answer,
                           "api_base": _BASE, "api_key": "fixture-never-transmitted"},
        "model_info": {"input_cost_per_token": rate, "output_cost_per_token": rate,
                       "cache_creation_input_token_cost": rate, "cache_read_input_token_cost": rate},
    }


class PaidAdmissionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.gate = PaidAdmission()
        self.router = litellm.Router(
            model_list=[deployment("first-free", _FREE, "forced failure", 0),
                        deployment("paid-fallback", _PAID, "paid fixture", 0.000018),
                        deployment("free-recovery", _FREE, "free recovery", 0)],
            num_retries=0, fallbacks=[{"first-free": ["paid-fallback", "free-recovery"]}],
        )
        proxy = SimpleNamespace(llm_router=self.router, prisma_client=object(),
                                user_api_key_cache=object(), proxy_logging_obj=object())
        mocked_proxy = patch("paid_admission._proxy", return_value=proxy)
        mocked_proxy.start()
        self.addCleanup(mocked_proxy.stop)
        callback = patch.object(litellm, "callbacks", [self.gate])
        callback.start()
        self.addCleanup(callback.stop)

    def auth(self, alias=_PROD, cap=250, models=("paid-fallback",)):
        return UserAPIKeyAuth(token="a" * 64, key_alias=alias, models=list(models),
                              budget_limits=[{"budget_duration": "30d", "max_budget": cap,
                                              "reset_at": "2027-01-01T00:00:00+00:00"}])

    async def send(self, model, auth=None, **options):
        metadata = {"user_api_key_auth": auth} if auth else {}
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            return await self.router.acompletion(
                model=model, messages=[{"role": "user", "content": "Fixture only"}],
                metadata=metadata, **options,
            )

    async def test_reserves_with_selected_configured_price_and_budget(self):
        auth = self.auth()
        counter = key_window_counter(auth.token, "30d")
        hold = {"reserved_cost": 0.001, "entries": [{"counter_key": counter}]}
        reserve = AsyncMock(return_value=hold)
        with patch("paid_admission.reserve_budget_for_request", reserve):
            response = await self.send("paid-fallback", auth, max_tokens=20)
        self.assertEqual(response.choices[0].message.content, "paid fixture")
        bound = reserve.call_args.kwargs
        self.assertEqual(bound["request_body"]["model"], "paid-fallback")
        self.assertEqual(bound["request_body"]["max_tokens"], 20)
        self.assertTrue(bound["fail_closed_budget_enforcement"])
        self.assertTrue(hold.get("callback_bound"))

    async def test_unavailable_reservation_denies_paid_and_fallback_recovers_free(self):
        reserve = AsyncMock(return_value=None)
        with patch("paid_admission.reserve_budget_for_request", reserve):
            with self.assertRaisesRegex(litellm.BudgetExceededError, "active LiteLLM budget reservation"):
                await self.send("paid-fallback", self.auth())
            response = await self.send("first-free", self.auth(), mock_testing_fallbacks=True)
        self.assertEqual(response.choices[0].message.content, "free recovery")

    async def test_zero_price_route_keeps_working_without_a_paid_scope(self):
        response = await self.send("free-recovery")
        self.assertEqual(response.choices[0].message.content, "free recovery")

    async def test_wrong_key_alias_budget_or_model_denied_before_reserve(self):
        for auth in (self.auth(alias="unscoped"), self.auth(alias=_TEST, cap=250),
                     self.auth(models=("first-free",))):
            reserve = AsyncMock()
            with patch("paid_admission.reserve_budget_for_request", reserve):
                with self.assertRaises(litellm.BudgetExceededError):
                    await self.send("paid-fallback", auth)
            reserve.assert_not_awaited()

    async def test_native_counter_reserves_once_under_concurrency_and_reconciles(self):
        from litellm.proxy import proxy_server
        from litellm.proxy.spend_tracking.budget_reservation import reconcile_budget_reservation

        alias = "paid-fallback"
        counter = key_window_counter("a" * 64, "30d")
        store = proxy_server.spend_counter_store
        # A 128-output fixture needs about $0.0025. Two holds cannot fit in $0.0035.
        await store.set(counter, 249.9965)

        async def submit():
            auth = self.auth()
            try:
                await self.send(alias, auth, max_tokens=128)
            except litellm.BudgetExceededError:
                return None
            return auth.budget_reservation

        try:
            holds = [item for item in await asyncio.gather(submit(), submit()) if item is not None]
            self.assertEqual(len(holds), 1)
            self.assertTrue(holds[0]["callback_bound"])
            await reconcile_budget_reservation(holds[0], actual_cost=0.001)
            self.assertTrue(holds[0]["finalized"])
            spend, _ = await store.read(counter)
            self.assertAlmostEqual(float(spend), 249.9975)
        finally:
            store.delete_local(counter)
