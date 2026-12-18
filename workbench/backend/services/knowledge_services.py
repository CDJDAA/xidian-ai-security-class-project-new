"""Local readiness checks and explicit, fixed-command knowledge service startup."""
import os
import shutil
import socket
import subprocess
import threading
import time
from urllib.parse import urlsplit

import httpx

from workbench.adapters.deeptutor import PROJECT03, UpstreamError


class KnowledgeServices:
    def __init__(self, adapter):
        self.adapter = adapter
        self.lock = threading.Lock()
        self.launches = {}

    @staticmethod
    def probe(url, model=None, ollama=False):
        address = urlsplit(url)
        if address.scheme != "http" or address.hostname not in {"localhost", "127.0.0.1", "::1"}:
            raise ValueError("知识库服务仅支持本机 HTTP 地址")
        try:
            with socket.create_connection((address.hostname, address.port or 80), timeout=1):
                pass
        except ConnectionRefusedError:
            return "stopped"
        except OSError:
            return "unreachable"
        try:
            with httpx.Client(base_url=url, trust_env=False, timeout=2) as client:
                def read(path):
                    return client.get(path).raise_for_status().json()
                if not model:
                    if read("/health/ready").get("status") == "ready" and read("/api/knowledge-bases/health").get("status") == "ok":
                        return "ready"
                elif ollama:
                    names = [row["name"] for row in read("/api/tags")["models"]]
                    return "ready" if model in names or model + ":latest" in names else "missing_model"
                else:
                    response = client.get("/health")
                    health = response.json() if response.is_success and "json" in response.headers.get("content-type", "") else {}
                    if health.get("service") == "deeptutor-local-embeddings" and health.get("model") == model:
                        return "ready"
                    if model in [row["id"] for row in read("/v1/models")["data"]]:
                        return "ready"
        except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError):
            pass
        return "unavailable"

    def launch(self, name, address):
        env = os.environ.copy()
        if name == "Ollama":
            binary = shutil.which("ollama")
            if not binary:
                return "not_installed"
            env["OLLAMA_HOST"] = address.netloc
            args = [binary, "serve"]
        elif name == "DeepTutor":
            env["DEEPTUTOR_HOME"] = str(PROJECT03)
            args = [str(self.adapter.python), "-m", "deeptutor_cli.main", "serve",
                    "--host", address.hostname, "--port", str(address.port or 80)]
        else:
            return "manual"
        try:
            process = subprocess.Popen(args, cwd=PROJECT03, env=env, stdin=subprocess.DEVNULL,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), start_new_session=os.name != "nt")
        except OSError:
            return "launch_failed"
        self.launches[name] = (process, time.monotonic())
        return "starting"

    def check(self, *, start=False, contract=None):
        with self.lock:
            contract = contract or self.adapter.local_contract()
            endpoint = urlsplit(contract["endpoint"])
            ollama = endpoint.path.rstrip("/") in {"/api/embed", "/api/embeddings"} or endpoint.port == 11434
            embedding = "Ollama" if ollama else "本地嵌入"
            items = []
            for name, url, model in [(embedding, f"{endpoint.scheme}://{endpoint.netloc}", contract["model"]),
                                     ("DeepTutor", self.adapter.base_url, None)]:
                state = self.probe(url, model, ollama)
                previous = self.launches.get(name)
                if previous and previous[0].poll() is None:
                    if state in {"stopped", "unavailable"}:
                        state = "starting" if time.monotonic() - previous[1] < 45 else "unavailable"
                elif state == "stopped" and start:
                    state = self.launch(name, urlsplit(url))
                elif state == "stopped" and previous and previous[0].poll() is not None:
                    state = "launch_failed"
                items.append(dict(name=name, url=url, model=model, state=state))
            return dict(ready=all(item["state"] == "ready" for item in items), services=items)

    def require_ready(self, contract):
        result = self.check(contract=contract)
        if not result["ready"]:
            names = "、".join(item["name"] for item in result["services"] if item["state"] != "ready")
            raise UpstreamError(f"{names} 未就绪，请在「版本与检索」中检查并启动知识库服务")
