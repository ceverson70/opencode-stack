"""Local memory policy for the OpenCode plugin. Input and output are JSON on stdio."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
from urllib.request import ProxyHandler, Request, build_opener

CATEGORIES = ("workflow", "testing", "communication", "review")
TYPES = ("checkpoint", "fact", "preference")
QUESTIONS = {
    "checkpoint": ("sprint", "Would this note help resume engineering work in the current sprint?",
                   "Concrete progress, test result, decision, failed approach, or blocker useful when resuming",
                   "Filler, ordinary chatter, one-off instruction, or unsupported guess without evidence"),
    "fact": ("fact", "Does the evidence support a fact about how this repository works?",
             "Durable repository fact supported by a current source",
             "Temporary progress, one-time status, or speculation without a supporting source"),
    "preference": ("preference",
                   "Does the evidence state a persistent future rule or several independent corrections, or does it limit this instruction to this particular run? Judge only the Evidence field.",
                   "Evidence explicitly says this is a rule for future work, or describes repeated independent feedback",
                   "Evidence applies only to the current task, run, deadline, or session, or offers no durable signal"),
}
SECRET = re.compile(
    r"(?i)-----BEGIN [^-]+PRIVATE KEY-----|(?:bearer|api[_ -]?key|access[_ -]?token|password|secret)\s*[:=]\s*\S{8,}"
    r"|\b(?:sk-(?:proj-)?|gh[pousr]_|github_pat_|AKIA)[a-zA-Z0-9_-]{12,}"
)
HOME = Path.home()
REVIEWS = frozenset({"approve", "reject", "defer"})
FEEDBACK_SCHEMA = """
    CREATE TABLE IF NOT EXISTS preference_feedback (
      id INTEGER PRIMARY KEY, project TEXT, category TEXT, proposal TEXT,
      context TEXT, review TEXT CHECK(review IN ('approve', 'reject', 'defer')),
      review_type TEXT, model_choice TEXT, recorded TEXT DEFAULT CURRENT_TIMESTAMP
    )
"""


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def classify(candidate):
    accepted, instruction, positive, negative = QUESTIONS[candidate["kind"]]
    body = {
        "model": "strands-decider:2b-nvfp4",
        "state": ("Evidence: " + candidate["evidence"] + "\nCandidate note: " + candidate["text"])[:3500],
        "keep_alive": "5m",
        "questions": {"memory": {
            "type": "choice", "instructions": instruction,
            "criteria": {accepted: positive, "skip": negative},
        }},
    }
    request = Request("http://127.0.0.1:11434/v1/systemone", json.dumps(body).encode(),
                      {"Content-Type": "application/json"})
    try:
        with build_opener(ProxyHandler({})).open(request, timeout=18) as response:
            answer = json.loads(response.read(65536))["answers"]["memory"]
        if not answer.get("abstain") and not answer.get("low_confidence") and answer["choice"] in {accepted, "skip"}:
            return answer["choice"]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return "unavailable"


def source_hash(root, name):
    if not name:
        return None
    try:
        supplied = Path(name)
        if supplied.is_absolute() or any(
            part.startswith(".env") or part in {".git", ".ssh", ".aws", ".npmrc", ".netrc"}
            for part in supplied.parts
        ):
            return None
        path = (root / supplied).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file() or path.stat().st_size > 2_000_000:
            return None
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except (OSError, ValueError):
        return None


class Memory:
    def __init__(self, root, state_dir=None):
        self.root = Path(root).resolve(strict=True)
        if self.root in {Path("/"), HOME}:
            raise ValueError("Start the session in the project directory.")
        self.project = "opencode-" + digest(str(self.root))[:20]
        self.directory = state_dir or HOME / ".engram" / "opencode-policy"
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.directory / "policy.sqlite3", isolation_level=None, timeout=25)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS notes (
              project TEXT, id TEXT, topic TEXT, kind TEXT, category TEXT,
              session TEXT, text TEXT, evidence TEXT, source TEXT, fingerprint TEXT,
              replaced TEXT, recorded TEXT DEFAULT CURRENT_TIMESTAMP,
              PRIMARY KEY (project, id)
            );
            CREATE INDEX IF NOT EXISTS notes_topic ON notes(project, topic);
        """)
        self.migrate_feedback()

    def migrate_feedback(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            self.db.execute(FEEDBACK_SCHEMA)
            schema = self.db.execute(
                "SELECT sql FROM sqlite_schema WHERE type='table' AND name='preference_feedback'"
            ).fetchone()[0]
            if "'defer'" not in schema:
                self.db.execute("ALTER TABLE preference_feedback RENAME TO preference_feedback_v1")
                self.db.execute(FEEDBACK_SCHEMA)
                self.db.execute("""
                    INSERT INTO preference_feedback
                      (id, project, category, proposal, context, review, review_type, model_choice, recorded)
                    SELECT id, project, category, proposal, context, review, review_type, model_choice, recorded
                    FROM preference_feedback_v1
                """)
                self.db.execute("DROP TABLE preference_feedback_v1")
            self.db.commit()
        finally:
            if self.db.in_transaction:
                self.db.rollback()

    def latest(self, topic):
        return self.db.execute(
            "SELECT * FROM notes WHERE project=? AND topic=? ORDER BY rowid DESC LIMIT 1",
            (self.project, topic),
        ).fetchone()

    def prepare(self, candidate, verdict):
        kind, topic, category = (candidate[k] for k in ("kind", "topic", "category"))
        if kind not in TYPES or category not in CATEGORIES or not re.fullmatch(r"[a-z0-9][a-z0-9/-]{0,79}", topic):
            raise ValueError("Use a stable topic, a supported kind, and a supported category.")
        if any(not isinstance(candidate[k], str) or len(candidate[k]) > limit
               for k, limit in (("text", 2200), ("evidence", 1000), ("source", 240))):
            raise ValueError("Use a short note and short evidence references.")
        if not candidate["text"].strip() or not candidate["evidence"].strip():
            raise ValueError("A note and evidence are both required.")
        if SECRET.search("\n".join(candidate[k] for k in ("text", "evidence", "source"))):
            raise ValueError("Possible credential detected. Remove it before saving.")
        expected = {"checkpoint": "sprint", "fact": "fact", "preference": "preference"}[kind]
        if verdict != expected:
            return {"action": "skip", "reason": verdict}
        fingerprint = source_hash(self.root, candidate["source"])
        if kind == "fact" and not fingerprint:
            raise ValueError("Durable facts require a readable project-relative source file.")
        prior = self.latest(topic) if kind != "checkpoint" else None
        if prior and prior["kind"] != kind:
            raise ValueError("Use the prior entry's kind when changing a durable topic.")
        if prior and prior["text"] == candidate["text"] and prior["fingerprint"] == fingerprint:
            return {"action": "duplicate"}
        if prior and prior["category"] != category:
            raise ValueError("Keep the existing category when replacing a durable entry.")
        action = "replace" if prior else ("review" if kind == "preference" else "save")
        return {
            "action": action, "old_id": prior["id"] if prior else None,
            "old_text": prior["text"] if prior else None, "fingerprint": fingerprint,
        }

    def engram(self, title, body, topic, kind):
        env = {
            "PATH": "/usr/bin:/bin", "HOME": str(HOME), "ENGRAM_DATA_DIR": str(self.directory / "engram"),
            "ENGRAM_CLOUD_AUTOSYNC": "0", "ENGRAM_NO_UPDATE_CHECK": "1",
        }
        result = subprocess.run(
            [str(HOME / ".local/bin/engram"), "save", title, body,
             "--project", self.project, "--type", kind, "--topic", topic],
            cwd=self.root, env=env, capture_output=True, timeout=18,
        )
        if result.returncode or b"Memory saved:" not in result.stdout:
            raise ValueError("Engram could not save this entry.")

    def commit(self, candidate, session, verdict, plan, review):
        kind, topic, category = (candidate[k] for k in ("kind", "topic", "category"))
        self.db.execute("BEGIN IMMEDIATE")
        try:
            current = self.prepare(candidate, verdict)
            if current != plan:
                raise ValueError("The evidence or current memory changed during review. Recheck and propose it again.")
            action = current["action"]
            if action in {"skip", "duplicate"}:
                return current
            if action in {"replace", "review"} and review not in REVIEWS:
                return {"action": "cancelled"}
            if kind == "preference" and action in {"replace", "review"}:
                self.db.execute(
                    "INSERT INTO preference_feedback(project,category,proposal,context,review,review_type,model_choice) "
                    "VALUES (?,?,?,?,?,?,?)",
                    (self.project, category, candidate["text"], candidate["evidence"], review, action, verdict),
                )
            if action in {"replace", "review"} and review in {"reject", "defer"}:
                self.db.commit()
                return {"action": "declined" if review == "reject" else "deferred"}
            identity = digest(json.dumps([
                topic, kind, candidate["text"], candidate["evidence"], current["fingerprint"],
                current["old_id"], session if kind == "checkpoint" else None,
            ], ensure_ascii=False))
            prior = self.db.execute(
                "SELECT 1 FROM notes WHERE project=? AND id=?", (self.project, identity)
            ).fetchone()
            if prior:
                return {"action": "duplicate"}
            body = candidate["text"] + "\nEvidence: " + candidate["evidence"]
            if candidate["source"]:
                body += "\nSource: " + candidate["source"]
            if current["old_id"]:
                body += "\nSupersedes: " + current["old_id"]
            self.engram(topic, body, "opencode-memory/" + identity, kind)
            self.db.execute(
                "INSERT INTO notes(project,id,topic,kind,category,session,text,evidence,source,fingerprint,replaced) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (self.project, identity, topic, kind, category, session, candidate["text"],
                 candidate["evidence"], candidate["source"], current["fingerprint"], current["old_id"]),
            )
            self.db.commit()
            return {"action": "saved", "id": identity}
        finally:
            if self.db.in_transaction:
                self.db.rollback()

    def recall(self, query):
        words = set(re.findall(r"[a-z0-9]{3,}", query.lower()))
        rows = self.db.execute(
            "SELECT * FROM notes WHERE project=? ORDER BY rowid DESC LIMIT 600", (self.project,)
        ).fetchall()
        results = []
        current = set()
        for row in rows:
            topic, kind = row["topic"], row["kind"]
            if kind != "checkpoint":
                if topic in current:
                    continue
                current.add(topic)
            index = set(re.findall(r"[a-z0-9]{3,}", (" ".join((topic, row["text"], row["evidence"]))).lower()))
            score = len(words & index)
            if words and not score and kind != "preference":
                continue
            result = {key: row[key] for key in ("topic", "kind", "text", "evidence", "source", "recorded")}
            if kind == "fact":
                result["status"] = ("source unchanged; confirm applicability" if row["fingerprint"]
                                    and source_hash(self.root, row["source"]) == row["fingerprint"]
                                    else "unverified; source changed or is missing")
            elif kind == "checkpoint":
                result["status"] = "historical observation"
            results.append((score, result))
        return [row for _, row in sorted(results, key=lambda item: item[0], reverse=True)[:10]]


def run(payload):
    candidate = payload.get("candidate")
    memory = Memory(payload["root"])
    operation = payload["operation"]
    if operation == "recall":
        return memory.recall(payload["query"])
    if operation == "prepare":
        memory.prepare(candidate, "unavailable")
        verdict = classify(candidate)
        return {"verdict": verdict, "plan": memory.prepare(candidate, verdict)}
    if operation == "commit":
        return memory.commit(candidate, payload["session"], payload["verdict"],
                             payload["plan"], payload["review"])
    raise ValueError("Unknown memory operation.")


def preference_feedback(storage):
    if not storage.is_file():
        return
    with closing(sqlite3.connect(storage.as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(
            "SELECT 'preference_review' AS decision_task, "
            "CASE review WHEN 'defer' THEN 2 ELSE 1 END AS schema_version, "
            "project,category,proposal,context,review,review_type,model_choice,recorded "
            "FROM preference_feedback ORDER BY id"
        )
        yield from map(dict, rows)


def export_feedback(destination):
    from itertools import chain
    from decision_feedback import iter_reviewed

    directory = HOME / ".engram" / "opencode-policy"
    rows = chain(preference_feedback(directory / "policy.sqlite3"), iter_reviewed(directory))
    with Path(destination).open("x", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) == 3 and sys.argv[1] == "export-feedback":
        export_feedback(sys.argv[2])
        sys.exit()
    try:
        print(json.dumps(run(json.load(sys.stdin))))
    except (KeyError, TypeError, ValueError, OSError, sqlite3.Error, subprocess.SubprocessError) as error:
        print(json.dumps({"error": str(error) if isinstance(error, ValueError) else "Local memory operation failed."}))
        sys.exit(1)
