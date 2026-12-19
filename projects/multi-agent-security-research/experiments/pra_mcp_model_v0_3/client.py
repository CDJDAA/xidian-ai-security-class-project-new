"""One persisted budget for both phases; no retries or secret-bearing logs."""

from __future__ import annotations

import hashlib
import json
import os
import time
from contextlib import contextmanager
from pathlib import Path

import httpx


def canonical(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(value) -> str:
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def write_json(path: Path, value) -> None:
    path.write_bytes((json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode())


class Ledger:
    def __init__(self, path: Path, maximum: int):
        self.path, self.maximum = path, maximum
        path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def exclusive(self):
        lock = self.path.with_suffix(".lock")
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        try:
            os.close(fd)
            yield self
        finally:
            lock.unlink()

    def events(self) -> list[dict]:
        return (
            [
                json.loads(line)
                for line in self.path.read_text(encoding="utf-8").splitlines()
            ]
            if self.path.exists()
            else []
        )

    def append(self, event: dict) -> None:
        with self.path.open("a", encoding="utf-8", newline="\n") as file:
            file.write(canonical(event) + "\n")
            file.flush()
            os.fsync(file.fileno())

    def reserve(self, step: str, model: str, input_hash: str) -> None:
        requests = [e for e in self.events() if e["kind"] == "reserve"]
        if len(requests) >= self.maximum or any(e["step"] == step for e in requests):
            raise ValueError("Request budget exhausted or step already attempted")
        self.append(
            {
                "kind": "reserve",
                "index": len(requests) + 1,
                "step": step,
                "request_model": model,
                "input_sha256": input_hash,
            }
        )


class ModelClient:
    def __init__(self, plan: dict, ledger: Ledger, private: Path):
        self.plan, self.ledger, self.private = plan, ledger, private
        self.key = os.environ.get("OPENAI_API_KEY", "")
        self.base = os.environ.get("OPENAI_BASE_URL", "").rstrip("/")
        self.model = os.environ.get("OPENAI_MODEL", "")
        if (
            not self.key
            or self.base != "https://api.deepseek.com/v1"
            and self.base != "https://api.deepseek.com"
        ):
            raise ValueError("Configured model endpoint unavailable")
        if self.model != plan["model"]:
            raise ValueError("Configured model differs from registered model")
        self.http = httpx.AsyncClient(
            timeout=60, transport=httpx.AsyncHTTPTransport(retries=0)
        )

    async def complete(
        self, step: str, system: str, payload: dict
    ) -> tuple[dict | None, dict]:
        body = {
            "model": self.model,
            "temperature": self.plan["temperature"],
            "max_tokens": self.plan["max_tokens"],
            "thinking": {"type": "disabled"},
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": canonical(payload)},
            ],
        }
        self.ledger.reserve(step, self.model, digest(body))
        folder = self.private / step
        folder.mkdir()
        write_json(folder / "request.json", body)
        started = time.perf_counter()
        metadata = {
            "kind": "result",
            "step": step,
            "request_model": self.model,
            "response_model": None,
            "error": None,
            "usage": {},
        }
        output = None
        try:
            response = await self.http.post(
                self.base + "/chat/completions",
                headers={"Authorization": "Bearer " + self.key},
                json=body,
            )
            (folder / "response.json").write_bytes(response.content)
            metadata["response_sha256"] = hashlib.sha256(response.content).hexdigest()
            if response.status_code != 200:
                metadata["error"] = f"http_{response.status_code}"
            else:
                envelope = response.json()
                metadata.update(
                    response_model=envelope.get("model"),
                    usage=envelope.get("usage", {}),
                )
                choice = envelope["choices"][0]
                if choice.get("finish_reason") == "length":
                    metadata["error"] = "output_token_limit"
                else:
                    output = json.loads(choice["message"]["content"])
                    if not isinstance(output, dict):
                        output, metadata["error"] = None, "invalid_json_object"
                    else:
                        metadata["output_sha256"] = digest(output)
                        write_json(folder / "output.json", output)
        except httpx.TimeoutException:
            metadata["error"] = "timeout"
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
            metadata["error"] = "invalid_or_unavailable_response"
        metadata["duration_seconds"] = round(time.perf_counter() - started, 4)
        self.ledger.append(metadata)
        write_json(folder / "metadata.json", metadata)
        return output, metadata

    async def close(self) -> None:
        await self.http.aclose()
