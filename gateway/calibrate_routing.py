"""Collect matched routing outcomes from the configured free LiteLLM deployments."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


ROOT = Path(__file__).resolve().parent
BASE = "http://127.0.0.1:4412/v1/chat/completions"
FIXTURES = ROOT / "routing-calibration-fixtures.json"
KEY_PATH = Path.home() / "Library/Application Support/OpenCode Gateway/opencode-native-auto.key"
REGISTRY = ROOT / "litellm.json"
MAX_OUTPUT_TOKENS = 12288
REQUEST_TIMEOUT_S = 150
SCORER_VERSION = 1
ROUTES = {
    "enmaas-muse-spark-open-xhigh": ("rits/meta-models/Muse-Spark-Open-816B-A42B-NVFP4", "xhigh"),
    "rits/thinkingmachines/Inkling-2-Small": ("rits/thinkingmachines/Inkling-2-Small", None),
    "enmaas-glm-5-3-high": ("rits/zai-org/glm-5-3", "high"),
    "enmaas-glm-5-3-max": ("rits/zai-org/glm-5-3", "max"),
}


DEFAULT_JSON_MODE_ROUTES = (
    "rits/thinkingmachines/Inkling-2-Small",
    "enmaas-glm-5-3-high",
    "enmaas-glm-5-3-max",
)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def checked_routes(registry):
    target = {row["model_name"]: row for row in registry["model_list"]}
    for alias, (upstream, effort) in ROUTES.items():
        route = target[alias]
        params, metadata = route["litellm_params"], route["model_info"]
        if (params["model"] != "openai/" + upstream
                or params.get("api_base") != "https://work-provider.example.invalid/v1"
                or params.get("reasoning_effort") != effort
                or metadata.get("blocked")
                or metadata.get("input_cost_per_token") != 0
                or metadata.get("output_cost_per_token") != 0):
            raise ValueError(f"Calibration route is outside the verified free configuration: {alias}")
    return {
        alias: sha256(json.dumps(target[alias]["litellm_params"], sort_keys=True).encode()).hexdigest()
        for alias in ROUTES
    }


def answer_outcome(content, expected, finish):
    if not content or not content.strip():
        return "output_limit" if finish == "length" else "empty_output"
    try:
        answer = json.loads(content)
    except ValueError:
        return "output_limit" if finish == "length" else "invalid_json"
    if not isinstance(answer, dict) or set(answer) != {"answer"}:
        return "invalid_envelope"
    # Canonical JSON comparison keeps booleans distinct from integer values.
    if json.dumps(answer["answer"], sort_keys=True) == json.dumps(expected, sort_keys=True):
        return "pass"
    return "wrong_answer"


def trial(token, alias, fixture, *, max_output_tokens=MAX_OUTPUT_TOKENS, json_mode=False,
          endpoint=BASE, deployment=None, response_format=None):
    upstream, effort = ROUTES[alias] if deployment is None else deployment
    payload = {
        "model": alias,
        "messages": [{
            "role": "user",
            "content": fixture["prompt"] + "\nReply with strict JSON only, one object with key answer.",
        }],
        "max_tokens": max_output_tokens,
        "num_retries": 0,
        "disable_fallbacks": True,
    }
    if effort:
        payload["reasoning_effort"] = effort
    if response_format is not None:
        payload["response_format"] = response_format
    elif json_mode:
        payload["response_format"] = {"type": "json_object"}
    req = Request(endpoint, data=json.dumps(payload).encode(), headers={
        "Authorization": "Bearer " + token, "Content-Type": "application/json",
    })
    row = {"alias": alias, "expected_upstream": upstream, "reasoning_effort": effort or "provider default",
           "case": fixture["id"], "group": fixture["group"], "workload": fixture["workload"],
           "evaluated_at": datetime.now(timezone.utc).isoformat()}
    started = time.monotonic()
    try:
        with build_opener(ProxyHandler({}), NoRedirect()).open(req, timeout=REQUEST_TIMEOUT_S) as response:
            outcome = json.load(response)
            row["status"] = response.status
        choice = outcome["choices"][0]
        reported = outcome.get("model") or ""
        row.update(reported_model=reported, finish=choice.get("finish_reason"))
        if reported not in {alias, upstream, "openai/" + upstream, "anthropic/" + upstream}:
            row["status"] = "route_mismatch"
        else:
            row["outcome"] = answer_outcome(choice["message"].get("content"), fixture["answer"], row["finish"])
            row["pass"] = row["outcome"] == "pass"
        row["usage"] = {key: count for key, count in (outcome.get("usage") or {}).items()
                        if key in {"prompt_tokens", "completion_tokens", "total_tokens",
                                   "cache_read_input_tokens", "cache_creation_input_tokens"} and type(count) is int}
        details = (outcome.get("usage") or {}).get("prompt_tokens_details") or {}
        row["usage"].update({key: details[key] for key in ("cached_tokens", "cache_creation_tokens")
                             if type(details.get(key)) is int})
    except HTTPError as error:
        row["status"] = error.code
    except (OSError, URLError, ValueError, KeyError, IndexError, TypeError) as error:
        row["status"] = type(error).__name__
    row["ms"] = round((time.monotonic() - started) * 1000)
    return row


def reusable_results(previous, cases, contract, fingerprints, json_models):
    if not previous or any(previous.get(key) != value for key, value in contract.items()):
        return {}
    prior_fingerprints = previous.get("deployment_fingerprints", {})
    prior_json = set(previous.get("structured_json_models", []))
    grouped = {alias: [] for alias in fingerprints}
    for row in previous.get("results", []):
        if row["alias"] in grouped:
            grouped[row["alias"]].append(row)
    expected = {case["id"] for case in cases}
    return {
        alias: [{"evaluated_at": previous.get("collected_at"), **row} for row in rows]
        for alias, rows in grouped.items()
        if prior_fingerprints.get(alias) == fingerprints[alias]
        and (alias in prior_json) == (alias in json_models)
        and len(rows) == len(expected)
        and {row["case"] for row in rows} == expected
        and all(row["status"] == 200 and type(row.get("pass")) is bool for row in rows)
    }


def collect(fixtures=FIXTURES, *, max_output_tokens=MAX_OUTPUT_TOKENS, json_models=DEFAULT_JSON_MODE_ROUTES,
            previous=None):
    registry = REGISTRY.read_bytes()
    fingerprints = checked_routes(json.loads(registry))
    registry_hash = sha256(registry).hexdigest()
    fixture_data = fixtures.read_bytes()
    cases = json.loads(fixture_data)
    if len({case["id"] for case in cases}) != len(cases) or not cases:
        raise ValueError("Calibration fixture identifiers must be unique")
    contract = {"scorer_version": SCORER_VERSION, "max_output_tokens": max_output_tokens,
                "request_timeout_s": REQUEST_TIMEOUT_S, "fixture_sha256": sha256(fixture_data).hexdigest()}
    if previous and previous.get("version") == 3 and previous.get("gateway_config_sha256") == registry_hash:
        # The v3 run predates per-deployment fingerprints and used this exact registry.
        previous = {**previous, "deployment_fingerprints": fingerprints, "scorer_version": 1}
    reused = reusable_results(previous, cases, contract, fingerprints, json_models)
    rows = [row for batch in reused.values() for row in batch]
    remaining = ROUTES.keys() - reused.keys()
    if remaining:
        if not KEY_PATH.is_file() or KEY_PATH.is_symlink() or KEY_PATH.stat().st_mode & 0o077:
            raise ValueError("OpenCode virtual key file is unavailable or has unsafe permissions")
        key = KEY_PATH.read_text().strip()
        # Interleave deployments per task to limit time-of-run effects.
        with ThreadPoolExecutor(max_workers=8) as pool:
            pending = [
                pool.submit(trial, key, alias, case, max_output_tokens=max_output_tokens, json_mode=alias in json_models)
                for case in cases for alias in ROUTES if alias in remaining
            ]
            for count, future in enumerate(as_completed(pending), 1):
                rows.append(future.result())
                if count % 10 == 0 or count == len(pending):
                    print(f"Collected {count}/{len(pending)} new results", flush=True)
    print(f"Reused {len(reused)} completed deployment results", flush=True)
    return {"version": 4, "collected_at": datetime.now(timezone.utc).isoformat(),
            "harness": "LiteLLM direct Chat Completions, synthetic JSON outcomes",
            **contract, "structured_json_models": sorted(set(json_models)),
            "gateway_config_sha256": registry_hash, "deployment_fingerprints": fingerprints,
            "reused_aliases": sorted(reused), "held_out_groups": ["release", "search"],
            "results": sorted(rows, key=lambda row: (row["case"], row["alias"]))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--personal", action="store_true",
                        help="Use the active native LiteLLM catalog on this Mac, not the work profile")
    parser.add_argument("--personal-full", action="store_true", help="Run all fixtures in personal mode")
    parser.add_argument("--discover-only", action="store_true", help="List the personal catalog without inference")
    parser.add_argument("--fixtures", type=Path, default=FIXTURES)
    parser.add_argument("--max-output-tokens", type=int, default=MAX_OUTPUT_TOKENS)
    format_options = parser.add_mutually_exclusive_group()
    format_options.add_argument("--json-model", choices=ROUTES, action="append",
                                help="Override the verified JSON-mode route list")
    format_options.add_argument("--prompt-json-only", action="store_true",
                                help="Ask all routes for JSON in the prompt alone")
    parser.add_argument("--resume-from", type=Path, help="Reuse comparable completed deployment results")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    if args.output.exists():
        parser.error("Output already exists. Use a new path for each measured run.")
    if args.max_output_tokens < 1:
        parser.error("--max-output-tokens must be positive")
    json_models = () if args.prompt_json_only else args.json_model or DEFAULT_JSON_MODE_ROUTES
    previous = json.loads(args.resume_from.read_text()) if args.resume_from else None
    if args.personal:
        from personal_calibration import collect as collect_personal
        if args.resume_from or args.json_model or args.prompt_json_only:
            parser.error("Work-profile resume and JSON-mode overrides do not apply to personal runs")
        cap = min(args.max_output_tokens, 1024)
        results = collect_personal(args.fixtures, max_output_tokens=cap, full=args.personal_full,
                                   discover_only=args.discover_only)
    else:
        if args.personal_full or args.discover_only:
            parser.error("--personal-full and --discover-only require --personal")
        results = collect(args.fixtures, max_output_tokens=args.max_output_tokens, json_models=json_models,
                          previous=previous)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(results, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(args.output)


if __name__ == "__main__":
    main()
