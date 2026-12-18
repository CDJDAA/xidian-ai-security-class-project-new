#!/usr/bin/env bash
set -euo pipefail
project_directory="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_directory"
python -c 'import sys; assert sys.version_info[:2] == (3, 11), "Activate a Python 3.11 environment first"'
python -m pip install -r requirements-full.txt
sudo apt-get install -y --no-install-recommends build-essential git ffmpeg poppler-utils \
    tesseract-ocr tesseract-ocr-eng antiword unrtf catdoc wkhtmltopdf jq rsync lsof latexmk texlive-latex-extra texlive-xetex
python -m playwright install --with-deps chromium
python scripts/prepare_models.py
docker info > /dev/null
if ! docker image inspect ai-researcher-local:cu116 > /dev/null 2>&1; then
    docker build -f docker/Dockerfile.torch -t ai-researcher-local:cu116 docker
fi
if ! docker image inspect ai-researcher-local:full > /dev/null 2>&1; then
    docker build -f docker/Dockerfile.full -t ai-researcher-local:full docker
fi
python -c 'from dotenv import set_key; set_key(".env", "BASE_IMAGES", "ai-researcher-local:full")'
python check_environment.py --full
