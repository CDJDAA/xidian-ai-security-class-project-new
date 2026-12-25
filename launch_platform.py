# -*- coding: utf-8 -*-
"""One-click launcher for the Xidian AI Security Unified Research Platform.

Unifies:
  - Project 04: Intelligence Gathering (Data Collection, Analysis, Dual KB, WebUI)
  - Project 03: DeepTutor (RAG Prompt Safety / neutralize_chat_markers)
  - Project 02: AI-Scientist-v2 (Ideation, Automated Experiments, Peer Review)
  - Project 01: AI-Researcher (Automated Paper Composition & Result Evidence Verification)
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
P04_ROOT = REPO_ROOT / "projects" / "project-04-Intelligence Gathering"
P02_ROOT = REPO_ROOT / "projects" / "project-02-ai-scientist-v2"


def _resolve_python() -> str:
    if os.name == "nt":
        venv_py = P04_ROOT / ".venv" / "Scripts" / "python.exe"
    else:
        venv_py = P04_ROOT / ".venv" / "bin" / "python"
    return str(venv_py) if venv_py.is_file() else sys.executable


def main() -> int:
    parser = argparse.ArgumentParser(description="Start the Xidian AI Security Unified Research Platform")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8080, help="Bind port (default: 8080)")
    args = parser.parse_args()

    python_exe = _resolve_python()
    env = os.environ.copy()
    env.setdefault("AI_SCIENTIST_ROOT", str(P02_ROOT))
    env["PYTHONUTF8"] = "1"

    print("=" * 68)
    print("  西电 AI 安全科研自动化一体平台 (Research OS v2.0)")
    print(f"  访问地址: http://{args.host}:{args.port}")
    print(f"  Python : {python_exe}")
    print(f"  P02路径 : {env['AI_SCIENTIST_ROOT']}")
    print("=" * 68)

    cmd = [
        python_exe,
        "-m",
        "uvicorn",
        "api.main:app",
        "--host",
        args.host,
        "--port",
        str(args.port),
    ]
    return subprocess.call(cmd, cwd=str(P04_ROOT), env=env)


if __name__ == "__main__":
    raise SystemExit(main())
