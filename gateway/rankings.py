"""Build workload scores from comparable Artificial Analysis measurements."""

from itertools import combinations
from math import exp, fsum

from policy import TOKEN_MIX, model_is_allowed, price, task_cost


WEIGHTS = (0.60, 0.25, 0.15)
# Values within a tuple are successive versions or alternatives for the same
# family. The first version available for both deployments gets one vote.
PATCH = ("frontiercode_v2_0", "frontiercode_v1_1")
TERMINAL = ("terminalbench_v4_1", "terminalbench_v4_0", "terminalbench_v2_1",
            "terminalbench_hard")
REPO = ("swe_atlas_qna",)
WORKLOADS = {
    "debug": (("patch", PATCH), ("terminal", TERMINAL), ("repo", REPO)),
    "feature": (("patch", PATCH), ("terminal", TERMINAL), ("repo", REPO)),
    "planning": (("planning", ("repo_plan_rubric",)), ("repo", REPO),
                 ("following_constraints", ("ifbench",))),
    "long_context": (("long_context", ("aa_lcr", "gdp_pdf")), ("repo", REPO),
                     ("following_constraints", ("ifbench",))),
    "review": (("review_findings", ("repo_review_rubric",)), ("repo", REPO),
               ("following_constraints", ("ifbench",))),
}
AGENT_METRICS = {
    ("frontiercode-v2.0", "FrontierCode-AA 2.0"): "frontiercode_v2_0",
    ("terminal-bench-v4", "Terminal-Bench 4.1"): "terminalbench_v4_1",
    ("swe-atlas-qna", "SWE-Atlas-QnA-AA"): "swe_atlas_qna",
}
LOCAL_METRICS = {"repo_plan_rubric", "repo_review_rubric"}
PUBLIC_PRICE_KEYS = (
    "price_1m_input_tokens", "price_1m_cache_hit_tokens",
    "price_1m_cache_write_tokens", "price_1m_output_tokens",
)
COMPOSITES = (
    "artificial_analysis_intelligence_index", "artificial_analysis_coding_index",
    "artificial_analysis_engineering_index", "artificial_analysis_strategy_and_ops_index",
)
PROMOTION_MARGIN = 0.55
TIE_MARGIN = 0.01
VERSION = 1


def normalized(value, maximum=1):
    number = price(value)
    return float(number / maximum) if number is not None and number <= maximum else None


def exact_model(models, deployment):
    model = models.get(deployment.get("aa_model_id")) or {}
    if (not model or not deployment.get("aa_model_name") or not deployment.get("aa_model_slug")
            or model.get("name") != deployment["aa_model_name"]
            or model.get("slug") != deployment.get("aa_model_slug")):
        return {}
    # The language model endpoint identifies effort variants by ID and name,
    # not by a separate effort attribute. Require the reviewed effort suffix.
    effort = deployment.get("reasoning_effort")
    if effort is not None:
        if not isinstance(effort, str) or not effort.strip():
            return {}
        if not model["name"].casefold().endswith(f" ({effort.casefold()})"):
            return {}
    elif model.get("reasoning_model") is True:
        return {}
    return model


def candidate_evidence(deployment, models, agents):
    model = exact_model(models, deployment)
    evaluation = model.get("evaluations") or {}
    values = {}
    for _, keys in {family for workload in WORKLOADS.values() for family in workload}:
        for key in keys:
            if key not in LOCAL_METRICS and (score := normalized(evaluation.get(key))) is not None:
                values[(key, "AA model evaluation", "", "")] = score

    harness = agents.get(deployment.get("aa_coding_agent_id")) or {}
    agent_model = harness.get("model") or {}
    agent = harness.get("agent") or {}
    harness_slug = agent.get("slug")
    exact_harness = (
        model and harness and not harness.get("is_router")
        and harness.get("provider") == deployment.get("aa_provider")
        and bool(harness.get("provider"))
        and agent_model.get("name") == model["name"]
        and agent_model.get("release_slug") == model["slug"]
        and agent_model.get("effort") == deployment.get("reasoning_effort")
        and isinstance(harness_slug, str) and bool(harness_slug)
        and harness_slug == deployment.get("aa_harness_slug")
    )
    if exact_harness:
        for item in harness.get("evaluations") or ():
            key = AGENT_METRICS.get((item.get("slug"), item.get("name")))
            version = item.get("agent_version")
            score = normalized(item.get("score"), 100)
            if key and isinstance(version, str) and version and score is not None:
                identity = (key, "AA coding agent", harness_slug, version)
                if identity in values and values[identity] != score:
                    raise ValueError("Conflicting results for the same coding harness evaluation")
                values[identity] = score

    for key, measured in (deployment.get("local_evaluations") or {}).items():
        if key not in LOCAL_METRICS:
            continue
        version = measured.get("version")
        digest = measured.get("harness")
        score = normalized(measured.get("score"))
        if isinstance(version, str) and version and isinstance(digest, str) and digest and score is not None:
            values[(key, "local fixture", digest, version)] = score

    return model, evaluation, values, (
        {"harness": agent.get("name"), "slug": harness_slug, "provider": harness["provider"],
         "score": harness.get("coding_agent_index")} if exact_harness else None
    )


def ranked_measurements(values, keys):
    """Use the published model metric first when the same benchmark is duplicated."""
    return sorted((item for item in values if item[0] in keys),
                  key=lambda item: (keys.index(item[0]), item[1] != "AA model evaluation", item))


def available_mean(values, workload, weights=WEIGHTS):
    # Average version results within each family; alternate harness reruns of
    # a version get one combined contribution, irrespective of repeat count.
    means = []
    for (_, keys), weight in zip(workload, weights):
        versions = []
        for metric in keys:
            observations = [value for identity, value in values.items() if identity[0] == metric]
            model_value = values.get((metric, "AA model evaluation", "", ""))
            if model_value is not None:
                versions.append(model_value)
            elif observations:
                versions.append(fsum(observations) / len(observations))
        if versions:
            means.append((weight, fsum(versions) / len(versions)))
    coverage = fsum(weight for weight, _ in means)
    return (round(100 * fsum(weight * mean for weight, mean in means) / coverage, 3)
            if coverage else None), round(100 * coverage)


def pair_results(values, workload):
    results = {}
    for left, right in combinations(sorted(values), 2):
        shared = values[left].keys() & values[right].keys()
        evidence = {}
        for family, keys in workload:
            matches = ranked_measurements(shared, keys)
            if matches:
                metric = matches[0]
                difference = values[left][metric] - values[right][metric]
                evidence[family] = 0.5 if abs(difference) <= TIE_MARGIN + 1e-12 else float(difference > 0)
        if evidence:
            results[left, right] = evidence
    return results


def connected_to(start, pairs):
    component = {start}
    while True:
        expanded = component | {item for pair in pairs if component.intersection(pair) for item in pair}
        if expanded == component:
            return component
        component = expanded


def win_probability(delta):
    tail = exp(-abs(delta))
    return 1 / (1 + tail) if delta >= 0 else tail / (1 + tail)


def fit_scores(ids, contrasts, workload, omitted=None):
    weights = dict(zip((family for family, _ in workload), WEIGHTS))
    counts = {family: sum(family in evidence for evidence in contrasts.values()) for family in weights}
    trials = [
        (left, right, outcome, weights[family] * max(len(ids) - 1, 1) / counts[family])
        for (left, right), evidence in contrasts.items()
        for family, outcome in evidence.items() if family != omitted
    ]
    scores = dict.fromkeys(sorted(ids), 0.0)
    # Fixed quadratic regularization keeps unanimous and sparse fits finite.
    # The weighted curvature upper bound gives a conservative gradient step.
    degree = dict.fromkeys(scores, 0.0)
    for left, right, _, weight in trials:
        degree[left] += weight
        degree[right] += weight
    penalty = 0.10
    step = 1 / (penalty + 0.5 * max(degree.values(), default=0))
    for _ in range(1000):
        gradient = {key: -penalty * value for key, value in scores.items()}
        for left, right, outcome, weight in trials:
            increment = weight * (outcome - win_probability(scores[left] - scores[right]))
            gradient[left] += increment
            gradient[right] -= increment
        if max(map(abs, gradient.values()), default=0) < 1e-9:
            break
        scores = {key: scores[key] + step * gradient[key] for key in scores}
    return scores


def recommendation(values, eligible, workload, references, incumbent):
    pairs = pair_results(values, workload)
    # A fixed reference panel keeps the scale stable across refreshes. Prevent
    # an order from being published between unrelated comparison components.
    component = connected_to(references[0], pairs) if references else set()
    comparable = (bool(references) and set(references) <= component
                  and all(any(reference in pair for pair in pairs) for reference in references))
    if not comparable:
        return {}, [incumbent] if incumbent in eligible else [], "reference_panel_incomplete"

    connected_pairs = {pair: empirical for pair, empirical in pairs.items() if set(pair) <= component}
    strengths = fit_scores(component, connected_pairs, workload)
    relative = {key: round(100 * fsum(win_probability(score - strengths[ref])
                                     for ref in references) / len(references), 3)
                for key, score in strengths.items()}
    if incumbent not in eligible:
        return relative, [], "incumbent_unavailable"
    if incumbent not in strengths:
        return relative, [incumbent], "incumbent_insufficient_overlap"

    primary = workload[0][0]
    variants = {family: fit_scores(component, connected_pairs, workload, omitted=family)
                for family, _ in workload}
    approved = []
    for challenger in sorted((eligible & strengths.keys()) - {incumbent}):
        pair = tuple(sorted((incumbent, challenger)))
        empirical = connected_pairs.get(pair, {})
        if len(empirical) < 2 or primary not in empirical:
            continue
        # Require a meaningful margin and direction stability when removing
        # any one benchmark family, as well as agreement in the primary test.
        wins_primary = empirical[primary] if challenger == pair[0] else 1 - empirical[primary]
        if (wins_primary == 1
                and win_probability(strengths[challenger] - strengths[incumbent]) >= PROMOTION_MARGIN
                and all(scores[challenger] > scores[incumbent] for scores in variants.values())):
            approved.append(challenger)
    approved.sort(key=lambda key: (-relative[key], key))
    return relative, [*approved, incumbent], "evidence_supported" if approved else "retain_incumbent"


def comparison(evidence, deployments, enmaas_prices=None, *, ranking_policy=None):
    models = evidence["models"]["rows"]
    agents = evidence.get("coding_agents", {}).get("rows", {})
    ranking_policy = ranking_policy or {}
    reference_ids = ranking_policy.get("reference_ids", [])
    if not isinstance(reference_ids, list):
        raise ValueError("Ranking reference_ids must be an array")
    references = tuple(reference_ids)
    if (any(not isinstance(ref, str) or not ref for ref in references)
            or len(set(references)) != len(references)):
        raise ValueError("Invalid or duplicate ranking reference ID")
    incumbents = ranking_policy.get("incumbents", {})
    if (not isinstance(incumbents, dict) or any(task not in WORKLOADS or not isinstance(identifier, str)
                                                or not identifier for task, identifier in incumbents.items())):
        raise ValueError("Invalid ranking incumbent")
    ids = [deployment["id"] for deployment in deployments]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate deployment ID")
    measurements = {d["id"]: candidate_evidence(d, models, agents) for d in deployments}
    output = {}
    for task, workload in WORKLOADS.items():
        # Planning is a report category; its token mix is a provisional estimate.
        mix = TOKEN_MIX.get(task, (30_000, 100_000, 20_000, 8_000))
        rows = []
        values = {}
        eligible = set()
        metric_keys = {key for _, keys in workload for key in keys}
        for deployment in deployments:
            identifier = deployment["id"]
            model, evaluation, data, harness = measurements[identifier]
            public = tuple((model.get("pricing") or {}).get(key) for key in PUBLIC_PRICE_KEYS)
            actual = tuple(deployment.get("actual_provider_usd_per_million", [None] * 4))
            marginal = tuple(deployment.get("company_usd_per_million", [None] * 4))
            public_cost, provider_cost, marginal_cost = (task_cost(rates, mix) for rates in (public, actual, marginal))
            free_verified = deployment.get("class") == "company_free" and marginal_cost == 0
            class_allowed = free_verified or (deployment.get("class") == "paid" and provider_cost is not None)
            allowed = model_is_allowed(deployment["model"])
            if deployment.get("approved") is True and allowed and class_allowed:
                eligible.add(identifier)
            chosen = {key: value for key, value in data.items() if key[0] in metric_keys}
            # Explicit reference variants can calibrate the score without
            # becoming an authorized deployment or routing candidate.
            if allowed and (identifier in eligible or identifier in references):
                values[identifier] = chosen
            mean, coverage = available_mean(chosen, workload)
            row = {
                "id": identifier,
                "model": deployment["model"],
                "provider": deployment["provider"],
                "reasoning_effort": deployment.get("reasoning_effort"),
                "context_tokens": deployment.get("context_tokens"),
                "streaming_tools": deployment.get("streaming_tools"),
                "first_answer_ms": deployment.get("first_answer_ms"),
                "availability": deployment.get("availability"),
                "model_policy_allows": allowed,
                "enmaas_company_rate": (enmaas_prices or {}).get((deployment["model"], deployment["provider"]))
                if deployment.get("gateway") == "enmaas" else None,
                "benchmark_scores": {key: evaluation.get(key) for key in sorted(metric_keys)},
                "reported_composites": {key: evaluation.get(key) for key in COMPOSITES},
                "reported_proxies": {"aa_briefcase_elo": evaluation.get("aa_briefcase_elo")}
                if task in {"planning", "review"} else {},
                "coding_agent": harness,
                "evidence": [
                    {"benchmark": metric, "source": source, "harness": name or None, "version": version or None,
                     "score_percent": round(100 * score, 3)}
                    for (metric, source, name, version), score in sorted(chosen.items())
                ],
                "available_mean": mean,
                "evidence_coverage_percent": coverage,
                "usd_per_million": {"public_list": public, "actual_provider": actual, "company_marginal": marginal},
                "task_cost_usd": {
                    "public_list": format_cost(public_cost),
                    "actual_provider": format_cost(provider_cost),
                    "company_marginal": format_cost(marginal_cost),
                },
            }
            rows.append(row)

        relative, recommended, status = recommendation(values, eligible, workload, references, incumbents.get(task))
        for row in rows:
            row["ranking_score"] = relative.get(row["id"])
        rows.sort(key=lambda row: (row["ranking_score"] is None, -(row["ranking_score"] or 0), row["id"]))
        output[task] = {
            "ranking_version": VERSION,
            "source": "Artificial Analysis",
            "reference_ids": references,
            "incumbent": incumbents.get(task),
            "ranking_status": status,
            "weights": dict(zip((family for family, _ in workload), WEIGHTS)),
            "token_mix": dict(zip(("uncached", "read", "write", "output"), mix)),
            "ranked_approved_ids": recommended,
            "candidates": rows,
        }
    return output


def format_cost(value):
    return str(value) if value is not None else None
