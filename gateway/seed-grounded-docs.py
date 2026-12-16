"""Seed Grounded Docs from the project's public documentation manifest."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import json
import os
import re
import subprocess
import time

root = Path(__file__).resolve().parent
runtime = root / "runtime/grounded-docs"
index = runtime / "index"
cli = runtime / "node_modules/.bin/docs-mcp-server"
manifest = root / "grounded-docs-sources.json"


def seed(entry):
    library, url, max_pages, *scope = entry
    args = [str(cli), "scrape", library, url, "--store-path", str(index),
            "--no-telemetry", "--no-logo", "--embedding-model", "",
            "--max-pages", str(max_pages), "--max-depth", "3", "--max-concurrency", "2",
            "--scrape-mode", "fetch", "--scope", scope[0] if scope else "subpages"]
    if len(scope) > 1:
        args.extend(["--include-pattern", scope[1]])
    if library == "swift":
        source = runtime / "swift-book-source/TSPL.docc"
        config = runtime / "swift-local-ingestion.json"
        if not source.is_dir() or not config.is_file():
            return {"library": library, "source": url, "status": "local Swift Book checkout unavailable"}
        args[3] = source.as_uri()
        args.extend(["--config", str(config)])
    env = {k: v for k, v in os.environ.items() if k in
           {"PATH", "HOME", "TMPDIR", "LANG", "LC_ALL", "SSL_CERT_FILE", "NODE_EXTRA_CA_CERTS"}}
    for attempt in range(2):
        try:
            run = subprocess.run(args, capture_output=True, text=True, env=env, timeout=135)
        except subprocess.TimeoutExpired:
            return {"library": library, "source": url, "status": "timeout"}
        combined = run.stdout + "\n" + run.stderr
        count = re.search(r"Successfully scraped (\d+) pages?", combined)
        if run.returncode == 0 and count and int(count[1]) > 0:
            return {"library": library, "source": url, "status": "indexed", "pages": int(count[1])}
        if re.search(r"already exists|already indexed", combined, re.I):
            return {"library": library, "source": url, "status": "present"}
        if attempt == 0 and re.search(r"SQLITE_BUSY|locked", combined, re.I):
            time.sleep(0.8)
            continue
        lines = [x.strip() for x in combined.splitlines() if re.search(r"error|failed|successfully", x, re.I)]
        return {"library": library, "source": url, "status": "unverified", "diagnostic": " ".join(lines[-2:])[:300]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("libraries", nargs="*")
    arguments = parser.parse_args()
    entries = [entry for group in json.loads(manifest.read_text()).values() for entry in group]
    if arguments.libraries:
        names = {entry[0] for entry in entries}
        if set(arguments.libraries) - names:
            parser.error("Unknown library name.")
        entries = [entry for entry in entries if entry[0] in arguments.libraries]
    report = runtime / f"seed-{time.strftime('%Y%m%d-%H%M%S')}.jsonl"
    with report.open("x") as out, ThreadPoolExecutor(max_workers=3) as pool:
        for result in pool.map(seed, entries):
            line = json.dumps(result, ensure_ascii=False)
            print(line, flush=True)
            out.write(line + "\n")
            out.flush()
    print("Report:", report, flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    main()
