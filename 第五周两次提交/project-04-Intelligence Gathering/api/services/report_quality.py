"""Quality state is separate from execution and cache integrity."""
import hashlib
import json
import re
from pathlib import Path

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def quality(meta, review=None, acceptance=None, hashes=None):
    warnings = meta.get('audit_warnings') or []
    checks = (review or {}).get('claim_checks')
    major = (review or {}).get('major_concerns') or []
    minor = (review or {}).get('minor_comments') or []
    claim_ids = meta.get('claim_ids') or []
    complete = bool(claim_ids and isinstance(checks, list)
                    and {x.get('claim_id') for x in checks} == set(claim_ids)
                    and len(checks) == len(claim_ids))
    supported = complete and all(x.get('verdict') == 'supported' for x in checks)
    clean = not warnings and meta.get('status') != 'needs_attention'
    disposition = meta.get('_disposition') or {}
    disposition_valid = bool(review and disposition.get('review_id') == (meta.get('_review_id'))
                             and disposition.get('all_issues_recorded') is True
                             and set(disposition.get('issue_ids', [])) == {x.get('id') for x in major + minor})
    eligible = bool(clean and review is not None and supported
                    and not meta.get('_open_research_issues')
                    and not any(x.get('blocking') for x in major)
                    and (not major and not minor or disposition_valid))
    accepted = bool(eligible and acceptance and hashes and acceptance.get('hashes') == hashes
                    and acceptance.get('confirmed') is True)
    if not clean: state = 'source_attention'
    elif review is None: state = 'pending_review'
    elif not complete: state = 'incomplete_review'
    elif not eligible: state = 'revision_required'
    elif accepted: state = 'author_confirmed'
    else: state = 'pending_author_confirmation'
    return {'state': state, 'source_warnings': warnings, 'major_count': len(major),
            'minor_count': len(minor), 'claim_review_complete': complete,
            'confirmation_allowed': eligible, 'author_confirmed': accepted,
            'claim_count': len(claim_ids), 'checked_claim_count': len(checks or [])}

def load_quality(directory, meta, cached=None):
    directory = Path(directory)
    meta = dict(meta)
    meta['audit_warnings'] = list(meta.get('audit_warnings') or [])
    if (directory/'issue_history.json').exists() or meta.get('revision_of'):
        from api.services.research_quality import history
        try:
            latest = {}
            for event in history(directory):latest.setdefault(event['problem_key'],event)
            meta['_open_research_issues'] = [key for key,event in latest.items()
                if event['state'] in ('open','reopened') and event['category'] in ('fact','argument')]
        except (OSError, ValueError, KeyError):
            meta['audit_warnings'].append('跨轮问题历史无法验证，请检查版本链和记录')
    for name, expected in meta.get('output_sha256',{}).items():
        path = (directory/name).resolve()
        if not path.is_relative_to(directory.resolve()) or not path.is_file() or digest(path) != expected:
            meta['audit_warnings'].append('交付文件缺失或哈希不匹配：'+name)
    meta['claim_ids'] = list(dict.fromkeys(re.findall(r'^\s*\|\s*(?:\*\*)?(C\d+)(?:\*\*)?\s*\|', (directory/'report.md').read_text(encoding='utf-8-sig'), re.M)))
    acceptance = None
    disposition = None
    try:
        acceptance = json.loads((directory/'author_confirmation.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        pass
    try:
        disposition = json.loads((directory/'review_disposition.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        pass
    if disposition:
        review = (cached or {}).get('review')
        review_sha = hashlib.sha256(json.dumps(review, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        if (not cached or disposition.get('report_id') != directory.name
                or disposition.get('report_sha256') != digest(directory/'report.md')
                or disposition.get('evidence_sha256') != digest(directory/'selected_evidence.md')
                or disposition.get('review_id') != cached.get('id')
                or disposition.get('review_sha256') != review_sha):
            disposition = None
    if cached:
        meta['_review_id'] = cached.get('id')
        meta['_disposition'] = disposition
    hashes = {'report':digest(directory/'report.md'), 'evidence':digest(directory/'selected_evidence.md'),
              'review': hashlib.sha256(json.dumps((cached or {}).get('review'), ensure_ascii=False, sort_keys=True).encode()).hexdigest(),
              'disposition': hashlib.sha256(json.dumps(disposition,ensure_ascii=False,sort_keys=True).encode()).hexdigest() if disposition else ''}
    hashes['artifacts'] = hashlib.sha256(json.dumps({name: digest(directory/name)
        if (directory/name).resolve().is_relative_to(directory.resolve()) and (directory/name).is_file() else None
        for name in meta.get('output_sha256',{})},sort_keys=True).encode()).hexdigest()
    for name in ('primary_source_bindings.json','issue_history.json'):
        hashes[name] = digest(directory/name) if (directory/name).is_file() else ''
    result = quality(meta, (cached or {}).get('review'), acceptance, hashes)
    result['hashes'] = hashes
    result['disposition'] = disposition
    result['open_research_issues'] = meta.get('_open_research_issues',[])
    return result
