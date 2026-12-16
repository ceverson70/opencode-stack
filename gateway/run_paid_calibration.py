"""Run the paid calibration roster on a temporary loopback LiteLLM proxy."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import time
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener

from calibrate_routing import FIXTURES, MAX_OUTPUT_TOKENS, REGISTRY, REQUEST_TIMEOUT_S, ROOT, NoRedirect, trial

RUNTIME = ROOT / "runtime"
CREDENTIALS = Path.home() / "Library/Application Support/OpenCode Gateway"
BASELINE = RUNTIME / "routing-calibration-baseline.json"
OUTPUT = RUNTIME / "routing-calibration-paid.json"
FOLLOWUP = RUNTIME / "routing-calibration-paid-json-check.json"
FORMATS = {
    "gemini-3.8-flash": {"type": "json_object"},
    "claude-sonnet-5-5": {"type": "json_schema", "json_schema": {"name": "benchmark_answer", "strict": True,
        "schema": {"type": "object", "properties": {"answer": {"type": "array", "items": {}}},
                   "required": ["answer"], "additionalProperties": False}}},
}


def private_text(path):
    if path.is_symlink() or path.stat().st_uid != os.getuid() or path.stat().st_mode & 0o077:
        raise ValueError("Gateway credentials must be private")
    return path.read_text().strip()


def get_json(base, path, key):
    request = Request(base + path, headers={"Authorization": "Bearer " + key})
    with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=5) as response:
        return json.load(response)


def benchmark_models(registry):
    models = [row for row in registry["model_list"] if row["model_info"].get("blocked") is True]
    for row in models:
        params, info = row["litellm_params"], row["model_info"]
        provider, upstream = params["model"].split("/", 1)
        allowed_url = {"openai": "https://work-provider.example.invalid/v1", "anthropic": "https://work-provider.example.invalid"}
        if (row["model_name"] != upstream or params["api_base"] != allowed_url.get(provider)
                or params["api_key"] != "os.environ/ENMAAS_KEY"
                or not all(info[field] > 0 for field in ("input_cost_per_token", "output_cost_per_token"))):
            raise ValueError("Paid deployment is outside the approved benchmark roster")
        info["blocked"] = False
    return models


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-json", action="store_true", help="Recheck the two routes with systematic format failures")
    args = parser.parse_args()
    target = FOLLOWUP if args.check_json else OUTPUT
    if target.exists():
        raise SystemExit("The paid benchmark output already exists")
    baseline = json.loads((OUTPUT if args.check_json else BASELINE).read_text())
    raw_fixtures = FIXTURES.read_bytes()
    cases = json.loads(raw_fixtures)
    if (sha256(raw_fixtures).hexdigest() != baseline["fixture_sha256"] or len(cases) != 20
            or baseline["max_output_tokens"] != MAX_OUTPUT_TOKENS or baseline["request_timeout_s"] != REQUEST_TIMEOUT_S):
        raise ValueError("Benchmark differs from the frozen baseline")
    registry = json.loads(REGISTRY.read_text())
    models = benchmark_models(registry)
    configured_models = models
    aliases = {row["model_name"] for row in models}
    provider_keys = json.loads(private_text(CREDENTIALS / "litellm.json"))
    master = provider_keys["LITELLM_MASTER_KEY"]
    key = private_text(CREDENTIALS / "opencode-model-testing.key")
    info = get_json("http://127.0.0.1:4412", "/key/info?" + urlencode({"key": key}), master)["info"]
    if (info["key_alias"] != "opencode-model-testing" or set(info["models"]) != aliases or len(aliases) != 13
            or not any(row["max_budget"] == 40 and row["budget_duration"] == "30d" for row in info["budget_limits"])):
        raise ValueError("Testing key must have the exact paid roster and $40 monthly budget")
    if args.check_json:
        models = [row for row in models if row["model_name"] in FORMATS]
        prior_pairs = {(row["alias"], row["case"]) for row in baseline["results"] if row["status"] != 200}
        models.extend(row for row in benchmark_models(json.loads(REGISTRY.read_text()))
                      if row["model_name"] == "gpt-6-luna" and any(pair[0] == "gpt-6-luna" for pair in prior_pairs))
    else:
        prior_pairs = set()
    active_aliases = {row["model_name"] for row in models}
    jobs = [(row, case) for case in cases for row in models
            if not args.check_json or row["model_name"] in FORMATS or (row["model_name"], case["id"]) in prior_pairs]
    estimate = sum(
        Decimal(str(row["model_info"]["input_cost_per_token"])) * 1024
        + Decimal(str(row["model_info"]["output_cost_per_token"])) * MAX_OUTPUT_TOKENS
        for row, _ in jobs
    )
    if estimate + Decimal(str(info["spend"])) > 40:
        raise ValueError("Configured token-rate estimate exceeds remaining testing headroom")

    provider_keys["ENMAAS_KEY"] = subprocess.run(
        ["/usr/bin/security", "find-generic-password", "-s", "enmaas-api-key", "-a", "ceverson", "-w",
         str(Path.home() / "Library/Keychains/login.keychain-db")],
        capture_output=True, check=True, text=True, timeout=15,
    ).stdout.strip()

    config = {
        "general_settings": registry["general_settings"],
        "litellm_settings": {"num_retries": 0, "set_verbose": False},
        "model_list": configured_models,
    }
    if config["general_settings"].get("fail_closed_budget_enforcement") is not True:
        raise ValueError("LiteLLM fail-closed budget enforcement is required")
    with socket.socket() as binding:
        binding.bind(("127.0.0.1", 0))
        port = binding.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    with tempfile.TemporaryDirectory(prefix="paid-calibration-", dir=RUNTIME) as work:
        config_path = Path(work) / "litellm.json"
        config_path.write_text(json.dumps(config))
        logs = Path(work) / "proxy.log"
        env = {**os.environ, **provider_keys, "LITELLM_SALT_KEY": master, "LITELLM_LOCAL_MODEL_COST_MAP": "True"}
        with logs.open("w") as log:
            proxy = subprocess.Popen(
                [str(RUNTIME / "litellm-venv/bin/litellm"), "--config", str(config_path),
                 "--host", "127.0.0.1", "--port", str(port)],
                stdout=log, stderr=subprocess.STDOUT, env=env,
            )
        try:
            for _ in range(60):
                if proxy.poll() is not None:
                    raise RuntimeError(f"Temporary LiteLLM exited with status {proxy.returncode}")
                try:
                    live = get_json(base, "/v1/models", key)
                except (OSError, ValueError):
                    time.sleep(1)
                    continue
                if {row["id"] for row in live["data"]} == aliases:
                    break
                time.sleep(1)
            else:
                raise RuntimeError("Temporary LiteLLM did not expose the approved roster")
            print(f"Paid benchmark started for {len(active_aliases)} models and {len(jobs)} requests", flush=True)
            rows = []
            with ThreadPoolExecutor(max_workers=12) as pool:
                pending = [
                    pool.submit(trial, key, row["model_name"], case, endpoint=base + "/v1/chat/completions",
                                deployment=(row["model_name"], row["litellm_params"].get("reasoning_effort")),
                                response_format=FORMATS.get(row["model_name"]) if args.check_json else None)
                    for row, case in jobs
                ]
                for count, future in enumerate(as_completed(pending), 1):
                    rows.append(future.result())
                    if count % 20 == 0 or count == len(pending):
                        print(f"Collected {count}/{len(pending)} paid results", flush=True)
            fingerprint = {
                row["model_name"]: sha256(json.dumps(row["litellm_params"], sort_keys=True).encode()).hexdigest()
                for row in models
            }
            result = {**baseline, "collected_at": datetime.now(timezone.utc).isoformat(),
                      "reused_aliases": sorted(baseline["deployment_fingerprints"]),
                      "deployment_fingerprints": {**baseline["deployment_fingerprints"], **fingerprint},
                      "paid_aliases": sorted(aliases), "testing_budget_usd": 40,
                      "estimated_uncached_input_and_output_usd": str(estimate),
                      "results": sorted([*baseline["results"], *rows], key=lambda row: (row["case"], row["alias"]))}
            if args.check_json:
                result = {"fixture_sha256": baseline["fixture_sha256"],
                          "request_timeout_s": REQUEST_TIMEOUT_S, "max_output_tokens": MAX_OUTPUT_TOKENS,
                          "response_formats": FORMATS, "results": rows}
            with target.open("x") as handle:
                json.dump(result, handle, indent=2)
                handle.write("\n")
            print(target, flush=True)
        finally:
            proxy.terminate()
            try:
                proxy.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proxy.kill()
                proxy.wait()


if __name__ == "__main__":
    main()
