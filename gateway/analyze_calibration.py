"""Evaluate calibrated public benchmark signals against paired free-route outcomes."""

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import permutations
import json
from math import fsum, log, sqrt
import os
from pathlib import Path

from calibrate_routing import ROOT, ROUTES
from public_benchmarks import CODING_WORKLOAD
from rankings import connected_to, fit_scores, pair_results, win_probability


PUBLISHED_VARIANTS = {
    "enmaas-muse-spark-open-xhigh": ("muse-spark-open", "Xhigh"),
    "rits/thinkingmachines/Inkling-2-Small": ("inkling-2-small", "Published setting"),
    "enmaas-glm-5-3-max": ("glm-5-3", "Max"),
}
SIGNALS = ("available_mean", "weighted_mean", "reference_head_to_head")


@dataclass(frozen=True)
class Example:
    case: str
    group: str
    workload: str
    challenger: str
    incumbent: str
    features: tuple
    wins: bool


def public_features(snapshot):
    panel = snapshot["public_benchmark_comparison"]
    evidence = {row["slug"]: row for row in panel["rows"]}
    observations = {
        slug: {(name, "historical model result", "", ""): score
               for name, score in row["coding"].items() if score is not None}
        for slug, row in evidence.items()
    }
    pairs = pair_results(observations, CODING_WORKLOAD)
    component = connected_to(panel["reference_slugs"][0], pairs)
    strengths = fit_scores(component, {edge: record for edge, record in pairs.items()
                                       if set(edge) <= component}, CODING_WORKLOAD)
    output = {}
    for alias, (slug, effort) in PUBLISHED_VARIANTS.items():
        row = evidence.get(slug, {})
        if (row.get("published_effort") != effort or not row.get("present_in_free_catalog")
                or any(row.get(field) is None for field in ("available_mean", "weighted_available_mean"))
                or slug not in strengths):
            continue
        output[alias] = (row["available_mean"] / 20, row["weighted_available_mean"] / 20, strengths[slug])
    return output


def observations(run, features):
    cases = defaultdict(dict)
    for row in run["results"]:
        alias = row["alias"]
        if alias not in ROUTES or alias in cases[row["case"]]:
            raise ValueError("Unexpected alias or duplicate measurement")
        cases[row["case"]][alias] = row
    counts = defaultdict(Counter)
    pairs = []
    for case, trials in cases.items():
        for alias, row in trials.items():
            counts[alias]["attempts"] += 1
            if row["status"] == 200 and type(row.get("pass")) is bool:
                counts[alias]["scored"] += 1
                counts[alias]["passes"] += row["pass"]
                counts[alias][row["workload"] + "_passed"] += row["pass"]
            else:
                counts[alias]["unscored"] += 1
        for challenger, incumbent in permutations(sorted(trials.keys() & features.keys()), 2):
            left, right = trials[challenger], trials[incumbent]
            if (left["group"], left["workload"]) != (right["group"], right["workload"]):
                raise ValueError("Case metadata differs between matched deployments")
            if any(row["status"] != 200 or type(row.get("pass")) is not bool for row in (left, right)):
                continue
            pairs.append(Example(
                case, left["group"], left["workload"], challenger, incumbent,
                tuple(l - r for l, r in zip(features[challenger], features[incumbent])),
                left["pass"] and not right["pass"],
            ))
    return counts, pairs


def fit_sigmoids(examples):
    if not examples or len({row.wins for row in examples}) < 2:
        return None
    rate = (sum(row.wins for row in examples) + 0.5) / (len(examples) + 1)
    result = []
    for index in range(len(SIGNALS)):
        intercept, coefficient = log(rate / (1 - rate)), 0.0
        for _ in range(600):
            errors = [win_probability(intercept + coefficient * row.features[index]) - row.wins
                      for row in examples]
            intercept -= 0.25 * fsum(errors) / len(errors)
            slope = fsum(error * row.features[index] for error, row in zip(errors, examples)) / len(errors)
            coefficient = max(0.0, coefficient - .25 * (slope + .10 * coefficient))
        result.append((intercept, coefficient))
    return result


def predict(parameters, example):
    return tuple(win_probability(intercept + slope * value)
                 for (intercept, slope), value in zip(parameters, example.features))


def brier(predictions, outcomes):
    return round(fsum((prediction - target) ** 2 for prediction, target in zip(predictions, outcomes))
                 / len(outcomes), 6)


def feature_rank(examples):
    basis = []
    for vector in {row.features for row in examples}:
        remaining = list(vector)
        for direction in basis:
            projection = fsum(a * b for a, b in zip(remaining, direction))
            remaining = [value - projection * axis for value, axis in zip(remaining, direction)]
        length = sqrt(fsum(value * value for value in remaining))
        if length > 1e-8:
            basis.append([value / length for value in remaining])
    return len(basis)


def fit_blend(examples):
    # Repeating a task with the same model pair cannot give independent
    # variation to tell three highly correlated benchmark signals apart.
    if feature_rank(examples) < len(SIGNALS):
        return None, "insufficient_independent_score_gaps"
    groups = sorted({example.group for example in examples})
    if len(groups) < 4:
        return None, "insufficient_training_groups"
    forecasts, labels = [], []
    for held_out_group in groups:
        params = fit_sigmoids([e for e in examples if e.group != held_out_group])
        if params is None:
            return None, "missing_outcomes_in_calibration_fold"
        for e in examples:
            if e.group == held_out_group:
                forecasts.append(predict(params, e))
                labels.append(e.wins)
    options = [(a / 20, b / 20, (20 - a - b) / 20)
               for a in range(21) for b in range(21 - a)]
    # Small shrinkage toward equal blending limits extreme weights on limited data.
    def loss(weights):
        predictions = [fsum(p * w for p, w in zip(row, weights)) for row in forecasts]
        return brier(predictions, labels) + 0.01 * fsum((w - 1 / 3) ** 2 for w in weights)
    return min(options, key=loss), "fit_on_grouped_out_of_fold_predictions"


def analyze(run, snapshot):
    features = public_features(snapshot)
    counts, pairs = observations(run, features)
    # Adjacent planning and review fixtures get measured outcomes, but a
    # coding benchmark signal is only calibrated on the coding task groups.
    coding = [row for row in pairs if row.workload in {"debug", "feature"}]
    held_out = set(run["held_out_groups"])
    train = [row for row in coding if row.group not in held_out]
    test = [row for row in coding if row.group in held_out]
    assert not ({row.group for row in train} & {row.group for row in test})

    weights, blend_status = fit_blend(train)
    parameters = fit_sigmoids(train)
    report = {
        "scope": "synthetic paired debugging and implementation pilot",
        "published_score_proxies": sorted(features),
        "measured_only_routes": sorted(ROUTES.keys() - features.keys()),
        "outcomes": {key: dict(values) for key, values in sorted(counts.items())},
        "training": {
            "groups": sorted({row.group for row in train}), "distinct_tasks": len({row.case for row in train}),
            "paired_examples": len(train), "wins": sum(row.wins for row in train),
            "independent_score_gap_dimensions": feature_rank(train),
        },
        "held_out": {
            "groups": sorted({row.group for row in test}), "distinct_tasks": len({row.case for row in test}),
            "paired_examples": len(test), "wins": sum(row.wins for row in test),
        },
        "blend_status": blend_status,
        "learned_weights": dict(zip(SIGNALS, weights)) if weights else None,
        "held_out_brier": None,
        "adopt_for_routing": False,
    }
    if parameters is not None and test:
        predictions = [predict(parameters, row) for row in test]
        labels = [row.wins for row in test]
        base_rate = sum(row.wins for row in train) / len(train)
        scores = {"base_rate": brier([base_rate] * len(test), labels)}
        scores.update({name: brier([row[index] for row in predictions], labels)
                       for index, name in enumerate(SIGNALS)})
        scores["equal_blend"] = brier([fsum(row) / len(row) for row in predictions], labels)
        if weights:
            scores["learned_blend"] = brier([fsum(p * w for p, w in zip(row, weights))
                                             for row in predictions], labels)
        report["held_out_brier"] = scores
        report["sigmoid_parameters"] = {name: {"intercept": bias, "slope": slope}
                                        for name, (bias, slope) in zip(SIGNALS, parameters)}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--catalog", type=Path, default=ROOT / "runtime/catalog.json")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = analyze(json.loads(args.run.read_text()), json.loads(args.catalog.read_text()))
    rendered = json.dumps(result, indent=2, allow_nan=False) + "\n"
    if args.output:
        os.umask(0o077)
        with args.output.open("x", encoding="utf-8") as handle:
            handle.write(rendered)
    print(rendered, end="")


if __name__ == "__main__":
    main()
