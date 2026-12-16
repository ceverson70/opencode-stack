"""Measure free LiteLLM routes on matched synthetic repository contexts."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path

from calibrate_routing import (
    BASE, DEFAULT_JSON_MODE_ROUTES, KEY_PATH, REGISTRY, REQUEST_TIMEOUT_S, ROOT, ROUTES,
    checked_routes, trial,
)


CAP = 8192
TASKS = (
    {
        "id": "release-precedence",
        "group": "release",
        "workload": "long_context",
        "files": (
            ("release/selection.py", """def choose(override, selected, profiles):
    if selected not in profiles:
        raise ValueError("unknown profile")
    profile = profiles[selected]
    timeout = override if override is not None else profile["timeout"]
    return [timeout, profile["parallelism"], profile["artifact_dir"]]
"""),
            ("release/profiles.json", """{
  "preview": {"timeout": 27, "parallelism": 5, "artifact_dir": "outputs/preview"},
  "stable": {"timeout": 65, "parallelism": 12, "artifact_dir": "outputs/stable"}
}
"""),
            ("notes/release-handoff.md", """The current ticket selects the preview profile. Preserve preview parallelism and the preview artifact directory. A timeout of zero is a real override because it disables this watchdog. Use no override for the next run.
"""),
            ("tickets/current-release.md", """Latest correction after the handoff. Set the timeout override to zero. Keep the selected profile and its other settings. Use the actual return shape of release/selection.py.
"""),
        ),
        "question": "What exact array does choose return for the current ticket after applying the latest correction?",
        "answer": [0, 5, "outputs/preview"],
    },
    {
        "id": "shipping-migration",
        "group": "shipping",
        "workload": "long_context",
        "files": (
            ("warehouse/loader.py", """def assignments(source, aliases, priority):
    selected = {}
    for event in source:
        bay = aliases.get(event["bay"], event["bay"])
        if not event["enabled"]:
            continue
        item = selected.get(bay)
        if item is None or priority[event["source"]] > priority[item["source"]]:
            selected[bay] = event
    return [[bay, selected[bay]["batch"]] for bay in sorted(selected)]
"""),
            ("warehouse/migration.json", """{
  "bay_aliases": {"north-old": "A2", "annex": "C7"},
  "priority": {"manifest": 1, "manual": 3, "scanner": 2}
}
"""),
            ("warehouse/events.json", """[
  {"bay":"north-old","source":"manifest","batch":"ROSE","enabled":true},
  {"bay":"C7","source":"scanner","batch":"SILK","enabled":true},
  {"bay":"A2","source":"manual","batch":"JADE","enabled":false},
  {"bay":"north-old","source":"scanner","batch":"OPAL","enabled":true},
  {"bay":"annex","source":"manual","batch":"TEAL","enabled":true},
  {"bay":"A2","source":"scanner","batch":"MINT","enabled":true},
  {"bay":"B4","source":"manifest","batch":"RUST","enabled":true}
]
"""),
            ("notes/shipping-acceptance.md", """Use the exact implementation in warehouse/loader.py. An equal priority does not replace the earlier event. Sort canonical bay names in lexical order.
"""),
        ),
        "question": "What nested array does assignments return for warehouse/events.json using the live alias and priority tables?",
        "answer": [["A2", "OPAL"], ["B4", "RUST"], ["C7", "TEAL"]],
    },
)


def distractor(task, index):
    # Keep the decoys structurally similar to repository source but outside the active paths.
    service = f"service_{index:04}"
    source = []
    for number in range(12):
        branch = (index * 41 + number * 13) % 409
        source.append(
            f"def handle_{number}(payload, defaults):\n"
            f"    selected = payload.get('profile_{branch}', defaults.get('shared_{number}'))\n"
            f"    if selected is None:\n"
            f"        return {{'code': {index + 17}, 'branch': {branch}, 'state': 'skip'}}\n"
            f"    return {{'service': '{service}', 'action': '{task}', 'branch': {branch}, 'value': selected}}\n"
        )
    return f"workspace/archived/{service}.py", "\n".join(source)


SIZES = {"short": 0, "medium": 30, "long": 105}


def make_case(task, size):
    distractors = [distractor(task["group"], index) for index in range(SIZES[size])]
    files = []
    prior = 0
    for index, relevant in enumerate(task["files"]):
        start = index * len(distractors) // (len(task["files"]) - 1)
        if index:
            files.extend(distractors[prior:start])
        files.append(relevant)
        prior = start
    content = "".join(f"\n--- {name} ---\n{body}" for name, body in files)
    prompt = (
        "You are reading a synthetic repository runbook and file snapshot. "
        "Use only the relevant files from this snapshot. Return the requested value.\n"
        + content + "\nQUESTION: " + task["question"]
    )
    return {
        "id": f"{task['id']}-{size}",
        "group": task["group"],
        "workload": task["workload"],
        "prompt": prompt,
        "answer": task["answer"],
        "context_size": size,
        "file_count": len(files),
    }


def verify_live_routes(key):
    # The permanent OpenCode key may expose other aliases. This harness sends only
    # requests for the exact statically validated zero-cost deployments.
    from urllib.request import ProxyHandler, Request, build_opener
    from calibrate_routing import NoRedirect

    req = Request(BASE.removesuffix("/chat/completions") + "/models",
                  headers={"Authorization": "Bearer " + key})
    with build_opener(ProxyHandler({}), NoRedirect()).open(req, timeout=10) as response:
        live = {model["id"] for model in json.load(response)["data"]}
    if not ROUTES.keys() <= live:
        raise ValueError(f"Free benchmark routes not discoverable: {sorted(ROUTES.keys() - live)}")


def run(output):
    os.umask(0o077)
    with output.open("x", encoding="utf-8") as handle:
        fingerprints = checked_routes(json.loads(REGISTRY.read_text()))
        if KEY_PATH.is_symlink() or KEY_PATH.stat().st_uid != os.getuid() or KEY_PATH.stat().st_mode & 0o077:
            raise ValueError("OpenCode virtual key file has unsafe ownership or permissions")
        key = KEY_PATH.read_text().strip()
        verify_live_routes(key)
        cases = [make_case(task, size) for size in SIZES for task in TASKS]
        manifest = {
            row["id"]: {
                "group": row["group"], "context_size": row["context_size"], "file_count": row["file_count"],
                "prompt_bytes": len(row["prompt"].encode()),
                "prompt_sha256": sha256(row["prompt"].encode()).hexdigest(),
            }
            for row in cases
        }
        rows = []
        with ThreadPoolExecutor(max_workers=2) as pool:
            pending = [
                pool.submit(trial, key, alias, case, max_output_tokens=CAP, json_mode=alias in DEFAULT_JSON_MODE_ROUTES)
                for case in cases for alias in ROUTES
            ]
            for future in as_completed(pending):
                row = future.result()
                row.update(manifest[row["case"]])
                rows.append(row)
                print(f"{len(rows)}/{len(pending)} {row['alias']} {row['case']}: {row.get('outcome', row['status'])}",
                      flush=True)

        json.dump({
            "version": 1,
            "evaluated_at": datetime.now(timezone.utc).isoformat(),
            "harness": "Synthetic repository snapshot comprehension with fixed exact-answer grading",
            "fixture_manifest": manifest,
            "deployment_fingerprints": fingerprints,
            "max_output_tokens": CAP,
            "request_timeout_s": REQUEST_TIMEOUT_S,
            "structured_json_models": sorted(DEFAULT_JSON_MODE_ROUTES),
            "results": sorted(rows, key=lambda row: (row["alias"], row["case"])),
        }, handle, indent=2)
        handle.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "runtime/eval-long-context-free.json")
    run(parser.parse_args().output)
