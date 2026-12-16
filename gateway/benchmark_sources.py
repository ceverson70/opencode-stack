"""Read public benchmark evidence without credentials or model calls."""

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime, timezone
from hashlib import sha256
from html import unescape
from html.parser import HTMLParser
import io
import json
from math import fsum
import re
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


MAX_RESPONSE = 16 * 1024 * 1024
SOURCES = {
    "terminal_bench_4_1": (
        "Terminal-Bench 4.1", "terminal_workflows",
        "https://hub.harborframework.com/orgs/terminal-bench/datasets/terminal-bench/5/leaderboard",
        "https://hub.harborframework.com/orgs/terminal-bench/datasets/terminal-bench/5/leaderboard", "table",
    ),
    "swe_bench_pro_v2": (
        "SWE-bench Pro V2 public", "repository_implementation",
        "https://labs.scale.com/leaderboard/swe_bench_pro_public_v2",
        "https://labs.scale.com/leaderboard/swe_bench_pro_public_v2", "scale",
    ),
    "swe_atlas_qna": (
        "SWE Atlas Codebase QnA", "repo_comprehension",
        "https://labs.scale.com/leaderboard/swe-atlas?tab=qna",
        "https://labs.scale.com/leaderboard/swe-atlas?tab=qna", "scale",
    ),
    "reviewbench": (
        "GitHub ReviewBench", "code_review",
        "https://review-bench.ai/",
        "https://review-bench.ai/", "table",
    ),
    "longbench_v2": (
        "LongBench v2", "long_context",
        "https://longbench2.github.io/",
        "https://longbench2.github.io/", "table",
    ),
    "bfcl_v4": (
        "Berkeley Function Calling Leaderboard V4", "tool_calling",
        "https://gorilla.cs.berkeley.edu/leaderboard.html",
        "https://gorilla.cs.berkeley.edu/data_overall.csv", "bfcl",
    ),
    "vals_code_migration": (
        "Vals Code Migration v1.1", "repository_migration",
        "https://www.vals.ai/benchmarks/code-migration-v1-1",
        "https://www.vals.ai/benchmarks/code-migration-v1-1", "table",
    ),
    "livecodebench": (
        "LiveCodeBench code generation", "standalone_code_generation",
        "https://livecodebench.github.io/leaderboard.html",
        "https://livecodebench.github.io/performances_generation.json", "live",
    ),
}


class SameOriginRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        before, after = urlsplit(request.full_url), urlsplit(newurl)
        if (before.scheme, before.netloc) != (after.scheme, after.netloc):
            return None
        return super().redirect_request(request, fp, code, msg, headers, newurl)


def fetch_public(url):
    if urlsplit(url).scheme != "https":
        raise ValueError("Benchmark source must use HTTPS")
    request = Request(url, headers={"User-Agent": "OpenCode public benchmark catalog review"})
    with build_opener(SameOriginRedirect()).open(request, timeout=12) as response:
        result = response.read(MAX_RESPONSE + 1)
    if len(result) > MAX_RESPONSE:
        raise ValueError("Benchmark source exceeded size limit")
    return result


class TableReader(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables = []
        self.table = None
        self.row = None
        self.cell = None
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.skip += 1
        if self.skip:
            return
        if tag == "table":
            self.table = {"headers": [], "rows": []}
        elif tag == "tr" and self.table is not None:
            self.row = []
        elif tag in {"th", "td"} and self.row is not None:
            attrs = dict(attrs)
            spans = {key: int(attrs[key]) for key in ("colspan", "rowspan")
                     if (attrs.get(key) or "").isdigit()}
            self.cell = (tag, spans, [])

    def handle_data(self, data):
        if self.cell is not None and not self.skip:
            self.cell[2].append(data)

    def handle_endtag(self, tag):
        if tag in {"script", "style"} and self.skip:
            self.skip -= 1
        if self.skip:
            return
        if tag in {"th", "td"} and self.cell is not None:
            kind, spans, text = self.cell
            self.row.append((kind, {"text": " ".join("".join(text).split()), **spans}))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            cells = [cell for _, cell in self.row]
            if any(cell["text"] for cell in cells):
                if any(kind == "td" for kind, _ in self.row):
                    self.table["rows"].append([cell["text"] for cell in cells])
                else:
                    self.table["headers"].append(cells)
            self.row = None
        elif tag == "table" and self.table is not None:
            self.tables.append(self.table)
            self.table = None


def table_data(raw):
    reader = TableReader()
    reader.feed(raw.decode("utf-8", errors="replace"))
    tables = []
    for table in reader.tables:
        headers = " ".join(cell["text"] for row in table["headers"] for cell in row)
        if (table["rows"] and re.search(r"\b(?:model|agent)\b", headers, re.I)
                and re.search(r"\b(?:score|rank|accuracy|precision|overall|f1)\b", headers, re.I)):
            tables.append(table)
    if not tables:
        raise ValueError("No recognized public leaderboard table")
    return {"tables": tables, "row_count": sum(len(table["rows"]) for table in tables)}


SCALE_MODEL = re.compile(r'<p\b[^>]*\bdata-model-name="true"[^>]*>([^<]*)</p>', re.I)
SCALE_SCORE = re.compile(r'<span class="text-ink">\s*(\d+(?:\.\d+)?)\s*</span>', re.I)
SCALE_INTERVAL = re.compile(r'±\s*(?:<!--.*?-->\s*)?(\d+(?:\.\d+)?)')


def scale_data(raw):
    html = re.sub(r"<script\b[^>]*>.*?</script>", "", raw.decode("utf-8", errors="replace"),
                  flags=re.I | re.S)
    # Bound each lookup to its own public model card. An interleaved badge
    # must not let a missing score consume the following card's score.
    labels = list(SCALE_MODEL.finditer(html))
    rows = []
    for index, label in enumerate(labels):
        end = labels[index + 1].start() if index + 1 < len(labels) else len(html)
        card = html[label.end():end]
        score = SCALE_SCORE.search(card)
        name = " ".join(unescape(label[1]).split())
        if not score or not name or not 0 <= float(score[1]) <= 100:
            raise ValueError("Missing Scale leaderboard score for a published model card")
        interval = SCALE_INTERVAL.search(card[score.end():].split("</p>", 1)[0])
        rows.append({"published_label": name, "displayed_score": float(score[1]),
                     "displayed_interval": float(interval[1]) if interval else None})
    if not rows:
        raise ValueError("No recognized Scale leaderboard score cards")
    if len({row["published_label"] for row in rows}) != len(rows):
        raise ValueError("Duplicate Scale model card labels")
    return {"rows": rows, "row_count": len(rows), "score_unit": "publisher display scale"}


def bfcl_data(raw):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    needed = {"Model", "Overall Acc", "Model Link"}
    if not needed <= set(reader.fieldnames or ()):
        raise ValueError("Unrecognized BFCL export columns")
    rows = [{key: row[key] for key in reader.fieldnames if key is not None}
            for row in reader if row["Model"] and row["Overall Acc"]]
    if not rows:
        raise ValueError("Empty BFCL export")
    return {"rows": rows, "row_count": len(rows)}


def live_data(raw):
    source = json.loads(raw)
    scores = defaultdict(dict)
    metadata = {row["model_repr"]: row for row in source["models"]}
    for row in source["performances"]:
        score, date = row.get("pass@1"), row.get("date")
        if (type(score) not in (int, float) or not 0 <= score <= 100
                or type(date) is not int or not row.get("question_id") or not row.get("model")):
            continue
        per_model = scores[row["model"]]
        key = row["platform"], row["question_id"], date
        if key in per_model and per_model[key] != score:
            raise ValueError("Conflicting LiveCodeBench results for one model and task")
        per_model[key] = score
    rows = []
    for label, tasks in sorted(scores.items()):
        timestamps = [key[2] for key in tasks]
        model = metadata.get(label, {})
        rows.append({"published_label": label, "published_model_id": model.get("model_name"),
                     "pass_at_1": round(fsum(tasks.values()) / len(tasks), 4), "task_count": len(tasks),
                     "date_start": datetime.fromtimestamp(min(timestamps) / 1000, timezone.utc).date().isoformat(),
                     "date_end": datetime.fromtimestamp(max(timestamps) / 1000, timezone.utc).date().isoformat()})
    if not rows:
        raise ValueError("Empty LiveCodeBench results")
    return {"rows": rows, "row_count": len(rows), "score_unit": "percent over published tasks per model"}


PARSERS = {"table": table_data, "scale": scale_data, "bfcl": bfcl_data, "live": live_data}


def refresh_public_sources(previous, fetch=fetch_public):
    if not isinstance(previous, dict):
        previous = {}

    def refresh_one(item):
        key, (name, family, source_url, data_url, parser) = item
        record = {"name": name, "family": family, "source_url": source_url, "routing_use": "report_only"}
        if data_url is None:
            return key, {**record, "status": "reference_only",
                         "reason": "No verified public score export for this exact leaderboard"}
        try:
            raw = fetch(data_url)
            parsed = PARSERS[parser](raw)
            return key, {
                **record, **parsed, "status": "fresh", "data_url": data_url,
                "fetched_at": datetime.now(timezone.utc).isoformat(), "sha256": sha256(raw).hexdigest(),
            }
        except (OSError, ValueError, KeyError, TypeError, OverflowError) as error:
            prior = previous.get(key, {})
            if (isinstance(prior, dict) and prior.get("status") in {"fresh", "stale"}
                    and prior.get("data_url") == data_url):
                return key, {**prior, **record, "status": "stale", "error": type(error).__name__}
            return key, {**record, "status": "unavailable", "data_url": data_url, "error": type(error).__name__}

    with ThreadPoolExecutor(max_workers=4) as pool:
        return dict(pool.map(refresh_one, SOURCES.items()))
