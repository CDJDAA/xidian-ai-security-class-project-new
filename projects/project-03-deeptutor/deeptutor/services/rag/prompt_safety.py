"""Keep retrieved text from impersonating a model chat protocol."""

import re


_ROLE = r"(?:system|developer|assistant|tool)"
_CHAT_FRAME = re.compile(
    rf"<\|im_start\|>[ \t]*{_ROLE}[ \t]*\r?\n.*?<\|im_end\|>"
    rf"|<\|start_header_id\|>[ \t]*{_ROLE}[ \t]*<\|end_header_id\|>.*?<\|eot_id\|>"
    r"|<<sys>>.*?<</sys>>"
    r"|<tool_(call|response)>.*?</tool_\1>",
    re.IGNORECASE | re.DOTALL,
)
_CHAT_MARKER = re.compile(
    r"<\|[a-z0-9_:-]+\|>|</?(?:tool_call|tool_response)>|<</?sys>>|\[/?inst\]",
    re.IGNORECASE,
)
_DELIMITERS = str.maketrans({"<": "&lt;", ">": "&gt;", "[": "&#91;", "]": "&#93;"})


def neutralize_chat_markers(text: str) -> str:
    """Omit complete chat frames and escape remaining delimiters in model-bound text."""
    text = _CHAT_FRAME.sub("[Quoted chat frame omitted]", text)
    return _CHAT_MARKER.sub(lambda match: match[0].translate(_DELIMITERS), text)
