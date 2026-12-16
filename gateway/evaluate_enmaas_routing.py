"""Run paired EnMaaS routing checks on synthetic engineering fixtures."""

import argparse
import concurrent.futures
import datetime
import itertools
import json
import pathlib
import sqlite3
import subprocess
import time
import urllib.error
import urllib.request


def enmaas_token():
    keychain = pathlib.Path.home() / "Library/Keychains/login.keychain-db"
    secret = subprocess.run(
        [
            "/usr/bin/security",
            "find-generic-password",
            "-s",
            "enmaas-api-key",
            "-a",
            "ceverson",
            "-w",
            str(keychain),
        ],
        capture_output=True,
        text=True,
        timeout=12,
    )
    if secret.returncode != 0 or not secret.stdout.strip():
        raise SystemExit("Keychain lookup unavailable to the evaluation process.")
    return secret.stdout.strip()


MODELS = {
    "rits/zai-org/glm-5-3": ("chat", "max"),
    "rits/thinkingmachines/Inkling-2-Small": ("chat", None),
    "rits/meta-models/Muse-Spark-Open-816B-A42B-NVFP4": ("chat", "low"),
    "gpt-6.1-terra": ("chat", "high"),
    "gpt-6.2-sol": ("chat", "high"),
    "claude-haiku-5-5": ("messages", None),
    "claude-sonnet-5-5": ("messages", None),
}
cases = [
    (
        "window-deduplication",
        "debug",
        None,
        """An ingestion worker uses SQLite 3.39. Compute the exact rows the final SELECT returns. The tables start empty.
%s
Give the rows as JSON arrays, in query order.""",
    ),
    (
        "replay-and-rollback",
        "planning",
        [
            ["accepted", "update", 4],
            ["accepted", "tombstone", 5],
            ["ignored", "tombstone", 5],
            ["accepted", "update", 7],
            ["ignored", "update", 7],
            ["accepted", "tombstone", 9],
            ["ignored", "tombstone", 9],
            ["accepted", "update", 10],
        ],
        """Design output for a migration compatibility contract. One entity starts missing with no revision. A legacy event of kind update or tombstone is accepted only when its revision is strictly higher than the retained revision. Tombstones retain their revision and duplicate deliveries are ignored. A valid restore is just a newer update. The two workers' delivered events are globally observed in this order: [update 4, tombstone 5, update 4, update 7, tombstone 6, tombstone 9, update 8, update 10].
Return an array with one triple per event: ["accepted" or "ignored", resulting kind, resulting revision].""",
    ),
    (
        "concurrent-publication",
        "review",
        [
            ["A", "slow", 1, 1],
            ["B", "fast", 2, 2],
            ["B", "commit", 2, 2],
            ["A", "skip", 1, 2],
        ],
        """Audit this concurrency reducer. Keep a shared revision counter initially 0 and an empty shared cache. Begin(A) and Begin(B) each increment the counter and capture the new value. Complete publishes only when its captured revision still equals the shared counter. Process the timeline: A begins "slow"; B begins "fast"; B completes; A completes. Return four arrays [actor, "slow"/"fast" for begin or "commit"/"skip" for completion, captured revision, shared counter].""",
    ),
    (
        "refactor-object-aliases",
        "implementation",
        None,
        """Trace this Python code and return the resulting value of result as JSON (tuples become arrays).
%s""",
    ),
    (
        "postgres-retry-scope",
        "review",
        ["B", "E", "G"],
        """A PostgreSQL migration must be safely restartable. Schema version 1 reads and writes original; version 2 writes both columns and reads new only after a verified backfill. Backfill runs in 1,000-row batches. A crash can occur between any two committed transactions. Choose exactly the independently necessary actions from this list for correctness during overlapping v1/v2 releases and safe retry. Assume database constraints enforce that v2 writes both fields.
A Add a process-local lock around backfill; B Make new-column writes from v1 propagate inside its database transaction during mixed versions; C Use a single in-memory cursor as proof that coverage is complete; D Drop original when the first v2 process starts; E Make backfill replayable without overwriting newer propagated values; F Retry any failed SQL statement inside the same already-aborted PostgreSQL transaction; G Define a database-observable completion condition before enabling new reads; H Require all writes to timeout at the same time.
Return the three option letters in alphabetical order.""",
    ),
    (
        "patch-retry-state",
        "debug",
        None,
        """Trace the following trusted fixture code. The reducer receives a duplicate after a successful handler and a failed operation which may retry. Return result as a JSON object exactly.
%s""",
    ),
]
sql = """
CREATE TABLE events(team TEXT, id INTEGER, price INTEGER);
INSERT INTO events VALUES
('a',1,12),('a',2,12),('a',3,8),('a',4,5),('a',5,5),('b',1,10),('b',2,10),('b',3,9),('b',4,1);
WITH scored AS (
 SELECT team,id,price,DENSE_RANK() OVER (PARTITION BY team ORDER BY price DESC) AS r,
 SUM(price) OVER (PARTITION BY team ORDER BY price DESC
 GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW EXCLUDE TIES) AS window_total,
 LAG(price,1,-1) OVER (PARTITION BY team ORDER BY id) AS previous
 FROM events)
SELECT team,id,r,window_total,previous FROM scored
WHERE r > 1 OR id=2 ORDER BY team, r, id;
"""
alias_code = """
def update(key, value, table={}, journal=[]):
    log = table.setdefault(key, [])
    log.append(value)
    journal.append((key, log))
    return len(log)
update("a",1); update("b",2); update("a",3)
update("a",4,{"a":[8]})
update("c",5)
for k, vals in update.__defaults__[1][1:4]:
    if k=="a": vals.append(10)
result={k:[list(v) for name,v in update.__defaults__[1] if name==k] for k in ["a","b","c"]}
"""
patch_code = """
results = []
state = {"a": 0, "b": 1}
applied = {}
def run(op_id, key, value, fail=False):
    if op_id in applied:
        return applied[op_id]
    original = state[key]
    try:
        state[key] = (original + value) % 11
        if fail:
            raise ValueError
        result = [key, state[key]]
        applied[op_id] = result
        return result
    except ValueError:
        state[key] = original
        return [key, original, "retry"]
for payload in [("x","a",9,True),("y","b",17,False),("x","a",4,False),("y","a",3,False),("z","b",9,True),("z","b",9,False),("x","b",20,True)]:
    results.append(run(*payload))
result = {"values": state, "returns": results, "applied": applied}
"""
with sqlite3.connect(":memory:") as db:
    ddl, query = sql.rsplit("WITH scored", 1)
    db.executescript(ddl)
    expected = [list(x) for x in db.execute("WITH scored" + query)]
case = cases[0]
cases[0] = (case[0], case[1], expected, case[3] % sql.strip())
for i, trusted_fixture in ((3, alias_code), (5, patch_code)):
    namespace = {}
    exec(trusted_fixture, namespace)
    case = cases[i]
    cases[i] = (
        case[0],
        case[1],
        json.loads(json.dumps(namespace["result"])),
        case[3] % trusted_fixture.strip(),
    )
bounds = {"messages": 4096, "chat": 4096}


def trial(token, model, case):
    contract, effort = MODELS[model]
    case_id, category, expected, query = case
    prompt = (
        query
        + "\nRespond with strict JSON only, exactly one object with key answer and the requested value. No Markdown."
    )
    limit = "max_completion_tokens" if model.startswith("gpt-") else "max_tokens"
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        limit: bounds[contract],
    }
    headers = {"Content-Type": "application/json"}
    if contract == "messages":
        headers.update({"x-api-key": token, "anthropic-version": "2023-06-01"})
        path = "messages"
    else:
        headers["Authorization"] = "Bearer " + token
        path = "chat/completions"
        if effort:
            body["reasoning_effort"] = effort
    start = time.monotonic()
    row = {
        "model": model,
        "case": case_id,
        "workload": category,
        "effort": effort or "provider default",
    }
    try:
        req = urllib.request.Request(
            "https://work-provider.example.invalid/v1/" + path,
            data=json.dumps(body).encode(),
            headers=headers,
        )
        with urllib.request.urlopen(req, timeout=55) as response:
            d = json.load(response)
        if contract == "messages":
            content = "".join(
                c.get("text", "")
                for c in d.get("content", [])
                if c.get("type") == "text"
            )
            row["finish"] = d.get("stop_reason")
        else:
            choice = d["choices"][0]
            content = choice["message"].get("content") or ""
            row["finish"] = choice.get("finish_reason")
        row["status"] = 200
        try:
            row["pass"] = json.loads(content)["answer"] == expected
        except (ValueError, TypeError, KeyError):
            row["pass"] = False
            row["invalid_json_answer"] = True
        usage = d.get("usage") or {}
        for k in (
            "prompt_tokens",
            "completion_tokens",
            "input_tokens",
            "output_tokens",
            "cache_creation_input_tokens",
            "cache_read_input_tokens",
        ):
            if type(usage.get(k)) is int:
                row[k] = usage[k]
        if isinstance(usage.get("prompt_tokens_details"), dict):
            for k in ("cached_tokens", "cache_creation_tokens"):
                if type(usage["prompt_tokens_details"].get(k)) is int:
                    row[k] = usage["prompt_tokens_details"][k]
    except urllib.error.HTTPError as err:
        row["status"] = err.code
    except (OSError, ValueError, KeyError, IndexError) as err:
        row["status"] = type(err).__name__
    row["ms"] = round((time.monotonic() - start) * 1000)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--include-paid",
        action="store_true",
        help="Include the configured paid comparison models.",
    )
    options = parser.parse_args()
    models = {
        name: setting
        for name, setting in MODELS.items()
        if options.include_paid or name.startswith("rits/")
    }
    token = enmaas_token()
    rows = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for future in concurrent.futures.as_completed(
            [
                pool.submit(trial, token, model, case)
                for model, case in itertools.product(models, cases)
            ]
        ):
            row = future.result()
            rows.append(row)
            if len(rows) % 8 == 0:
                print("Completed", len(rows), "/", len(models) * len(cases), flush=True)
    for model in models:
        results = [r for r in rows if r["model"] == model]
        print(
            model,
            sum(r.get("pass", False) for r in results),
            "/",
            len(results),
            "HTTP status counts",
            {
                str(code): sum(r["status"] == code for r in results)
                for code in {r["status"] for r in results}
            },
            flush=True,
        )
    free = {name for name in models if name.startswith("rits/")}
    free_solved = {r["case"] for r in rows if r["model"] in free and r.get("pass")}
    print(
        "No tested free model solved:",
        sorted(set(case[0] for case in cases) - free_solved),
    )
    for model in models:
        if model not in free:
            print(
                "Paid-only wins against all tested free models:",
                model,
                sorted(
                    {r["case"] for r in rows if r["model"] == model and r.get("pass")}
                    - free_solved
                ),
            )
    outfile = (
        pathlib.Path(__file__).resolve().parent
        / "runtime"
        / (
            "paired-enmaas-routing-hard-"
            + datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            + ".json"
        )
    )
    with outfile.open("x") as out:
        json.dump(
            {
                "case_count": len(cases),
                "models": models,
                "results": sorted(rows, key=lambda r: (r["model"], r["case"])),
            },
            out,
            indent=2,
        )
    print(outfile)


if __name__ == "__main__":
    main()
