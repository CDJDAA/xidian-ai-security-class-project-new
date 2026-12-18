"""Authentication fallback for GitHub's public repository search endpoint."""
import logging
import os
from urllib.parse import urlsplit

import requests


def usable_token(value):
    token = (value or "").strip()
    lower = token.lower()
    if (not token or lower in {"none", "null", "token", "placeholder", "github_ai_token"}
            or lower.startswith(("your_", "your ", "<"))):
        return None
    return token


def public_repository_search(url, token=None):
    parsed = urlsplit(url)
    if parsed.hostname != "api.github.com" or parsed.path != "/search/repositories":
        raise ValueError("This helper is only for GitHub public repository search")
    token = usable_token(os.getenv("GITHUB_AI_TOKEN") if token is None else token)
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "AI-Researcher"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    response = requests.get(url, headers=headers.copy(), timeout=(10, 45))
    if response.status_code == 401 and token:
        logging.warning("GitHub rejected the configured credential. Retrying public repository search anonymously.")
        headers.pop("Authorization")
        response = requests.get(url, headers=headers, timeout=(10, 45))
    return response
