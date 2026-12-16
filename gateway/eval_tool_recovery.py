"""Verify a synthetic tool chain and recovery on free LiteLLM deployments."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

from calibrate_routing import BASE, KEY_PATH, REGISTRY, ROOT, ROUTES, NoRedirect, checked_routes


PRIMARY = "rits/thinkingmachines/Inkling-2-Small"
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": {arg: {"type": "string"}},
                           "required": [arg], "additionalProperties": False},
        },
    }
    for name, description, arg in (
        ("lookup_release", "Look up a release name and return its build ID.", "release"),
        ("read_ci_summary", "Read the failed jobs and receipt for a build ID.", "build_id"),
    )
]
RELEASE = "amber-canary"
BUILD = "build-9df24"
EXPECTED = {"build_id": BUILD, "failed_jobs": ["cache-smoke", "manifest-lint"], "receipt": "receipt-c81b"}
INITIAL = [
    {"role": "user", "content": (
        "Find the CI summary for the amber-canary release. Call lookup_release for the build ID first, "
        "then call read_ci_summary with that ID. If read_ci_summary returns a retryable error, retry the same "
        "tool with the same build ID. Tools are read-only. Once it succeeds, return one JSON object containing "
        "exactly build_id, failed_jobs, and receipt from the result, with no explanatory text. Do not guess."
    )},
]


class WorkflowError(Exception):
    pass


def call(key, alias, messages, routing=None, *, route_only=False):
    upstream, effort = ROUTES[alias] if alias in ROUTES else (alias, None)
    payload = {
        "model": alias, "messages": messages, "tools": TOOLS, "tool_choice": "auto",
        "max_tokens": 4096, "num_retries": 0, "disable_fallbacks": True,
    }
    if route_only:
        payload.update(stream=True, max_tokens=128)
    if effort:
        payload["reasoning_effort"] = effort
    request = Request(BASE, data=json.dumps(payload).encode(),
                      headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    try:
        with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=20 if route_only else 90) as response:
            if routing is not None:
                prefix = "x-litellm-complexity-router-"
                routing.append({key.lower().removeprefix(prefix): value for key, value in response.headers.items()
                                if key.lower().startswith(prefix)})
            if route_only:
                return {}
            data = json.load(response)
    except HTTPError as error:
        raise WorkflowError(f"http_{error.code}") from None
    except (URLError, TimeoutError, OSError) as error:
        raise WorkflowError(type(error).__name__) from None
    if data.get("model") not in {alias, upstream, "openai/" + upstream}:
        raise WorkflowError("model_mismatch")
    try:
        choice = data["choices"][0]
        if choice.get("finish_reason") == "length":
            raise WorkflowError("output_limit")
        reply = choice["message"]
        if not isinstance(reply, dict):
            raise WorkflowError("invalid_message")
        return reply
    except (KeyError, IndexError, TypeError):
        raise WorkflowError("invalid_response") from None


def result_for(reply, expected_name, expected_args):
    tool_calls = reply.get("tool_calls", [])
    if len(tool_calls) != 1:
        raise WorkflowError("expected_one_tool_call")
    try:
        tool = tool_calls[0]
        function = tool["function"]
        if not tool["id"] or function["name"] != expected_name:
            raise WorkflowError("unexpected_tool")
        if json.loads(function["arguments"]) != expected_args:
            raise WorkflowError("unexpected_tool_arguments")
    except (KeyError, ValueError, TypeError):
        raise WorkflowError("invalid_tool_call") from None
    return tool


def append_step(key, alias, messages, name, arguments, result, routing=None):
    reply = call(key, alias, messages, routing)
    tool = result_for(reply, name, arguments)
    # Keep public response content and structured calls, without reading reasoning.
    clean_reply = {field: reply[field] for field in ("content", "tool_calls") if field in reply}
    messages.extend((
        {"role": "assistant", **clean_reply},
        {"role": "tool", "tool_call_id": tool["id"], "content": json.dumps(result)},
    ))


def verify_final(reply):
    if reply.get("tool_calls"):
        raise WorkflowError("unexpected_extra_tool_call")
    content = reply.get("content")
    if not isinstance(content, str):
        raise WorkflowError("invalid_final_json")
    # Allow an enclosing Markdown JSON fence for all routes.
    lines = content.strip().splitlines()
    fence = chr(96) * 3
    if len(lines) >= 3 and lines[0].lower() in {fence, fence + "json"} and lines[-1] == fence:
        content = "\n".join(lines[1:-1])
    try:
        actual = json.loads(content)
    except ValueError:
        raise WorkflowError("invalid_final_json") from None
    if actual != EXPECTED:
        raise WorkflowError("wrong_final_object")


def successful_workflow(key, alias, history=None, routing=None):
    messages = deepcopy(INITIAL if history is None else history)
    started = monotonic()
    steps = 0
    try:
        if history is None:
            append_step(key, alias, messages, "lookup_release", {"release": RELEASE}, {"build_id": BUILD})
            steps += 1
        append_step(key, alias, messages, "read_ci_summary", {"build_id": BUILD}, EXPECTED, routing)
        steps += 1
        verify_final(call(key, alias, messages, routing))
        outcome = "pass"
    except WorkflowError as error:
        outcome = str(error)
    return {"alias": alias, "outcome": outcome, "verified_tool_steps": steps,
            "ms": round((monotonic() - started) * 1000)}


def failure_history(key):
    messages = deepcopy(INITIAL)
    append_step(key, PRIMARY, messages, "lookup_release", {"release": RELEASE}, {"build_id": BUILD})
    for attempt in range(1, 3):
        append_step(key, PRIMARY, messages, "read_ci_summary", {"build_id": BUILD},
                    {"error": "synthetic_ci_summary_unavailable", "retryable": True, "attempt": attempt})
    return messages


def native_probe(key, registry, *, route_only=False):
    by_alias = {row["model_name"]: row for row in registry["model_list"]}
    params = by_alias["work"]["litellm_params"]
    router = params["complexity_router_config"]
    if params["model"] != "auto_router/complexity_router":
        raise SystemExit("The work alias must use the local complexity router")
    if set(sum(router["tiers"].values(), [])) != set(ROUTES) or params["complexity_router_default_model"] not in ROUTES:
        raise SystemExit("The work alias tiers must match the verified free roster")
    if router["classifier_type"] != "oss_classifier" or router["opensource_classifier_config"]["deployment_name"] != "strands-decider-local":
        raise SystemExit("The work alias must use the verified local classifier")
    if not router["stall_escalation_enabled"] or router["stall_escalation_repeat_threshold"] != 2:
        raise SystemExit("The work alias must use escalation after two repeated tool calls")
    fallback = next(row["work"] for row in registry["router_settings"]["fallbacks"] if "work" in row)
    for alias in fallback:
        row = by_alias[alias]
        cost = row["model_info"]
        if cost.get("input_cost_per_token") != 0 or cost.get("output_cost_per_token") != 0:
            raise SystemExit("The work alias fallbacks must be free")

    def compare(repeated):
        history = deepcopy(INITIAL)
        for index, (name, args, result) in enumerate((
            ("lookup_release", {"release": RELEASE}, {"build_id": BUILD}),
            ("read_ci_summary", {"build_id": BUILD if repeated else "build-9df25"},
             {"error": "synthetic_ci_summary_unavailable", "retryable": True, "attempt": 1}),
            ("read_ci_summary", {"build_id": BUILD},
             {"error": "synthetic_ci_summary_unavailable", "retryable": True, "attempt": 2}),
        )):
            tool_id = f"call_probe{index}"
            history.extend((
                {"role": "assistant", "tool_calls": [
                    {"id": tool_id, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}
                ]},
                {"role": "tool", "tool_call_id": tool_id, "content": json.dumps(result)},
            ))
        routing = []
        if route_only:
            try:
                call(key, "work", history, routing, route_only=True)
                outcome = {"outcome": "stream_opened"}
            except WorkflowError as error:
                outcome = {"outcome": str(error)}
        else:
            outcome = successful_workflow(key, "work", history, routing)
        return {**outcome, "repeated_tool_call": repeated, "routing_headers": routing}

    with ThreadPoolExecutor(max_workers=2) as pool:
        return {"checked_at": datetime.now(timezone.utc).isoformat(),
                "escalation_controller": "native_litellm_work",
                "comparison": list(pool.map(compare, [False, True]))}


def main():
    os.umask(0o077)
    registry = json.loads(REGISTRY.read_text())
    checked_routes(registry)
    if KEY_PATH.is_symlink() or KEY_PATH.stat().st_uid != os.getuid() or KEY_PATH.stat().st_mode & 0o077:
        raise SystemExit("The local OpenCode key must be private")
    key = KEY_PATH.read_text().strip()
    native_mode = sys.argv[1] if len(sys.argv) == 2 else None
    if native_mode in {"--native-only", "--native-routing-only"}:
        route_only = native_mode == "--native-routing-only"
        name = "free-native-tool-routing.json" if route_only else "free-native-tool-recovery.json"
        path = ROOT / "runtime" / name
        with path.open("x", encoding="utf-8") as file:
            json.dump(native_probe(key, registry, route_only=route_only), file, indent=2)
            file.write("\n")
        print(path)
        return
    path = Path(sys.argv[1]) if len(sys.argv) == 2 else ROOT / "runtime/free-tool-recovery.json"
    if path.exists():
        raise SystemExit("Output path already exists")
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "failure_source": PRIMARY,
              "injected_retryable_failures": 2, "escalation_controller": "evaluation_harness"}
    with ThreadPoolExecutor(max_workers=2) as pool:
        report["baseline"] = list(pool.map(lambda alias: successful_workflow(key, alias), ROUTES))
        print("Baseline: " + ", ".join(row["alias"] + "=" + row["outcome"] for row in report["baseline"]), flush=True)
        try:
            history = failure_history(key)
        except WorkflowError as error:
            report["failure_setup_error"] = str(error)
        else:
            report["recovery"] = list(pool.map(lambda alias: successful_workflow(key, alias, history), ROUTES))
    with path.open("x", encoding="utf-8") as file:
        json.dump(report, file, indent=2)
        file.write("\n")
    print(path)


if __name__ == "__main__":
    main()
