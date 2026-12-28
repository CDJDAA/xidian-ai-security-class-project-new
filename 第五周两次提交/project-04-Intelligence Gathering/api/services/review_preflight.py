"""Local diagnostics only. No semantic approval and no model calls."""
import difflib
import hashlib
import json
import re
from pathlib import Path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect_report(directory):
    directory = Path(directory)
    meta = json.loads((directory/'manifest.json').read_text(encoding='utf-8-sig'))
    draft = (directory/'report.md').read_text(encoding='utf-8-sig')
    evidence = (directory/'selected_evidence.md').read_text(encoding='utf-8-sig')
    errors = []
    for name, expected in meta.get('output_sha256', {}).items():
        path = (directory/name).resolve()
        if not path.is_relative_to(directory.resolve()) or not path.is_file() or sha(path) != expected:
            errors.append(f'交付文件缺失或哈希不匹配：{name}')
    units = []
    # End an evidence unit before the next source header, preserving offsets.
    pattern = r'^\[Evidence (E\d+) \| source (S\d+) \| kind (\w+)\]\n'
    markers = list(re.finditer(pattern, evidence, re.M))
    for i, marker in enumerate(markers):
        end = markers[i+1].start() if i+1 < len(markers) else len(evidence)
        body = evidence[marker.end():end]
        header = re.search(r'^Source note:', body, re.M)
        if header:
            body = body[:header.start()]
        parts = []
        for part in re.finditer(r'[^\n]+', body):
            if part[0].strip() and not re.match(r'^[-#|\s]+$', part[0]):
                parts.append({'id':f'{marker[1]}:L{len(parts)+1}', 'start':marker.end()+part.start(),
                              'end':marker.end()+part.end(), 'text':part[0]})
        units.append({'id':marker[1], 'source_id':marker[2], 'kind':marker[3],
                      'verification':'excerpt_only', 'segments':parts})
    verification = None
    if (directory/'pdf_verification.json').exists():
        verification = json.loads((directory/'pdf_verification.json').read_text(encoding='utf-8-sig'))
    numeric = []
    for n, line in enumerate(draft.splitlines(),1):
        values = re.findall(r'\d+(?:\.\d+)?\s*%|\bn\s*=\s*\d+|\d+(?:\.\d+)?\s*ms\b',line)
        if values:
            numeric.append({'line':n,'values':values,'text':line,
                            'status':'requires_source_check',
                            'checklist':['指标定义','任务与模型','分母/样本量','基线','适用条件','原文定位']})
    plan = {'mode':'full_review','changed_claim_ids':[], 'changed_passages':[], 'reason':'无可用父版本'}
    parent_id = meta.get('revision_of')
    if parent_id and re.fullmatch(r'[\w-]+',parent_id):
        parent = directory.parent/parent_id
        if (parent/'report.md').is_file() and (parent/'selected_evidence.md').is_file():
            old = (parent/'report.md').read_text(encoding='utf-8-sig')
            old_rows = {m[1]:m[0] for m in re.finditer(r'^\s*\|\s*(C\d+)\s*\|.*$',old,re.M)}
            new_rows = {m[1]:m[0] for m in re.finditer(r'^\s*\|\s*(C\d+)\s*\|.*$',draft,re.M)}
            changed = sorted(k for k in old_rows.keys()|new_rows.keys() if old_rows.get(k)!=new_rows.get(k))
            passages = [x for x in difflib.unified_diff(old.splitlines(),draft.splitlines(),n=2) if not x.startswith(('---','+++'))]
            evidence_changed = sha(parent/'selected_evidence.md') != sha(directory/'selected_evidence.md')
            parent_valid = sha(parent/'report.md') == meta.get('parent_report_sha256')
            plan = {'mode':'full_review' if evidence_changed or changed or not parent_valid else 'local_preflight',
                    'changed_claim_ids':changed,'changed_passages':passages,'evidence_changed':evidence_changed,
                    'reason':'主张或证据变化/父版本不匹配' if evidence_changed or changed or not parent_valid else '主张表与证据不变；仅进行差异预检，仍需审核正文语义'}
    return {'model_calls':0,'semantic_verified':False,'integrity_errors':errors,
            'evidence_units':units,'pdf_verification':verification,
            'numeric_checks':numeric,'revision_plan':plan,
            'packet_chars':len(draft)+len(evidence), 'packet_limit':45000}


def issue_groups(review):
    groups = {}
    for group in ('major_concerns','minor_comments'):
        for issue in review.get(group,[]):
            key = re.sub(r'\s+','',issue.get('claim_quote','')+'|'+issue.get('concern',''))
            groups.setdefault(key,[]).append(issue['id'])
    return [ids for ids in groups.values() if len(ids)>1]
