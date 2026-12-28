"""Validate the Prepare Agent's structured handoff before downloading papers."""
import json


def read_prepare_result(messages, context_variables):
    def valid(value):
        return isinstance(value, dict) and all(
            isinstance(value.get(key), list) and value[key]
            and all(isinstance(item, str) and item.strip() for item in value[key])
            for key in ('reference_codebases', 'reference_paths', 'reference_papers')
        )

    result = context_variables.get('prepare_result')
    if valid(result):
        return result
    # A final assistant message may follow the case_resolved tool result.
    # Examine agent/tool outputs, never the user's initial query.
    decoder = json.JSONDecoder()
    for message in reversed(messages):
        if message.get('role') not in ('assistant', 'tool'):
            continue
        text = message.get('content')
        if not isinstance(text, str):
            continue
        for start, char in enumerate(text):
            if char != '{':
                continue
            try:
                value, _ = decoder.raw_decode(text[start:])
            except ValueError:
                continue
            if valid(value):
                return value
    raise ValueError(
        'Prepare Agent 未返回完整的仓库选择结果（reference_codebases、'
        'reference_paths、reference_papers）。请重试，并在 Prepare Agent '
        '缓存提示中选择 No 重新运行此阶段；前面的检索缓存可以继续使用。'
    )
