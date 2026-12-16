"""Exercise durable review labels using a temporary Engram policy database."""

import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parent / "plugins" / "engram-memory" / "memory.py"
spec = importlib.util.spec_from_file_location("engram_policy", SCRIPT)
policy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(policy)


class PreferenceFeedbackTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="engram-feedback-test-")
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.root = self.home / "project"
        self.root.mkdir()
        self.directory = self.home / ".engram" / "opencode-policy"
        self.candidate = {
            "kind": "preference",
            "category": "testing",
            "topic": "testing/unit-command",
            "text": "Use a local fixture for repeatable tests.",
            "evidence": "The user chose this as a standing testing rule.",
            "source": "",
        }

    def open_memory(self):
        memory = policy.Memory(self.root, self.directory)
        self.addCleanup(memory.db.close)
        return memory

    def submit(self, memory, review, candidate=None):
        candidate = candidate or self.candidate
        plan = memory.prepare(candidate, "preference")
        return memory.commit(candidate, "ses_fixture", "preference", plan, review)

    def test_explicit_deferral_records_label_without_saving(self):
        memory = self.open_memory()
        with patch.object(memory, "engram") as save:
            self.assertEqual(self.submit(memory, "defer"), {"action": "deferred"})
        save.assert_not_called()
        self.assertEqual(memory.recall("local fixture"), [])
        row = memory.db.execute("SELECT review, review_type, model_choice FROM preference_feedback").fetchone()
        self.assertEqual(tuple(row), ("defer", "review", "preference"))

    def test_dismissal_timeout_or_missing_selection_never_records_label(self):
        memory = self.open_memory()
        with patch.object(memory, "engram") as save:
            for review in ("cancelled", "timed_out", None):
                self.assertEqual(self.submit(memory, review), {"action": "cancelled"})
        save.assert_not_called()
        self.assertEqual(memory.db.execute("SELECT count(*) FROM preference_feedback").fetchone()[0], 0)

    def test_deferring_replacement_preserves_current_preference_and_records_intent(self):
        memory = self.open_memory()
        with patch.object(memory, "engram") as save:
            self.assertEqual(self.submit(memory, "approve")["action"], "saved")
            replacement = {**self.candidate, "text": "Use a shared fixture for repeatable tests."}
            self.assertEqual(self.submit(memory, "defer", replacement)["action"], "deferred")
        save.assert_called_once()
        self.assertEqual(memory.recall("fixture")[0]["text"], self.candidate["text"])
        labels = memory.db.execute("SELECT review, review_type FROM preference_feedback ORDER BY id")
        self.assertEqual([tuple(row) for row in labels], [("approve", "review"), ("defer", "replace")])

    def test_combined_export_works_before_any_preferences_are_saved(self):
        decision_path = SCRIPT.with_name("decision_feedback.py")
        decision_spec = importlib.util.spec_from_file_location("engram_decision_feedback", decision_path)
        decisions = importlib.util.module_from_spec(decision_spec)
        decision_spec.loader.exec_module(decisions)
        payload = {
            "root": str(self.root), "kind": "tool", "task": "d679d09b-9b32-4a31-8309-6cfe8fd2abf6",
            "task_class": "testing", "choice": "read", "outcome": "succeeded", "operation": "prepare",
        }
        prepared = decisions.run(payload, self.directory)
        result = decisions.run({**payload, "operation": "commit", "receipt": prepared["receipt"],
                                "review": "approve"}, self.directory)
        self.assertEqual(result["status"], "recorded")
        destination = self.home / "combined.jsonl"
        subprocess.run([sys.executable, "-B", str(SCRIPT), "export-feedback", str(destination)],
                       env={**os.environ, "HOME": str(self.home)}, check=True, capture_output=True)
        rows = [json.loads(line) for line in destination.read_text().splitlines()]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["decision_task"], "tool_review")
        self.assertEqual(rows[0]["review"], "approve")
        self.assertNotIn("task", rows[0])
        self.assertFalse((self.directory / "policy.sqlite3").exists())

    def test_legacy_db_is_migrated_without_rewriting_ids_or_timestamps(self):
        self.directory.mkdir(parents=True)
        legacy = sqlite3.connect(self.directory / "policy.sqlite3")
        legacy.execute(policy.FEEDBACK_SCHEMA.replace(", 'defer'", ""))
        legacy.execute(
            "INSERT INTO preference_feedback(id, project, category, proposal, context, review, "
            "review_type, model_choice, recorded) VALUES(?,?,?,?,?,?,?,?,?)",
            (42, "project-hash", "testing", "old proposal", "old context", "reject",
             "review", "preference", "2025-01-02 03:04:05"),
        )
        legacy.commit()
        legacy.close()

        memory = self.open_memory()
        self.submit(memory, "defer")
        self.assertEqual(
            tuple(memory.db.execute("SELECT id, review, recorded FROM preference_feedback ORDER BY id").fetchone()),
            (42, "reject", "2025-01-02 03:04:05"),
        )
        self.open_memory()

        destination = self.home / "preferences.jsonl"
        env = {**os.environ, "HOME": str(self.home)}
        command = [sys.executable, "-B", str(SCRIPT), "export-feedback", str(destination)]
        subprocess.run(command, env=env, check=True, capture_output=True, text=True)
        self.assertEqual(stat.S_IMODE(destination.stat().st_mode), 0o600)
        rows = [json.loads(line) for line in destination.read_text().splitlines()]
        self.assertEqual([(row["review"], row["schema_version"]) for row in rows], [("reject", 1), ("defer", 2)])
        before = destination.read_bytes()
        self.assertNotEqual(subprocess.run(command, env=env, capture_output=True).returncode, 0)
        self.assertEqual(destination.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
