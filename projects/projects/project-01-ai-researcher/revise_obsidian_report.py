"""Save an explicit author revision as a new version. Never calls a model."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path
from dotenv import load_dotenv
from research_agent.claim_evidence import annotate_evidence
from research_agent.obsidian_ideation import save_ideation_report, audit_writing_output
from research_agent.obsidian_traceability import process_mapping

def revise(parent, markdown, change_log, clean_units=False):
    parent = Path(parent).resolve(strict=True)
    if not markdown.strip() or not change_log.strip():
        raise ValueError('修订正文与修改说明不能为空')
    meta = json.loads((parent/'manifest.json').read_text(encoding='utf-8-sig'))
    for name in ('report.md','selected_evidence.md'):
        if meta.get('output_sha256',{}).get(name) != hashlib.sha256((parent/name).read_bytes()).hexdigest():
            raise ValueError('父版本文件哈希异常，不能派生修订版')
    # Only immutable verification attachments travel to a child, never approval.
    attachment = parent/'pdf_verification.json'
    attachment_sha = None
    if attachment.exists() or meta.get('outputs',{}).get('pdf_verification'):
        attachment_sha = hashlib.sha256(attachment.read_bytes()).hexdigest()
        if meta.get('output_sha256',{}).get(attachment.name) != attachment_sha:
            raise ValueError('PDF核查附件哈希异常，不能派生修订版')
    evidence = (parent/'selected_evidence.md').read_text(encoding='utf-8-sig')
    sources = meta.get('selected_sources') or []
    if '[Evidence E' not in evidence:
        evidence = annotate_evidence(evidence,sources)
    cleanup = []
    if clean_units:
        from research_agent.claim_evidence import clean_evidence
        evidence, cleanup = clean_evidence(evidence, sources)
    answer, corrections, issues = process_mapping(markdown,evidence,sources)
    warnings = list(dict.fromkeys(issues + audit_writing_output(answer,evidence,sources,output_kind='synthesis')))
    path = save_ideation_report(answer, meta.get('question',''), answer=answer,
        source_path=meta.get('evidence_bundle',''),source_hash=meta.get('evidence_sha256',''),
        model='author_revision',audit_warnings=warnings,selected_evidence=evidence,
        selected_sources=sources,raw_answer=markdown,path_corrections=corrections)
    target = path.parent/'manifest.json'
    child = json.loads(target.read_text(encoding='utf-8'))
    child['evidence_cleanup'] = cleanup
    child['revision_of'] = parent.name
    child['parent_report_sha256'] = meta['output_sha256']['report.md']
    child['revision_change_log'] = change_log
    # Claim/page bindings remain history until revalidated against the child text.
    if (parent/'primary_source_bindings.json').is_file():
        child['parent_primary_source_bindings_sha256'] = hashlib.sha256((parent/'primary_source_bindings.json').read_bytes()).hexdigest()
    if attachment_sha:
        shutil.copyfile(attachment, path.parent/attachment.name)
        child['outputs']['pdf_verification'] = attachment.name
        child['output_sha256'][attachment.name] = attachment_sha
    child['revision_scope'] = {
        'evidence_changed': hashlib.sha256(evidence.encode()).hexdigest() != meta['output_sha256']['selected_evidence.md'],
        'parent_report_sha256': meta['output_sha256']['report.md'],
        'review_policy': 'new_version_requires_review; local_preflight_is_not_approval'}
    target.write_text(json.dumps(child,ensure_ascii=False,indent=2),encoding='utf-8')
    return path.parent

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--parent',required=True,type=Path)
    parser.add_argument('--markdown-file',required=True,type=Path)
    parser.add_argument('--change-log',required=True)
    parser.add_argument('--clean-evidence',action='store_true',help='清理证据脚手架、排除过渡单元并保留原E编号')
    args = parser.parse_args()
    load_dotenv(Path(__file__).resolve().parent/'.env')
    print(json.dumps({'directory':str(revise(args.parent,args.markdown_file.read_text(encoding='utf-8'),args.change_log,clean_units=args.clean_evidence)), 'model_calls':0}))
