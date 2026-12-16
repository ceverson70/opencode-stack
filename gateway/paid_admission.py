"""Enforce LiteLLM's configured spend windows on resolved EnMaaS deployments."""

from collections.abc import Mapping
import math

from litellm import BudgetExceededError
from litellm.integrations.custom_logger import CustomLogger
from litellm.litellm_core_utils.core_helpers import (
    bind_budget_reservation_to_callbacks,
    budget_reservation_from_metadata,
)
from litellm.proxy._types import UserAPIKeyAuth
from litellm.proxy.spend_tracking.budget_reservation import (
    get_reserved_counter_keys,
    release_budget_reservation_on_cancel,
    reserve_budget_for_request,
)
from litellm.redis.stores.spend_counters import key_window_counter

from policy import model_is_allowed

_BASE = "https://work-provider.example.invalid"
_BASES = (_BASE, _BASE + "/v1")
_KEYS = {"opencode-native-auto": 250, "opencode-model-testing": 40}
_ROUTE = "/v1/chat/completions"


def _proxy():
    from litellm.proxy import proxy_server
    return proxy_server


def _group_price(router, alias):
    if router is None or not isinstance(alias, str):
        return None
    group = router.registry().group(alias, include_hidden=True)
    if group is None:
        return None
    rates = (group.input_cost_per_token, group.output_cost_per_token)
    if all(isinstance(value, (int, float)) and math.isfinite(value) and value >= 0 for value in rates):
        return rates
    return None


def _budget_counter(auth):
    limit = _KEYS.get(auth.key_alias)
    if limit is None or not auth.token or auth.authenticated_by_custom_auth:
        return None
    for window in auth.budget_limits or ():
        if (isinstance(window, Mapping) and window.get("budget_duration") == "30d"
                and window.get("max_budget") == limit and window.get("reset_at")):
            return key_window_counter(auth.token, "30d")
    return None


def _configuration_matches(deployment, model, base):
    params = deployment.litellm_params
    return model in (params.model, params.model.partition("/")[2]) and isinstance(params.api_base, str) and params.api_base.rstrip("/") == base


def _deny():
    raise BudgetExceededError(current_cost=0, max_budget=0,
                              message="Paid EnMaaS deployment requires an active LiteLLM budget reservation")


class PaidAdmission(CustomLogger):
    def route_enabled(self, alias, key_alias):
        """Return a priced-route hint. Every paid attempt still requires a native hold."""
        rates = _group_price(_proxy().llm_router, alias)
        return key_alias in _KEYS and rates is not None and min(rates) > 0

    async def async_pre_call_deployment_hook(self, kwargs, call_type):
        base = kwargs.get("api_base")
        base = base.rstrip("/") if isinstance(base, str) else None
        model = kwargs.get("model")
        info = kwargs.get("model_info") or {}
        app = _proxy()
        router = app.llm_router
        deployment_id = info.get("id") if isinstance(info, Mapping) else None
        deployment = router.registry().deployment(deployment_id) if router and isinstance(deployment_id, str) else None
        configured_base = deployment.litellm_params.api_base if deployment is not None else None
        configured_base = configured_base.rstrip("/") if isinstance(configured_base, str) else None
        if base not in _BASES and configured_base not in _BASES:
            return None
        if deployment is None or not isinstance(model, str) or not _configuration_matches(deployment, model, base):
            _deny()
        _, _, backend = deployment.litellm_params.model.partition("/")
        alias = deployment.model_name
        rates = _group_price(router, alias)
        if not model_is_allowed(backend) or rates is None:
            _deny()
        if rates == (0, 0) and backend.startswith("rits/"):
            return None
        if min(rates) <= 0 or getattr(call_type, "value", None) != "acompletion":
            _deny()
        logging = kwargs.get("litellm_logging_obj")
        metadata = next(
            (value for name in ("metadata", "litellm_metadata")
             if isinstance(value := kwargs.get(name), dict)
             and isinstance(value.get("user_api_key_auth"), UserAPIKeyAuth)),
            None,
        )
        if logging is None or metadata is None:
            _deny()
        auth = metadata["user_api_key_auth"]
        counter = _budget_counter(auth)
        if (counter is None or alias not in (auth.models or ())
                or kwargs.get("extra_body") or kwargs.get("drop_params")
                or kwargs.get("service_tier") not in (None, "default")
                or kwargs.get("modalities") not in (None, ["text"])
                or kwargs.get("audio") or kwargs.get("web_search_options")
                or any(kwargs.get(field) not in (None, 1) for field in ("n", "best_of"))
                or any(not isinstance(tool, Mapping) or tool.get("type") != "function"
                       for tool in (kwargs.get("tools") or ()))):
            _deny()

        hold = auth.budget_reservation
        route_alias = metadata.get("original_model_group")
        if hold is not None and (hold.get("finalized") or route_alias != alias):
            _deny()
        late_hold = hold is None
        if late_hold:
            if app.prisma_client is None:
                _deny()
            body = {"model": alias, "messages": kwargs.get("messages", [])}
            for field in ("max_tokens", "max_completion_tokens", "tools", "tool_choice", "reasoning_effort", "response_format"):
                if kwargs.get(field) is not None:
                    body[field] = kwargs[field]
            hold = await reserve_budget_for_request(
                request_body=body, route=_ROUTE, llm_router=router, valid_token=auth,
                team_object=None, user_object=None, prisma_client=app.prisma_client,
                user_api_key_cache=app.user_api_key_cache, proxy_logging_obj=app.proxy_logging_obj,
                fail_closed_budget_enforcement=True,
            )
        if (hold is None or counter not in get_reserved_counter_keys(hold)
                or not (hold.get("reserved_cost") or 0) > 0):
            _deny()
        # The SDK binds any auth-time hold before this hook. Expose a late hold to
        # the same native cost callbacks via the current Logging object's metadata.
        metadata["user_api_key_budget_reservation"] = hold
        logging_meta = logging.litellm_params.setdefault("metadata", metadata)
        logging_meta["user_api_key_budget_reservation"] = hold
        if late_hold:
            hold["rex_resolved_deployment"] = True
        bind_budget_reservation_to_callbacks(logging.litellm_params)
        return None

    async def async_log_failure_event(self, kwargs, response_obj, start_time, end_time):
        params = kwargs.get("litellm_params") or {}
        for name in ("metadata", "litellm_metadata"):
            metadata = params.get(name)
            if isinstance(metadata, Mapping):
                hold = budget_reservation_from_metadata(metadata)
                if hold is not None and hold.get("rex_resolved_deployment") is True:
                    # Keep the native input-cost floor if transport failed mid-flight.
                    await release_budget_reservation_on_cancel(hold)
                    return


admission = PaidAdmission()
