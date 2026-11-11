"""Preserve retrieved text without passing literal chat protocol markers."""

import re


_CHAT_MARKER = re.compile(
    r"<\|[a-z0-9_:-]+\|>|</?(?:tool_call|tool_response)>|<</?sys>>|\[/?inst\]",
    re.IGNORECASE,
)
_DELIMITERS = str.maketrans({"<": "&lt;", ">": "&gt;", "[": "&#91;", "]": "&#93;"})


def neutralize_chat_markers(text: str) -> str:
    """Escape recognised delimiters in model-bound passages, leaving source data intact."""
    return _CHAT_MARKER.sub(lambda match: match[0].translate(_DELIMITERS), text)
