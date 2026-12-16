"""Run the pinned SkillRouter checkpoints against the local OpenCode pilot catalog."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import sys
from threading import Lock
import time

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"

import torch
import yaml
from transformers import AutoModel, AutoModelForCausalLM, AutoTokenizer

GATEWAY = Path(__file__).resolve().parent
sys.path.insert(0, str(GATEWAY / "SkillRouter"))
from src.common import encode_texts, format_query, format_skill
from src.run_open_model_eval import score_candidates_with_reranker

CATALOG = GATEWAY / "opencode/upstream-skills"
MODELS = GATEWAY / "runtime/skill-router/models"
PORT = 4417


class SkillRouter:
    def __init__(self, device_name):
        self.device = torch.device(device_name)
        dtype = torch.float16 if device_name == "mps" else torch.float32
        torch.set_num_threads(4)
        self.skills = []
        for entry in json.loads((CATALOG / "catalog.json").read_text()):
            skill_id = entry["id"]
            if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", skill_id):
                raise ValueError("Invalid local catalog entry")
            path = (CATALOG / skill_id / "SKILL.md").resolve(strict=True)
            if not path.is_relative_to(CATALOG):
                raise ValueError("Skill path left the catalog")
            document = path.read_text()
            marker, frontmatter, body = document.split("---", 2)
            if marker.strip():
                raise ValueError("Skill has invalid frontmatter")
            description = yaml.safe_load(frontmatter)["description"]
            self.skills.append({"id": skill_id, "name": skill_id, "description": description, "body": body.strip()})
        if not self.skills:
            raise ValueError("The local catalog is empty")

        self.embedding_tokenizer = AutoTokenizer.from_pretrained(MODELS / "embedding", local_files_only=True,
                                                                 padding_side="left")
        self.embedding = AutoModel.from_pretrained(MODELS / "embedding", local_files_only=True,
                                                   dtype=dtype).to(self.device).eval()
        self.rerank_tokenizer = AutoTokenizer.from_pretrained(MODELS / "reranker", local_files_only=True,
                                                              padding_side="left")
        self.reranker = AutoModelForCausalLM.from_pretrained(MODELS / "reranker", local_files_only=True,
                                                              dtype=dtype).to(self.device).eval()
        self.index = encode_texts(self.embedding, self.embedding_tokenizer,
                                 [format_skill(skill) for skill in self.skills], 4096, 4, self.device).float()
        self.lock = Lock()

    def rank(self, query, retrieve_only=False):
        began = time.monotonic()
        with self.lock, torch.inference_mode():
            encoded = encode_texts(self.embedding, self.embedding_tokenizer,
                                   [format_query(query)], 2048, 1, self.device).float()[0]
            similarities = self.index @ encoded
            indices = similarities.topk(min(5, len(self.skills))).indices.tolist()
            candidates = [self.skills[i] for i in indices]
            if retrieve_only:
                retrieved = [{"id": self.skills[i]["id"], "score": float(similarities[i])} for i in indices]
                return {"ranked": retrieved, "elapsed_ms": round((time.monotonic() - began) * 1000)}
            scores = score_candidates_with_reranker(
                self.reranker, self.rerank_tokenizer, query, candidates, "flat-full", 4096, 4, self.device
            )
        ranked = sorted(
            ({"id": skill["id"], "score": score} for skill, score in zip(candidates, scores)),
            key=lambda candidate: candidate["score"], reverse=True,
        )
        return {"ranked": ranked, "elapsed_ms": round((time.monotonic() - began) * 1000)}


def serve(router, port):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def reply(self, status, body):
            response = json.dumps(body, allow_nan=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response)))
            self.end_headers()
            self.wfile.write(response)

        def do_GET(self):
            if self.path != "/health":
                return self.reply(404, {"error": "not found"})
            self.reply(200, {"ready": True, "device": str(router.device), "skills": len(router.skills)})

        def do_POST(self):
            if self.path != "/rank":
                return self.reply(404, {"error": "not found"})
            if self.headers.get("Origin") or self.headers.get("Host") != f"127.0.0.1:{port}":
                return self.reply(403, {"error": "local client required"})
            if self.headers.get_content_type() != "application/json":
                return self.reply(415, {"error": "JSON required"})
            self.connection.settimeout(8)
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 8192:
                    raise ValueError
                payload = json.loads(self.rfile.read(size))
                query = payload["query"]
                mode = payload.get("mode", "rerank")
                if mode not in ("rerank", "retrieve"):
                    raise ValueError
                if not isinstance(query, str) or not query.strip() or len(query) > 1500:
                    raise ValueError
            except (OSError, ValueError, TypeError, KeyError):
                return self.reply(400, {"error": "invalid query"})
            try:
                result = router.rank(query, retrieve_only=mode == "retrieve")
            except (RuntimeError, ValueError):
                return self.reply(503, {"error": "local ranking unavailable"})
            try:
                self.reply(200, result)
            except OSError:
                pass

    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        server.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--device", choices=["cpu", "mps"], default="cpu")
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--query")
    args = parser.parse_args()
    router = SkillRouter(args.device)
    if args.query is not None:
        print(json.dumps(router.rank(args.query), allow_nan=False))
    else:
        serve(router, args.port)
