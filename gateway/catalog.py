"""Refresh Artificial Analysis evidence without reading repository or prompt data."""
import argparse
import csv
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
import json
import os
import subprocess
from pathlib import Path
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from benchmark_sources import refresh_public_sources
from public_benchmarks import public_comparison, validate_weights, workload_rankings
from rankings import comparison

BASE = "https://artificialanalysis.ai/api/v2"
MODELS = "/language/models"
CODING = "/language/agents/coding"
PROVIDERS = "/language/providers"
MAX_RESPONSE = 16 * 1024 * 1024


class CatalogError(Exception):
    pass


class TierRestriction(CatalogError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def retry_delay(header, attempt):
    if header:
        try:
            seconds = int(header)
        except ValueError:
            try:
                seconds = (parsedate_to_datetime(header) - datetime.now(timezone.utc)).total_seconds()
            except (ValueError, TypeError, OverflowError):
                seconds = 2 ** attempt
        return max(0, seconds)
    return 2 ** attempt


def fetcher(key):
    opener = build_opener(NoRedirect())

    def fetch(path, page):
        url = BASE + path + "?" + urlencode({"page": page})
        request = Request(url, headers={"x-api-key": key, "Accept": "application/json"})
        for attempt in range(4):
            try:
                with opener.open(request, timeout=20) as response:
                    raw = response.read(MAX_RESPONSE + 1)
                    if len(raw) > MAX_RESPONSE:
                        raise CatalogError(f"{path} response exceeded size limit")
                    try:
                        return json.loads(raw)
                    except ValueError:
                        raise CatalogError(f"{path} returned invalid JSON") from None
            except HTTPError as error:
                code = error.code
                delay = retry_delay(error.headers.get("Retry-After"), attempt) if code == 429 else 2 ** attempt
                error.close()
                if code == 403:
                    raise TierRestriction(f"{path} returned 403") from None
                if code not in {429, 500, 502, 503, 504} or attempt == 3 or delay > 60:
                    raise CatalogError(f"{path} returned HTTP {code}") from None
            except (URLError, TimeoutError, OSError):
                if attempt == 3:
                    raise CatalogError(f"{path} is unavailable") from None
                delay = 2 ** attempt
            time.sleep(delay)
        raise AssertionError("retry loop exhausted")

    return fetch


def pages(fetch, path):
    rows = {}
    for page in range(1, 101):
        payload = fetch(path, page)
        if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
            raise CatalogError(f"{path} returned an invalid data envelope")
        pagination = payload.get("pagination")
        if (not isinstance(pagination, dict) or pagination.get("page") != page
                or type(pagination.get("has_more")) is not bool):
            raise CatalogError(f"{path} returned inconsistent pagination")
        for row in payload["data"]:
            identifier = row.get("id") if isinstance(row, dict) else None
            if not isinstance(identifier, str) or not identifier or identifier in rows:
                raise CatalogError(f"{path} returned an invalid or duplicate identifier")
            rows[identifier] = row
        if not pagination["has_more"]:
            return {"tier": payload.get("tier"), "source": BASE + path, "rows": rows}
    raise CatalogError(f"{path} exceeded the page limit")


def refresh(fetch, output, deployments=(), enmaas_prices=None, *, ranking_policy=None,
            free_tier_only=False, public_evidence=None, external_benchmarks=False, refresh_signature=None):
    restrictions = {}
    if free_tier_only:
        models = pages(fetch, MODELS + "/free")
        restrictions.update(dict.fromkeys(("pro_models", "coding_agents", "providers"), "not requested in Free-tier mode"))
    else:
        try:
            models = pages(fetch, MODELS)
        except TierRestriction as error:
            restrictions["pro_models"] = str(error)
            models = pages(fetch, MODELS + "/free")
    if not models["rows"]:
        raise CatalogError("model catalog is empty")

    evidence = {"models": models}
    if not free_tier_only:
        for name, path in (("coding_agents", CODING), ("providers", PROVIDERS)):
            try:
                evidence[name] = pages(fetch, path)
            except TierRestriction as error:
                restrictions[name] = str(error)
    snapshot = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "restrictions": restrictions,
        "evidence": evidence,
        "comparison": comparison(evidence, deployments, enmaas_prices, ranking_policy=ranking_policy),
    }
    if public_evidence is not None:
        snapshot["public_benchmark_comparison"] = public_comparison(public_evidence, models["rows"])
    if external_benchmarks:
        try:
            with output.open(encoding="utf-8") as file:
                prior = json.load(file).get("external_benchmarks", {})
        except (OSError, ValueError, AttributeError):
            prior = {}
        snapshot["external_benchmarks"] = refresh_public_sources(prior)
    if public_evidence is not None:
        snapshot["public_workload_rankings"] = workload_rankings(
            snapshot["public_benchmark_comparison"], snapshot.get("external_benchmarks", {})
        )
        snapshot["public_weight_validation"] = validate_weights(
            snapshot["public_benchmark_comparison"], snapshot.get("external_benchmarks", {})
        )
    if refresh_signature is not None:
        snapshot["refresh_signature"] = refresh_signature
    atomic_write(output, snapshot)
    return snapshot


def refresh_input_signature(reviewed_inputs):
    """Fingerprint approved scoring inputs. Discovery by itself is report-only."""
    digest = sha256()
    for path in reviewed_inputs:
        if path is not None:
            digest.update(sha256(path.read_bytes()).digest())
    return digest.hexdigest()

def refresh_is_current(output, signature):
    if not output.exists():
        return False
    snapshot = json.loads(output.read_text(encoding="utf-8"))
    return snapshot.get("refresh_signature") == signature


def discover_models(fetch, output, baseline):
    models = pages(fetch, MODELS + "/free")
    if not models["rows"]:
        raise CatalogError("model catalog is empty")

    current = set(models["rows"])
    if output.exists():
        previous = json.loads(output.read_text(encoding="utf-8"))
        known = set(previous["known_model_ids"])
        discoveries = previous["discoveries"]
    elif baseline is not None and baseline.exists():
        previous = json.loads(baseline.read_text(encoding="utf-8"))
        known = set(previous["evidence"]["models"]["rows"])
        discoveries = {}
    else:
        known = current
        discoveries = {}

    added = sorted(current - known)
    checked_at = datetime.now(timezone.utc).isoformat()
    for model_id in added:
        model = models["rows"][model_id]
        discoveries[model_id] = {
            "first_seen_at": checked_at,
            "name": model.get("name"),
            "slug": model.get("slug"),
            "release_date": model.get("release_date"),
        }
    snapshot = {
        "checked_at": checked_at,
        "source": models["source"],
        "current_model_count": len(current),
        "known_model_ids": sorted(known | current),
        "latest_new_model_ids": added,
        "discoveries": discoveries,
    }
    atomic_write(output, snapshot)
    return snapshot


def leaderboard_labels(record):
    labels = {row.get("published_label") or row.get("Model") for row in record.get("rows", [])}
    for table in record.get("tables", []):
        columns = [cell["text"].casefold() for cell in table["headers"][0]]
        for column in ("model", "agent"):
            if column in columns:
                index = columns.index(column)
                labels.update(row[index] for row in table["rows"] if index < len(row))
                break
    return {label for label in labels if isinstance(label, str) and label}


def enmaas_model_ids(dialect):
    keychain = str(Path.home() / "Library/Keychains/login.keychain-db")
    key = subprocess.run(
        ["/usr/bin/security", "find-generic-password", "-s", "enmaas-api-key",
         "-a", os.environ["AA_KEYCHAIN_ACCOUNT"], "-w", keychain],
        capture_output=True, check=True, text=True, timeout=10,
    ).stdout.strip()
    if not key:
        raise CatalogError("EnMaaS credential is empty")
    auth = ({"x-api-key": key, "anthropic-version": "2023-06-01"} if dialect == "anthropic"
            else {"Authorization": "Bearer " + key})
    request = Request("https://work-provider.example.invalid/v1/models",
                      headers={**auth, "Accept": "application/json"})
    with build_opener(NoRedirect()).open(request, timeout=20) as response:
        raw = response.read(MAX_RESPONSE + 1)
    if len(raw) > MAX_RESPONSE:
        raise CatalogError("EnMaaS catalog exceeded size limit")
    rows = json.loads(raw)["data"]
    ids = {row["id"] for row in rows}
    if not ids or not all(isinstance(value, str) and value for value in ids):
        raise CatalogError("EnMaaS returned no valid model IDs")
    return ids


def discovery_sources(output, baseline, *, refresh_feeds=refresh_public_sources, enmaas_ids=enmaas_model_ids):
    previous = json.loads(output.read_text(encoding="utf-8")) if output.exists() else {}
    sources = previous.get("sources", {})
    monthly = json.loads(baseline.read_text(encoding="utf-8")) if baseline and baseline.exists() else {}
    benchmarks = monthly.get("external_benchmarks", {})
    checked_at = datetime.now(timezone.utc).isoformat()

    def update(name, labels, record, baseline_labels=None):
        prior = sources.get(name, {})
        known = set(prior.get("known_labels", baseline_labels or labels))
        added = sorted(labels - known)
        discoveries = dict(prior.get("discoveries", {}))
        discoveries.update(dict.fromkeys(added, checked_at))
        sources[name] = {**record, "last_success_at": checked_at, "current_count": len(labels),
                         "known_labels": sorted(known | labels), "new_labels": added, "discoveries": discoveries}

    def unavailable(name, record):
        prior = sources.get(name, {})
        status = "stale" if "last_success_at" in prior else "unavailable"
        sources[name] = {**prior, **record, "new_labels": [], "status": status}

    for name, record in refresh_feeds({}).items():
        metadata = {field: record[field] for field in ("name", "source_url", "status") if field in record}
        labels = leaderboard_labels(record) if record["status"] == "fresh" else set()
        if labels:
            update(name, labels, metadata, leaderboard_labels(benchmarks.get(name, {})))
        else:
            unavailable(name, {**metadata, "reason": record.get("error", "No readable leaderboard labels")})
    for name, dialect in (("enmaas", "openai"), ("enmaas_anthropic", "anthropic")):
        metadata = {"name": "EnMaaS model discovery", "dialect": dialect,
                    "source_url": "https://work-provider.example.invalid/v1/models"}
        try:
            ids = enmaas_ids(dialect)
        except (OSError, ValueError, KeyError, TypeError, CatalogError, subprocess.SubprocessError) as error:
            unavailable(name, {**metadata, "reason": type(error).__name__})
        else:
            update(name, ids, {**metadata, "status": "fresh"})
    snapshot = {"checked_at": checked_at, "sources": sources}
    atomic_write(output, snapshot)
    return snapshot


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
        try:
            json.dump(data, file, indent=2, allow_nan=False)
            file.write("\n")
            file.flush()
            os.fsync(file.fileno())
            file.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--deployments", type=Path)
    parser.add_argument("--discover-only", action="store_true")
    parser.add_argument("--discovery-baseline", type=Path)
    parser.add_argument("--source-discovery", type=Path)
    parser.add_argument("--skip-unchanged", action="store_true")
    parser.add_argument("--enmaas-pricing", type=Path)
    parser.add_argument("--ranking-policy", type=Path)
    parser.add_argument("--free-tier-only", action="store_true")
    parser.add_argument("--public-evidence", type=Path)
    parser.add_argument("--external-benchmarks", action="store_true")
    args = parser.parse_args()
    if not args.discover_only and args.deployments is None:
        parser.error("--deployments is required for a full refresh")
    try:
        signature = None
        if not args.discover_only:
            signature = refresh_input_signature(
                (args.deployments, args.enmaas_pricing, args.ranking_policy, args.public_evidence),
            )
            if args.skip_unchanged and refresh_is_current(args.output, signature):
                return
        key = os.environ.get("AA_API_KEY")
        if not key:
            sys.exit("AA_API_KEY is unavailable to the catalog job")
        if args.discover_only:
            try:
                discover_models(fetcher(key), args.output, args.discovery_baseline)
            finally:
                if args.source_discovery:
                    discovery_sources(args.source_discovery, args.discovery_baseline)
            return
        with args.deployments.open(encoding="utf-8") as file:
            deployments = json.load(file)
        prices = {}
        if args.enmaas_pricing:
            with args.enmaas_pricing.open(encoding="utf-8", newline="") as file:
                for row in csv.DictReader(file):
                    identity = (row["model"], row["provider"])
                    if identity in prices:
                        raise CatalogError("duplicate EnMaaS model and provider")
                    prices[identity] = {
                        "input_usd_per_million": row["input_usd_per_million"] or None,
                        "output_usd_per_million": row["output_usd_per_million"] or None,
                        "status": row["status"],
                    }
        ranking_policy = None
        if args.ranking_policy:
            with args.ranking_policy.open(encoding="utf-8") as file:
                ranking_policy = json.load(file)
        public_evidence = None
        if args.public_evidence:
            with args.public_evidence.open(encoding="utf-8") as file:
                public_evidence = json.load(file)
        refresh(fetcher(key), args.output, deployments, prices, ranking_policy=ranking_policy,
                free_tier_only=args.free_tier_only, public_evidence=public_evidence,
                external_benchmarks=args.external_benchmarks, refresh_signature=signature)
    except (CatalogError, ValueError, OSError, KeyError, TypeError) as error:
        sys.exit(f"Catalog refresh did not publish a snapshot: {error}")


if __name__ == "__main__":
    main()
