"""Reproduce the reviewed public comparison without premium API endpoints."""

from itertools import combinations
from math import fsum

from policy import task_cost
from rankings import PATCH, WEIGHTS, available_mean, normalized, recommendation


PUBLISHED_TERMINAL = ("terminalbench_v4_1", "terminalbench_v4_0", "terminalbench_v2_1")
CODING_WORKLOAD = (
    ("repository_implementation", PATCH),
    ("terminal_workflows", PUBLISHED_TERMINAL),
    ("scientific_code_generation", ("scicode",)),
)
CODING_METRICS = {metric for _, family in CODING_WORKLOAD for metric in family}
CODING_RANKING_FIELD = "available_mean"
CODING_COST_TOKENS = (100_000, 10_000)
EQUAL_CODING_WEIGHTS = (1 / len(CODING_WORKLOAD),) * len(CODING_WORKLOAD)


def public_comparison(snapshot, catalog_rows):
    """Score published model evidence separately from authorized deployments."""
    models = snapshot["models"]
    labels = set()
    values = {}
    rows = []
    for model in models:
        identity = model["slug"]
        if identity in labels:
            raise ValueError("Duplicate model in public benchmark comparison")
        labels.add(identity)
        scores = model["coding"]
        if set(scores) - CODING_METRICS:
            raise ValueError("Unknown public coding benchmark")
        observations = {}
        for metric, value in scores.items():
            score = normalized(value)
            if value is not None and score is None:
                raise ValueError("Invalid public coding benchmark score")
            if score is not None:
                observations[(metric, "AA public model evaluation", "", "")] = score
        values[identity] = observations
        free = catalog_rows.get(model.get("aa_model_id")) or {}
        exact = (bool(free) and free.get("name") == model.get("aa_variant")
                 and free.get("slug") == model.get("aa_slug", identity))
        weighted, coverage = available_mean(observations, CODING_WORKLOAD)
        equal_family, equal_coverage = available_mean(observations, CODING_WORKLOAD, EQUAL_CODING_WEIGHTS)
        shared = [scores.get(metric) for metric in ("terminalbench_v4_1", "frontiercode_v2_0")]
        rows.append({
            **model,
            "available_mean": round(100 * fsum(observations.values()) / len(observations), 3)
            if observations else None,
            "benchmark_count": len(observations),
            "shared_mean": round(100 * fsum(shared) / 2, 3) if None not in shared else None,
            "weighted_available_mean": weighted,
            "evidence_coverage_percent": coverage,
            "equal_family_mean": equal_family,
            "equal_family_coverage_percent": equal_coverage,
            "present_in_free_catalog": exact,
            "free_catalog_intelligence_index": (free.get("evaluations") or {}).get(
                "artificial_analysis_intelligence_index") if exact else None,
        })
    references = tuple(snapshot["reference_slugs"])
    score, _, _ = recommendation(values, set(), CODING_WORKLOAD, references, None)
    for row in rows:
        row["reference_score"] = score.get(row["slug"])
    rows.sort(key=lambda row: (row[CODING_RANKING_FIELD] is None,
                               -(row[CODING_RANKING_FIELD] or 0), row["slug"]))
    return {
        "as_of": snapshot["as_of"],
        "source": "Artificial Analysis public model-level evaluations",
        "ranking_score_field": CODING_RANKING_FIELD,
        "reference_slugs": references,
        "equal_family_diagnostic_weights": dict(zip((family for family, _ in CODING_WORKLOAD), EQUAL_CODING_WEIGHTS)),
        "fixed_weight_diagnostic": dict(zip((family for family, _ in CODING_WORKLOAD), WEIGHTS)),
        "rows": rows,
        "routing_use": "report_only",
    }


# Compare within a fixed publisher harness. Different harnesses on one
# benchmark share a fold because they evaluate the same benchmark cases.
VALIDATION_GROUPS = {
    "swe_bench_pro_v2": {"mini-swe-agent": {
        "gemini-4-argon": "Gemini 4 Argon (mini-swe-agent) high",
        "gemini-3-8-flash": "Gemini 3.8 Flash (mini-swe-agent) high",
        "glm-5-3": "GLM 5.3 (mini-swe-agent) max",
        "muse-spark-open": "Muse Spark Open (mini-swe-agent) xhigh",
    }},
    "swe_atlas_qna": {
        "Codex": {
            "gpt-6-2-astra": "GPT 6.2 Astra (Codex) max",
            "gpt-6-2-sol": "GPT 6.2 Sol (Codex) max",
            "gpt-6-1-terra": "GPT 6.1 Terra (Codex) max",
            "gpt-6-luna": "GPT 6 Luna (Codex) max",
        },
        "Antigravity CLI": {
            "gemini-4-neon": "Gemini 4 Neon (Antigravity CLI) xhigh",
            "gemini-4-hydrogen": "Gemini 4 Hydrogen (Antigravity CLI) xhigh",
            "gemini-4-carbon": "Gemini 4 Carbon (Antigravity CLI) high",
            "gemini-4-argon": "Gemini 4 Argon (Antigravity CLI) high",
            "gemini-3-8-flash": "Gemini 3.8 Flash (Antigravity CLI) high",
        },
    },
}


def validate_weights(report, external_benchmarks):
    """Cross-validate candidate weights against published benchmark outcomes."""
    recipes = {"fixed_60_25_15": WEIGHTS, "equal_families": EQUAL_CODING_WEIGHTS, "repo_only": (1, 0, 0)}
    variants = {row["slug"]: row for row in report["rows"]}
    predictions = {}
    for slug, row in variants.items():
        observations = {(metric, "AA model evaluation", "", ""): score
                        for metric, score in row["coding"].items() if score is not None}
        predictions[slug] = {name: available_mean(observations, CODING_WORKLOAD, weights)[0]
                             for name, weights in recipes.items()}

    folds = {}
    for benchmark, groups in VALIDATION_GROUPS.items():
        source = external_benchmarks.get(benchmark, {})
        outcomes = {row["published_label"]: row["displayed_score"] for row in source.get("rows", [])}
        pairs = []
        matched = {}
        for harness, labels in groups.items():
            slugs = [slug for slug, label in labels.items()
                     if label in outcomes and slug in variants
                     and (variants[slug]["published_effort"] or "").casefold() == label.split()[-1]
                     and all(score is not None for score in predictions[slug].values())]
            matched[harness] = {slug: outcomes[labels[slug]] for slug in slugs}
            for left, right in combinations(slugs, 2):
                actual = outcomes[labels[left]] - outcomes[labels[right]]
                if actual:
                    pairs.append((left, right) if actual > 0 else (right, left))
        if not pairs:
            continue
        scores = {}
        for name in recipes:
            differences = [predictions[left][name] - predictions[right][name] for left, right in pairs]
            correct = sum(delta > 0 for delta in differences)
            ties = sum(delta == 0 for delta in differences)
            scores[name] = {"correct": correct, "ties": ties, "agreement": (correct + .5 * ties) / len(pairs)}
        folds[benchmark] = {"source_status": source.get("status"), "source_url": source.get("source_url"),
                            "pairs": len(pairs), "harnesses": matched, "scores": scores}

    if len(folds) > 1:
        for benchmark, fold in folds.items():
            training = [item["scores"] for other, item in folds.items() if other != benchmark]
            means = {name: fsum(row[name]["agreement"] for row in training) / len(training) for name in recipes}
            selected = [name for name, score in means.items() if score == max(means.values())]
            fold["selected_on_training_folds"] = selected
            fold["selected_holdout_agreement"] = {name: fold["scores"][name]["agreement"] for name in selected}

    return {"method": "leave-one-publisher-benchmark-out", "recipes": recipes, "folds": folds,
            "status": "exploratory_shared_repository_lineage" if len(folds) > 1
            else "insufficient_benchmark_folds",
            "independent_benchmark_validation": False}


def workload_rankings(report, external_benchmarks):
    """Rank published variants on a named measure with its own score scale."""
    rows = report["rows"]
    tracks = {
        "coding": ("Available mean of Artificial Analysis coding tests", "percent", "direct", None,
                   report["ranking_score_field"]),
        "planning_proxy": ("AA-Briefcase", "Elo", "deliverables and planning proxy", "engineering_reference", "aa_briefcase_elo"),
        "long_context": ("AA-LCR", "percent", "direct", "engineering_reference", "aa_lcr"),
        "tool_workflows": ("AutomationBench-AA", "percent", "SaaS workflows", "engineering_reference", "automationbench_aa"),
        "factual_accuracy": ("AA-Omniscience accuracy", "percent", "factual evidence", "engineering_reference", "aa_omniscience_accuracy"),
        "non_hallucination": ("AA-Omniscience non-hallucination", "percent", "factual evidence", "engineering_reference", "aa_omniscience_non_hallucination_rate"),
    }
    output = {}
    for name, (benchmark, unit, scope, section, field) in tracks.items():
        entries = []
        for row in rows:
            source = (row.get(section) or {}) if section else row
            score = source.get(field)
            if score is not None and section and unit == "percent":
                score = round(100 * score, 3)
            entry = {"slug": row["slug"], "model": row["model"], "published_effort": row["published_effort"],
                     "enmaas_free": row["enmaas_free"], "score": score, "source_url": row["source_url"]}
            if name == "coding":
                for key in ("benchmark_count", "weighted_available_mean", "available_mean", "reference_score"):
                    entry[key] = row[key]
                entry["evidence_coverage_percent"] = row["equal_family_coverage_percent"]
                rates = row.get("company_usd_per_million") or {}
                cost = task_cost((rates.get("input"), rates.get("output")), CODING_COST_TOKENS)
                entry["estimated_enmaas_cost_usd"] = float(cost) if cost is not None else None
            entries.append(entry)
        entries.sort(key=lambda item: (item["score"] is None, -(item["score"] or 0), item["slug"]))
        output[name] = {"benchmark": benchmark, "unit": unit, "scope": scope}
        if name == "coding":
            free_rows = [entry for entry in entries if entry["enmaas_free"]]
            paid_rows = [entry for entry in entries if not entry["enmaas_free"]]
            candidates = sorted(
                (entry for entry in paid_rows
                 if entry["score"] is not None and entry["estimated_enmaas_cost_usd"] is not None),
                key=lambda entry: (entry["estimated_enmaas_cost_usd"], -entry["score"], entry["slug"]),
            )
            frontier = []
            for entry in candidates:
                if not frontier or entry["score"] > frontier[-1]["score"]:
                    frontier.append(entry)
            output[name]["cost_token_mix"] = dict(zip(("uncached_input", "output"), CODING_COST_TOKENS))
            output[name]["free"] = {"rows": free_rows}
            output[name]["paid"] = {"rows": paid_rows,
                                    "cost_quality_frontier": [entry["slug"] for entry in frontier]}
        else:
            output[name]["rows"] = entries

    # These publisher measurements are intentionally ranked only within the
    # same named harness. The labels include the publisher's reasoning effort.
    publisher_rows = {
        "repository_patching": ("swe_bench_pro_v2", (
            "Gemini 4 Argon (mini-swe-agent) high", "Inkling 2 Small (mini-swe-agent) xhigh",
            "GLM 5.3 (mini-swe-agent) max", "Muse Spark Open (mini-swe-agent) xhigh",
            "Claude Sonnet 5.5 (mini-swe-agent) xhigh", "Gemini 3.8 Flash (mini-swe-agent) high",
            "Claude Haiku 5.5 (mini-swe-agent) high",
        )),
        "repository_comprehension": ("swe_atlas_qna", (
            "Inkling 2 Small (mini-swe-agent) xhigh", "GLM 5.3 (mini-swe-agent) max",
        )),
    }
    for workload, (source_id, labels) in publisher_rows.items():
        published = external_benchmarks.get(source_id, {})
        scores = {row["published_label"]: row["displayed_score"] for row in published.get("rows", [])}
        entries = [{"published_variant": label, "score": scores.get(label)} for label in labels]
        entries.sort(key=lambda item: (item["score"] is None, -(item["score"] or 0), item["published_variant"]))
        output[workload] = {"benchmark": published.get("name", source_id), "unit": "percent",
                            "scope": "mini-swe-agent publisher run", "status": published.get("status", "unavailable"),
                            "source_url": published.get("source_url"), "rows": entries}
    output["review"] = {"benchmark": "ReviewBench", "scope": "published reviewer systems",
                        "status": "no reviewed same-harness candidate matches",
                        "source_url": external_benchmarks.get("reviewbench", {}).get("source_url"), "rows": []}
    return output
