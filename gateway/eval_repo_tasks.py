"""Run matched Python patch tasks against the four reviewed free LiteLLM routes."""
from __future__ import annotations

import argparse
import ast
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Fixture:
    name: str
    kind: str
    objective: str
    original: str
    function: str
    consumer: str
    regressions: tuple
    acceptance: tuple


FIXTURES = (
    Fixture("checkpoint-deduplicate", "debug",
            "ignore IDs at or below the incoming checkpoint, deduplicate IDs within each successful page in encounter order, and leave state unchanged for a failed page. On success advance to the highest newly written ID, if any.",
            """def reconcile(checkpoint, records, succeeded):
    if not succeeded:
        return checkpoint, []
    pending = [record for record in records if record >= checkpoint]
    return max(pending, default=checkpoint), pending
""", "reconcile",
            """def publish_page(checkpoint, records, succeeded):
    after, writes = reconcile(checkpoint, records, succeeded)
    return {"after": after, "written": writes}
""",
            (((3, [4, 5], True), {"after": 5, "written": [4, 5]}),
             ((3, [9], False), {"after": 3, "written": []}),
             ((3, [], True), {"after": 3, "written": []})),
            (((3, [5, 3, 4, 5, 2], True), {"after": 5, "written": [5, 4]}),
             ((4, [4, 4, 2], True), {"after": 4, "written": []}),
             ((-4, [-3, -4, -2, -3], True), {"after": -2, "written": [-3, -2]}))),
    Fixture("stable-ledger", "debug",
            "apply an event ID only once. A repeated event ID carries the same amount. Preserve all initial balances, create accounts if first seen in an event, and leave the input balances unmodified.",
            """def settle(balances, events):
    result = balances.copy()
    for event_id, account, amount in events:
        result[account] = result.get(account, 0) + amount
    return result
""", "settle",
            """def invoice(balances, events):
    before = balances.copy()
    result = settle(balances, events)
    return [result, before == balances]
""",
            ((({"a": 5}, [("x", "a", 3)]), [{"a": 8}, True]),
             (({"a": 5}, []), [{"a": 5}, True]),
             (({}, [("x", "b", 0)]), [{"b": 0}, True])),
            ((({"a": 2}, [("x", "a", 5), ("y", "b", -1), ("x", "a", 5)]), [{"a": 7, "b": -1}, True]),
             (({"a": 4}, [("x", "b", 2), ("x", "b", 2), ("y", "b", 2)]), [{"a": 4, "b": 4}, True]),
             (({}, [("x", "a", -2), ("y", "a", 2), ("x", "a", -2)]), [{"a": 0}, True]))),
    Fixture("timeline-merge", "debug",
            "merge half-open intervals only when they overlap and keep adjacent intervals separate. Input may be unsorted and must not be changed. Ignore empty intervals. Return merged [start, end] lists sorted by start.",
            """def merge(intervals):
    result = []
    for start, end in sorted(intervals):
        if result and start <= result[-1][1]:
            result[-1][1] = max(result[-1][1], end)
        else:
            result.append([start, end])
    return result
""", "merge",
            """def preview(intervals):
    before = [list(period) for period in intervals]
    merged = merge(intervals)
    return [merged, before == intervals]
""",
            ((([[8, 10], [1, 5], [2, 6]],), [[[1, 6], [8, 10]], True]),
             (([],), [[], True]),
             (([[1, 9], [2, 3]],), [[[1, 9]], True])),
            ((([[3, 6], [0, 3], [8, 8]],), [[[0, 3], [3, 6]], True]),
             (([[2, 2], [1, 1]],), [[], True]),
             (([[0, 2], [2, 4], [1, 3], [4, 7]],), [[[0, 4], [4, 7]], True]))),
    Fixture("weighted-chunks", "feature",
            "add optional max_weight. Items are [id, weight] with nonnegative integer weights. Keep insertion order and greedily pack maximal chunks respecting both count and weight. An overweight item goes alone and must never cause an empty chunk. With max_weight omitted or None preserve existing count-only batching.",
            """def pack(items, max_count, max_weight=None):
    return [[record[0] for record in items[i:i + max_count]]
            for i in range(0, len(items), max_count)]
""", "pack",
            """def dispatch(items, max_count, max_weight=None):
    if max_weight is None:
        return pack(items, max_count)
    return pack(items, max_count, max_weight)
""",
            ((([["a", 1], ["b", 3], ["c", 9]], 2), [["a", "b"], ["c"]]),
             (([], 3), []),
             (([["a", 0], ["b", 0]], 1), [["a"], ["b"]])),
            ((([["a", 1], ["b", 2], ["c", 3], ["d", 1]], 3, 3), [["a", "b"], ["c"], ["d"]]),
             (([["a", 5], ["b", 0], ["c", 3], ["d", 1]], 3, 2), [["a"], ["b"], ["c"], ["d"]]),
             (([["a", 0], ["b", 0], ["c", 0]], 2, 0), [["a", "b"], ["c"]]))),
    Fixture("priority-selection", "feature",
            "add reserved-lane selection. Jobs are [id, lane, priority]. Reserve at most one place per lane in reserved_lanes, ordered as listed, choosing the highest-priority pending job in that lane. Skip duplicate lane names and absent lanes. Cap reserved selection at limit. Fill remaining slots from all remaining jobs in descending priority with stable original order for ties. Preserve old behavior when no lanes are reserved. Job IDs are unique.",
            """def select(jobs, limit, reserved_lanes=()):
    ordered = sorted(jobs, key=lambda job: -job[2])
    return [job[0] for job in ordered[:limit]]
""", "select",
            """def schedule(jobs, limit, lanes=()):
    return select(jobs, limit, lanes)
""",
            ((([["a", "a", 2], ["b", "b", 9], ["c", "a", 9]], 2), ["b", "c"]),
             (([], 2), []),
             (([["a", "x", 1]], 0), [])),
            ((([["a", "x", 100], ["b", "y", 2], ["c", "y", 3], ["d", "z", 1]], 3, ["y", "z"]), ["c", "d", "a"]),
             (([["a", "x", 1], ["b", "x", 2], ["c", "y", 20]], 2, ["x", "x", "absent"]), ["b", "c"]),
             (([["a", "x", 1], ["b", "y", 2], ["c", "z", 50]], 1, ["x", "y"]), ["a"]))),
    Fixture("inventory-substitutes", "feature",
            "honor ordered, one-hop substitute SKUs after trying the requested SKU first. Allocate quantities across those choices in that order. Repeated choices must not double count stock. Requests have [sku, positive_integer_quantity]. Process requests in order. Return [remaining_stock, allocations_by_request] where each allocation is [sku, quantity]. Never mutate the stock or substitutions arguments.",
            """def allocate(stock, requests, substitutes=None):
    remaining = stock.copy()
    results = []
    for sku, quantity in requests:
        found = min(remaining.get(sku, 0), quantity)
        if found:
            remaining[sku] -= found
        results.append([[sku, found]] if found else [])
    return [remaining, results]
""", "allocate",
            """def fulfillment(stock, requests, substitutes=None):
    initial_stock = stock.copy()
    initial_choices = {sku: list(choices) for sku, choices in (substitutes or {}).items()}
    result = allocate(stock, requests, substitutes)
    return [result, stock == initial_stock, (substitutes or {}) == initial_choices]
""",
            ((({"a": 3}, [["a", 2]]), [[{"a": 1}, [[["a", 2]]]], True, True]),
             (({"a": 0}, [["a", 1], ["z", 1]]), [[{"a": 0}, [[], []]], True, True]),
             (({"a": 2}, []), [[{"a": 2}, []], True, True])),
            ((({"a": 1, "b": 2, "c": 3}, [["a", 4], ["c", 2]], {"a": ["b", "c"]}),
              [[{"a": 0, "b": 0, "c": 0}, [[["a", 1], ["b", 2], ["c", 1]], [["c", 2]]]], True, True]),
             (({"b": 1, "c": 2}, [["a", 4]], {"a": ["a", "b", "b"], "b": ["c"]}),
              [[{"b": 0, "c": 2}, [[["b", 1]]]], True, True]),
             (({"a": 1, "b": 2}, [["a", 5], ["a", 1]], {"a": ["x", "b"]}),
              [[{"a": 0, "b": 0}, [[["a", 1], ["b", 2]], []]], True, True]))),
)
BY_NAME = {fixture.name: fixture for fixture in FIXTURES}
ALLOWED_NODES = {
    # Functions and local control flow.
    "Module", "FunctionDef", "arguments", "arg", "Return", "Assign", "AugAssign", "If",
    "For", "While", "Continue", "Break", "Pass", "Expr", "Lambda", "Name", "Load",
    "Store", "Constant", "List", "Dict", "Set", "Tuple", "ListComp", "SetComp", "DictComp",
    "GeneratorExp", "comprehension", "Call", "keyword", "Attribute", "Subscript", "Slice",
    "IfExp", "BoolOp", "And", "Or", "UnaryOp", "Not", "USub", "UAdd", "BinOp", "Add",
    "Sub", "Mult", "Div", "FloorDiv", "Mod", "Compare", "Eq", "NotEq", "Lt", "LtE",
    "Gt", "GtE", "In", "NotIn", "Is", "IsNot", "Starred", "BitOr", "BitAnd",
}
SAFE_METHODS = frozenset(("append", "extend", "get", "setdefault", "pop", "copy", "keys",
                          "values", "items", "add", "discard", "sort", "reverse", "index", "count", "update"))
SAFE_BUILTINS = {name: getattr(__import__("builtins"), name) for name in (
    "abs", "all", "any", "bool", "dict", "enumerate", "int", "len", "list", "max", "min",
    "range", "reversed", "set", "sorted", "str", "sum", "tuple", "zip"
)}


def validate_patch(source, function):
    if type(source) is not str or len(source) > 30_000:
        raise ValueError("expected a bounded Python source string")
    tree = ast.parse(source)
    if not tree.body or not all(isinstance(node, ast.FunctionDef) for node in tree.body):
        raise ValueError("the patch may contain only top-level function definitions")
    if sum(node.name == function for node in tree.body) != 1:
        raise ValueError("public function is missing or duplicated")
    for node in ast.walk(tree):
        if type(node).__name__ not in ALLOWED_NODES:
            raise ValueError("unsupported Python syntax in patch")
        if isinstance(node, ast.Name) and node.id.startswith("_"):
            raise ValueError("private names are outside the patch interface")
        if isinstance(node, ast.Attribute) and node.attr not in SAFE_METHODS:
            raise ValueError("attribute outside the patch interface")
        if isinstance(node, ast.FunctionDef) and (node.name.startswith("_") or node.decorator_list):
            raise ValueError("unsupported function name or decorator")
        if isinstance(node, ast.Constant) and type(node.value) not in {str, int, bool, float, type(None)}:
            raise ValueError("unsupported constant")
    return compile(tree, "<synthetic patch>", "exec")


def verify(case, source):
    try:
        patch = validate_patch(source, case.function)
        namespace = {"__builtins__": SAFE_BUILTINS}
        exec(patch, namespace)
        exec(compile(case.consumer, "<existing synthetic consumer>", "exec"), namespace)
        consumer = namespace[next(node.name for node in ast.parse(case.consumer).body)]
    except (SyntaxError, ValueError, NameError, TypeError):
        return {"outcome": "invalid_patch", "regression_pass": 0, "acceptance_pass": 0}
    totals = []
    for group in (case.regressions, case.acceptance):
        passes = 0
        for args, expected in group:
            try:
                result = consumer(*json.loads(json.dumps(args)))
                wanted = json.dumps(expected, sort_keys=True)
                passes += json.dumps(result, sort_keys=True) == wanted
            except Exception:
                pass
        totals.append(passes)
    passed = totals == [len(case.regressions), len(case.acceptance)]
    return {"outcome": "pass" if passed else "behavior_failure",
            "regression_pass": totals[0], "acceptance_pass": totals[1]}


def isolated_verify(case, source):
    with tempfile.TemporaryDirectory(prefix="repo-patch-") as workspace:
        try:
            result = subprocess.run(
                [sys.executable, "-I", "-B", str(Path(__file__).resolve()), "--verify", case.name],
                input=json.dumps(source), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                text=True, cwd=workspace, env={}, timeout=10, check=False,
            )
        except subprocess.TimeoutExpired:
            return {"outcome": "patch_timeout"}
    if result.returncode:
        return {"outcome": "patch_process_error"}
    return json.loads(result.stdout)


def prompt_for(case):
    return f"""Update a synthetic Python repository. Your only editable file is core.py.

Requirement: {case.objective}

Constraints:
- Keep the function signature and compatibility with the unchanged caller.
- Use pure Python. Import statements, filesystem access, network access, and external packages are unavailable.
- Return one JSON object with the key "answer" whose value is the complete replacement source for core.py. Include no Markdown fences.

core.py (editable):
{case.original}

consumer.py (unchanged; receives the function defined in core.py):
{case.consumer}
"""


def attempt(key, case, alias):
    from calibrate_routing import BASE, DEFAULT_JSON_MODE_ROUTES, ROUTES, NoRedirect

    upstream, effort = ROUTES[alias]
    payload = {
        "model": alias, "messages": [{"role": "user", "content": prompt_for(case)}],
        "max_tokens": 12288, "num_retries": 0, "disable_fallbacks": True,
    }
    if effort:
        payload["reasoning_effort"] = effort
    if alias in DEFAULT_JSON_MODE_ROUTES:
        payload["response_format"] = {"type": "json_object"}
    request = Request(BASE, data=json.dumps(payload).encode(),
                      headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    row = {"route": alias, "case": case.name, "kind": case.kind, "reasoning_effort": effort,
           "regression_checks": len(case.regressions), "acceptance_checks": len(case.acceptance)}
    start = time.monotonic()
    try:
        with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=130) as response:
            result = json.load(response)
        if result.get("model") not in {alias, upstream, "openai/" + upstream}:
            row["outcome"] = "route_mismatch"
            return row
        choice = result["choices"][0]
        row["finish_reason"] = choice.get("finish_reason")
        usage = result.get("usage") or {}
        row["completion_tokens"] = usage.get("completion_tokens")
        row["prompt_tokens"] = usage.get("prompt_tokens")
        try:
            envelope = json.loads(choice["message"].get("content") or "")
        except (TypeError, ValueError):
            row["outcome"] = "output_limit" if row["finish_reason"] == "length" else "invalid_json"
        else:
            if not isinstance(envelope, dict) or set(envelope) != {"answer"}:
                row["outcome"] = "invalid_envelope"
            else:
                row.update(isolated_verify(case, envelope["answer"]))
    except HTTPError as error:
        row.update(outcome="http_error", status=error.code)
    except (OSError, URLError, ValueError, KeyError, IndexError, TypeError) as error:
        row["outcome"] = type(error).__name__
    finally:
        row["elapsed_ms"] = round((time.monotonic() - start) * 1000)
    return row


def preflight():
    results = {case.name: isolated_verify(case, case.original) for case in FIXTURES}
    if any(row["regression_pass"] != len(BY_NAME[name].regressions)
           or row["acceptance_pass"] >= len(BY_NAME[name].acceptance)
           for name, row in results.items()):
        raise SystemExit("A starting fixture failed regression checks or already passed all acceptance checks")
    first = FIXTURES[0]
    good = (
        "def reconcile(checkpoint, records, succeeded):\n"
        "    seen = set()\n"
        "    writes = []\n"
        "    if succeeded:\n"
        "        for item in records:\n"
        "            if item > checkpoint and item not in seen:\n"
        "                seen.add(item)\n"
        "                writes.append(item)\n"
        "    return max(writes, default=checkpoint), writes\n"
    )
    if isolated_verify(first, good)["outcome"] != "pass":
        raise SystemExit("The verifier rejected the reference patch")
    if isolated_verify(first, "import os\ndef reconcile(a, b, c): return a, b")["outcome"] != "invalid_patch":
        raise SystemExit("The verifier accepted a disallowed import")
    return results


def benchmark(output):
    from calibrate_routing import KEY_PATH, REGISTRY, ROUTES, checked_routes

    fixture_results = preflight()
    assert checked_routes(json.loads(REGISTRY.read_text()))
    if KEY_PATH.is_symlink() or KEY_PATH.stat().st_uid != os.getuid() or KEY_PATH.stat().st_mode & 0o077:
        raise SystemExit("OpenCode virtual key file has unsafe permissions")
    key = KEY_PATH.read_text().strip()
    from catalog import atomic_write

    # Reserve the destination before making requests and checkpoint after each result.
    output.touch(exist_ok=False)
    results = []
    report = {
        "fixtures": {case.name: sha256(prompt_for(case).encode()).hexdigest() for case in FIXTURES},
        "fixture_count": len(FIXTURES),
        "planned_attempts": len(FIXTURES) * len(ROUTES),
        "preflight": fixture_results,
        "test_scope": "synthetic module and existing caller",
        "results": [],
    }
    atomic_write(output, report)
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = [pool.submit(attempt, key, case, alias) for case in FIXTURES for alias in ROUTES]
        for count, job in enumerate(as_completed(jobs), 1):
            row = job.result()
            results.append(row)
            report["results"] = sorted(results, key=lambda row: (row["case"], row["route"]))
            atomic_write(output, report)
            print(f"{count}/{len(jobs)} {row['route']} {row['case']} {row['outcome']}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--output", type=Path)
    actions.add_argument("--preflight", action="store_true")
    actions.add_argument("--verify", choices=sorted(BY_NAME), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.verify:
        resource.setrlimit(resource.RLIMIT_CPU, (3, 4))
        print(json.dumps(verify(BY_NAME[args.verify], json.load(sys.stdin))))
    elif args.preflight:
        print(json.dumps(preflight(), indent=2))
    else:
        os.umask(0o077)
        benchmark(args.output)


if __name__ == "__main__":
    main()
