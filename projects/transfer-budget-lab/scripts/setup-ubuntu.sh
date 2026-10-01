#!/usr/bin/env bash
# Run from the standalone project; installs dependencies only, never attacks.
set -euo pipefail
lab_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd "$lab_root"
if command -v uv >/dev/null 2>&1; then
  if ! test -f .venv/pyvenv.cfg; then uv venv --python 3.11 .venv; fi
  uv pip install --python .venv/bin/python -r requirements-torch-cu126.txt
  uv pip install --python .venv/bin/python -r requirements.txt -r requirements-dev.txt
  uv pip check --python .venv/bin/python
elif command -v python3.11 >/dev/null 2>&1; then
  if ! test -f .venv/pyvenv.cfg; then python3.11 -m venv .venv; fi
  .venv/bin/python -m pip install -r requirements-torch-cu126.txt
  .venv/bin/python -m pip install -r requirements.txt -r requirements-dev.txt
  .venv/bin/python -m pip check
else
  printf 'Install Python 3.11 with venv support, or install uv, then run this script again.\n' >&2
  exit 2
fi
printf 'Environment ready. Activate with: source .venv/bin/activate\n'
printf 'No dataset download or experiment has been started.\n'
