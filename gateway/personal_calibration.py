"""Run the shared calibration fixtures on this Mac's active personal LiteLLM."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener
from uuid import uuid4

import yaml
from calibrate_routing import NoRedirect, SCORER_VERSION, answer_outcome

ROOT = Path.home() / ".config/rex"
URL = "http://127.0.0.1:4412"


def private_file(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o077:
        raise ValueError("Missing or insecure local benchmark credential file")
    return path.read_text().strip()


def local_request(path, key, payload=None, session=False, timeout=12):
    headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
    if session:
        headers["x-litellm-session-id"] = str(uuid4())
    req = Request(URL + path, data=json.dumps(payload).encode() if payload is not None else None,
                  headers=headers)
    with build_opener(ProxyHandler({}), NoRedirect()).open(req, timeout=timeout) as response:
        return json.load(response)


def model_ids(key):
    return {row["id"] for row in local_request("/v1/models", key)["data"]}


def pick_cases(cases, full):
    if not cases or len({row["id"] for row in cases}) != len(cases):
        raise ValueError("Benchmark fixtures must have unique identifiers")
    if full:
        return cases
    first = {}
    for row in cases:
        first.setdefault(row["workload"], row)
    return list(first.values())


def claude_environment():
    env = os.environ.copy()
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL",
                 "ANTHROPIC_MODEL", "ANTHROPIC_CUSTOM_HEADERS", "CLAUDE_CODE_EFFORT_LEVEL"):
        env.pop(name, None)
    return env


def verify_school_claude(binary, env):
    auth = subprocess.run([binary, "auth", "status"], env=env, capture_output=True, text=True, timeout=10)
    if auth.returncode:
        return False
    data = json.loads(auth.stdout)
    return (data.get("loggedIn") and data.get("authMethod") == "claude.ai"
            and str(data.get("email", "")).lower().endswith("@uchicago.edu"))


def input_prompt(case):
    return case["prompt"] + "\nReply with strict JSON only, one object with key answer."


def go_attempt(row, case, key, token_cap):
    response = local_request("/v1/chat/completions", key, {
        "model": row["alias"], "messages": [{"role": "user", "content": input_prompt(case)}],
        "max_tokens": token_cap, "num_retries": 0, "disable_fallbacks": True,
    }, session=True, timeout=38)
    choice = response["choices"][0]
    row.update(status=200, reported_model=response.get("model"), finish=choice.get("finish_reason"))
    if row["reported_model"] not in {row["alias"], row["upstream"], "opencode_go/" + row["upstream"]}:
        row.update(outcome="route_mismatch", status="route_mismatch")
    else:
        row["outcome"] = answer_outcome(choice["message"].get("content"), case["answer"], row["finish"])


def claude_attempt(row, case, binary, env, folder):
    proc = subprocess.run([binary, "-p", "--no-session-persistence", "--strict-mcp-config",
                           "--tools", "", "--output-format", "json", "--model", row["alias"],
                           "--effort", "high", input_prompt(case)],
                          env=env, cwd=folder, capture_output=True, text=True, timeout=70)
    try:
        data = json.loads(proc.stdout)
    except ValueError:
        data = {}
    observed = list(data.get("modelUsage", {}))
    row.update(reported_models=observed, requested_effort="high")
    if proc.returncode or data.get("is_error"):
        err = (proc.stderr + " " + str(data.get("result", ""))).lower()
        row.update(status="client_error", outcome=next((x for x in
            ("invalid credential", "rate limit", "not available", "not allowed", "unauthorized", "forbidden")
            if x in err), "claude_client_error"))
    elif observed != [row["upstream"]]:
        row.update(status="route_mismatch", outcome="route_mismatch")
    else:
        row.update(status=200, outcome=answer_outcome(data.get("result"), case["answer"], data.get("stop_reason")))


def collect(fixtures, *, max_output_tokens, full=False, discover_only=False):
    config_path = ROOT / "gateway/runtime/podman-models-native.yaml"
    config = yaml.safe_load(config_path.read_text())
    private = ROOT / "gateway-private"
    go_key = private_file(private / "opencode-key")
    master = json.loads(private_file(private / "secrets.json"))["LITELLM_MASTER_KEY"]
    catalog = model_ids(master)
    go_scope = model_ids(go_key)
    active_routes, not_tested = {}, {}
    for item in config["model_list"]:
        alias = item["model_name"]
        if alias not in catalog:
            continue
        provider, _, upstream = item["litellm_params"]["model"].partition("/")
        if provider == "opencode_go" and alias in go_scope:
            active_routes[alias] = (provider, upstream)
        elif provider == "anthropic" and alias == upstream and "api_key" not in item["litellm_params"]:
            active_routes[alias] = (provider, upstream)
        else:
            not_tested[alias] = "No approved personal benchmark transport for this deployment"
    for alias in catalog - active_routes.keys() - not_tested.keys():
        not_tested[alias] = "Registered outside the deployed file"
    fixture_data = fixtures.read_bytes()
    cases = pick_cases(json.loads(fixture_data), full)
    report = {"profile": "personal-native-litellm", "scorer_version": SCORER_VERSION,
              "fixture_sha256": sha256(fixture_data).hexdigest(), "scope": "full" if full else "screen",
              "cases": [case["id"] for case in cases], "catalog": sorted(catalog),
              "not_tested": not_tested, "results": []}
    if discover_only:
        return report
    claude_models = sorted(alias for alias, (provider, _) in active_routes.items() if provider == "anthropic")
    key = None
    binary = shutil.which("claude")
    if not binary and (Path.home() / ".local/bin/claude").is_file():
        binary = str(Path.home() / ".local/bin/claude")
    env = claude_environment()
    if claude_models:
        try:
            if binary and verify_school_claude(binary, env):
                key = local_request("/key/generate", master, {
                    "models": claude_models, "key_type": "llm_api",
                    "key_alias": "personal-claude-bench-" + uuid4().hex[:10],
                    "duration": "1h",
                })["key"]
                if model_ids(key) != set(claude_models):
                    raise ValueError("Benchmark key scope mismatch")
                env["ANTHROPIC_BASE_URL"] = URL
                env["ANTHROPIC_CUSTOM_HEADERS"] = "x-litellm-api-key: Bearer " + key
            else:
                not_tested.update({alias: "School Claude Code OAuth was not verified" for alias in claude_models})
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            not_tested.update({alias: "Could not establish a scoped Claude Code gateway session" for alias in claude_models})

    def batch(alias, provider, upstream, folder):
        rows = []
        for case in cases:
            row = {"alias": alias, "provider": provider, "upstream": upstream,
                   "case": case["id"], "workload": case["workload"]}
            start = time.monotonic()
            try:
                if provider == "opencode_go":
                    go_attempt(row, case, go_key, max_output_tokens)
                else:
                    claude_attempt(row, case, binary, env, folder)
            except HTTPError as exc:
                row.update(status=exc.code, outcome="gateway_http_error")
            except (OSError, ValueError, KeyError, IndexError, TypeError, subprocess.SubprocessError) as exc:
                row.update(status="request_error", outcome=type(exc).__name__)
            row.update(ms=round(1000 * (time.monotonic() - start)), passed=row.get("outcome") == "pass")
            rows.append(row)
            if row.get("status") in {401, 403, 429, "client_error"}:
                break
        return rows

    try:
        with tempfile.TemporaryDirectory(prefix="personal-calibration-") as folder, ThreadPoolExecutor(6) as pool:
            futures = {pool.submit(batch, alias, provider, upstream, folder): alias
                       for alias, (provider, upstream) in active_routes.items() if alias not in not_tested}
            for f in as_completed(futures):
                rows = f.result()
                report["results"].extend(rows)
                print(f"{futures[f]}: {sum(r['passed'] for r in rows)}/{len(rows)} passed", flush=True)
    finally:
        if key:
            try:
                local_request("/key/delete", master, {"keys": [key]})
            except (OSError, ValueError):
                report["cleanup_note"] = "The Claude benchmark key will expire automatically."
    report["collected_at"] = datetime.now(timezone.utc).isoformat()
    report["results"].sort(key=lambda row: (row["alias"], row["case"]))
    return report
