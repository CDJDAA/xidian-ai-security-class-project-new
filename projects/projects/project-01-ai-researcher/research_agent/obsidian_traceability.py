"""Mapping paths and source-scoped locator checks, not fact checks."""
import re

LOCATOR = r"\[Paper:[^\]\r\n]+\]"
ROW = r"^\s*\|\s*(?:\*\*)?C\d+(?:\*\*)?\s*\|"
VERSION = "source-mapping-v3-claim-ledger"


def split_mapping_row(line):
    """Split GFM cells while preserving pipes escaped by an odd backslash count."""
    cells, start, backslashes = [], 0, 0
    # Evidence annotations contain metadata separators, not table cell boundaries.
    # Escape only this exact known syntax; arbitrary malformed rows remain errors.
    text = re.sub(r'\[Evidence E\d+ \| source S\d+ \| kind \w+\]',
                  lambda m: m[0].replace('|', r'\|'), line.strip())
    for index, char in enumerate(text):
        if char == '|' and backslashes % 2 == 0:
            cells.append(text[start:index])
            start = index + 1
        backslashes = backslashes + 1 if char == chr(92) else 0
    cells.append(text[start:])
    return cells


def is_suggestion_row(cells):
    """Exempt only explicitly labelled suggestions, never sourced paper claims."""
    if len(cells) != 10:
        return False
    marker = '不适用（本次建议）'
    return (cells[3].strip() == marker and cells[4].strip() == marker
            and cells[5].strip() == '本次建议')


def locator_registry(evidence, sources):
    registry = {}
    headers = list(re.finditer(r"(?m)^Source note: (.+)\nSource note SHA-256: [^\n]+\n", evidence))
    for index, source in enumerate(sources, 1):
        blocks = []
        for n, header in enumerate(headers):
            if header[1].strip() == source['path']:
                end = headers[n + 1].start() if n + 1 < len(headers) else len(evidence)
                blocks.append(evidence[header.end():end])
        registry[f'S{index}'] = set(re.findall(LOCATOR, '\n'.join(blocks)))
    return registry


def process_mapping(answer, evidence, sources):
    """Fill paths by declared IDs; never infer or rewrite claims/locators."""
    registry = locator_registry(evidence, sources)
    paths = {f'S{i}': s['path'] for i, s in enumerate(sources, 1)}
    changes, issues, lines = [], [], []
    for line in answer.splitlines(keepends=True):
        if not re.match(ROW, line):
            lines.append(line)
            continue
        cells = split_mapping_row(line)
        if re.search(r'\[Evidence E\d+ \| source S\d+ \| kind \w+\]', line):
            changes.append({'scope': 'escape_evidence_annotation_pipes', 'old': line.strip(),
                            'new': '|'.join(cells), 'claim_id': cells[1].strip()})
        if len(cells) != 10:
            issues.append('主张映射行不是八列，未自动修改：' + line.strip()[:80])
            lines.append(line)
            continue
        if is_suggestion_row(cells):
            lines.append(line)
            continue
        claim, source_cell, locator_cell = cells[1].strip(), cells[3], cells[4]
        ids = list(dict.fromkeys(re.findall(r'\bS\d+\b', source_cell)))
        if not ids or any(s not in paths for s in ids):
            issues.append(f'{claim}：来源编号缺失或未知，未填充路径。')
            lines.append(line)
            continue
        canonical = ' ' + '<br>'.join(f'{s} `{paths[s]}`' for s in ids) + ' '
        if canonical != source_cell:
            changes.append({'claim_id': claim, 'old': source_cell.strip(), 'new': canonical.strip(),
                            'scope': 'source_cell_only; declared source IDs preserved'})
            cells[3] = canonical
        for locator in re.findall(LOCATOR, locator_cell):
            if not any(locator in registry[s] for s in ids):
                issues.append(f'{claim}：定位未在所声明来源的摘录中原样出现：{locator}')
        if len(ids) > 1:
            issues.append(f'{claim}：多来源行需人工确认每条定位与各来源及主张的对应关系。')
        lines.append('|'.join(cells) + ('\n' if line.endswith('\n') else ''))
    return ''.join(lines), changes, list(dict.fromkeys(issues))
