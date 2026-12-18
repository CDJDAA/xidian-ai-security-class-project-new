"""Small local OpenAI-compatible embedding server for the cached MiniLM model."""

from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from typing import Any

from sentence_transformers import SentenceTransformer


MODEL_PATH = os.environ.get(
    "DEEPTUTOR_EMBEDDING_MODEL_PATH",
    "/home/dev/.cache/ai-researcher/models/minilm",
)
MODEL_NAME = "minilm-local"
MODEL = SentenceTransformer(MODEL_PATH, device="cpu", local_files_only=True)
MODEL_LOCK = Lock()


class Handler(BaseHTTPRequestHandler):
    def _send(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
        if self.path == "/health":
            self._send(200, {"status": "ok", "model": MODEL_NAME})
            return
        self._send(404, {"error": {"message": "Not found", "type": "not_found"}})

    def do_POST(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
        if self.path != "/v1/embeddings":
            self._send(404, {"error": {"message": "Not found", "type": "not_found"}})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length))
            inputs = payload.get("input", [])
            if isinstance(inputs, str):
                inputs = [inputs]
            if not isinstance(inputs, list) or not all(isinstance(item, str) for item in inputs):
                raise ValueError("input must be a string or a list of strings")
            if not inputs:
                raise ValueError("input must not be empty")
            with MODEL_LOCK:
                vectors = MODEL.encode(
                    inputs,
                    normalize_embeddings=True,
                    convert_to_numpy=True,
                    show_progress_bar=False,
                )
            data = [
                {"object": "embedding", "index": index, "embedding": vector.tolist()}
                for index, vector in enumerate(vectors)
            ]
            self._send(
                200,
                {
                    "object": "list",
                    "data": data,
                    "model": MODEL_NAME,
                    "usage": {"prompt_tokens": 0, "total_tokens": 0},
                },
            )
        except (ValueError, json.JSONDecodeError) as exc:
            self._send(400, {"error": {"message": str(exc), "type": "invalid_request_error"}})
        except Exception:
            self._send(500, {"error": {"message": "Embedding request failed", "type": "server_error"}})

    def log_message(self, _format: str, *_args: Any) -> None:
        return


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("DEEPTUTOR_EMBEDDING_PORT", "8765"))), Handler)
    print(f"Local embedding server ready at http://{server.server_address[0]}:{server.server_address[1]}/v1/embeddings", flush=True)
    server.serve_forever()
