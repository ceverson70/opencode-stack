"""Exercise real OpenCode preference forms and Engram in an isolated home."""

import base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import socket
import sqlite3
import subprocess
import sys
import tempfile
from threading import Thread
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener


SOURCE = Path(__file__).resolve().parent
ENGRAM = Path.home() / ".local/bin/engram"
OPENCODE = Path.home() / ".local/bin/opencode"
CANDIDATE = {
    "kind": "preference",
    "category": "testing",
    "topic": "testing/synthetic-fixture",
    "text": "Always use the local testing fixture for repeatable checks.",
    "evidence": "The user explicitly stated this is their standing rule for all future engineering work.",
    "source": "",
}


class FixtureModel(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        tools = {tool.get("function", {}).get("name") for tool in request.get("tools", [])}
        saw_result = any(message.get("role") == "tool" for message in request.get("messages", []))
        delta = {"role": "assistant", "content": "Fixture completed."}
        finish = "stop"
        if "local_memory_consider" in tools and not saw_result:
            delta = {
                "role": "assistant",
                "tool_calls": [{"index": 0, "id": "call_memory", "type": "function", "function": {
                    "name": "local_memory_consider", "arguments": json.dumps(CANDIDATE),
                }}],
            }
            finish = "tool_calls"
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for fragment, reason in ((delta, None), ({}, finish)):
            chunk = {"id": "chatcmpl-engram-fixture", "object": "chat.completion.chunk",
                     "created": 1, "model": request["model"], "choices": [
                         {"index": 0, "delta": fragment, "finish_reason": reason}]}
            self.wfile.write(("data: " + json.dumps(chunk) + "\n\n").encode())
        self.wfile.write(b"data: [DONE]\n\n")


def poll(callback, seconds=20):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            result = callback()
            if result:
                return result
        except URLError:
            pass
        time.sleep(0.2)
    raise AssertionError("The isolated OpenCode form fixture did not reach its expected state.")


def object_with(value, predicate):
    if isinstance(value, dict):
        if predicate(value):
            return value
        for item in value.values():
            if result := object_with(item, predicate):
                return result
    if isinstance(value, list):
        for item in value:
            if result := object_with(item, predicate):
                return result
    if isinstance(value, str) and value.startswith("{"):
        try:
            return object_with(json.loads(value), predicate)
        except ValueError:
            return None
    return None


def integration():
    with tempfile.TemporaryDirectory(prefix="engram-form-fixture-") as tmp:
        root = Path(tmp)
        for name in ("home/.local/bin", "config/opencode", "project", "data", "cache", "state"):
            (root / name).mkdir(parents=True)
        (root / "home/.local/bin/engram").symlink_to(ENGRAM)
        plugin = SOURCE / "plugins/engram-memory"
        password = secrets.token_urlsafe(24)
        env = {"PATH": os.environ["PATH"], "HOME": str(root / "home"), "OPENCODE_PASSWORD": password}
        env.update({f"XDG_{name.upper()}_HOME": str(root / name) for name in ("config", "data", "cache", "state")})
        auth = "Basic " + base64.b64encode(("opencode:" + password).encode()).decode()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        opener = build_opener(ProxyHandler({}))

        def api(path, data=None, method=None):
            body = json.dumps(data).encode() if data is not None else None
            req = Request(f"http://127.0.0.1:{port}" + path, body, method=method,
                          headers={"Authorization": auth, "Content-Type": "application/json"})
            with opener.open(req, timeout=10) as response:
                raw = response.read()
                return json.loads(raw) if raw else None

        with ThreadingHTTPServer(("127.0.0.1", 0), FixtureModel) as provider, (root / "server.log").open("w+") as log:
            config = json.loads((SOURCE / "opencode.json").read_text())
            config["plugins"] = [{"package": str(plugin)}]
            config["instructions"] = []
            config["permissions"] = [{"action": "*", "resource": "*", "effect": "allow"}]
            config["providers"]["local-gateway"]["settings"] = {
                "baseURL": f"http://127.0.0.1:{provider.server_port}/v1", "apiKey": "fixture-only",
            }
            (root / "config/opencode/opencode.json").write_text(json.dumps(config))
            Thread(target=provider.serve_forever, daemon=True).start()
            process = subprocess.Popen(
                [str(OPENCODE), "serve", "--hostname", "127.0.0.1", "--port", str(port)],
                cwd=root / "project", env=env, stdout=log, stderr=subprocess.STDOUT,
            )
            try:
                for reply, expected in (("defer", "deferred"), (None, "cancelled"),
                                        ("reject", "declined"), ("approve", "saved")):
                    session = poll(lambda: api("/api/session", {"title": "Synthetic memory fixture"}))
                    session = object_with(session, lambda row: str(row.get("id", "")).startswith("ses_"))
                    assert session
                    ref = "/api/session/" + session["id"]
                    api(ref + "/prompt", {"text": "Always use the local testing fixture for repeatable checks."})
                    def pending():
                        return object_with(api(ref + "/form"),
                                           lambda row: row.get("title") == "Save this standing preference?")

                    form = poll(pending)
                    form_path = ref + "/form/" + form["id"]
                    if reply is None:
                        api(form_path, method="DELETE")
                    else:
                        api(form_path + "/reply", {"answer": {"decision": reply}})
                    poll(lambda: object_with(api(ref + "/message"), lambda row: row.get("action") == expected))
                    assert not pending()
                state = root / "home/.engram/opencode-policy/policy.sqlite3"
                with sqlite3.connect(state.as_uri() + "?mode=ro", uri=True) as db:
                    assert db.execute("SELECT count(*) FROM notes").fetchone()[0] == 1
                    assert db.execute("SELECT review FROM preference_feedback ORDER BY id").fetchall() == [
                        ("defer",), ("reject",), ("approve",)]
                destination = root / "feedback.jsonl"
                subprocess.run([sys.executable, "-B", str(plugin / "memory.py"), "export-feedback", str(destination)],
                               env=env, check=True, capture_output=True, timeout=15)
                rows = [json.loads(line) for line in destination.read_text().splitlines()]
                assert [(row["review"], row["schema_version"]) for row in rows] == [
                    ("defer", 2), ("reject", 1), ("approve", 1)]
                print("OpenCode generated, answered, and dismissed real review forms. Engram wrote one memory and three explicit labels.")
            finally:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
                provider.shutdown()


if __name__ == "__main__":
    integration()
