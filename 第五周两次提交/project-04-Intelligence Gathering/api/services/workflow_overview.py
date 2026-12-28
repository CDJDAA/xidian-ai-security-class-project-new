"""Read-only workflow inventory. Never launches jobs or rewrites source files."""
import hashlib
import json
from pathlib import Path
import re
from datetime import datetime, timezone
import yaml
from api.services import review_bridge as reviews


def hash_text(path):
    return hashlib.sha256(path.read_text(encoding='utf-8-sig').encode('utf-8')).hexdigest()


def snapshot():
    root=reviews.project_root().resolve()
    vault=root.parent
    warnings=[]; notes=[]
    for folder in ('10_Papers','20_Themes'):
        for path in sorted((root/folder).glob('*.md')):
            try:
                safe=reviews.contained(root,path.relative_to(root))
                text=safe.read_text(encoding='utf-8-sig')
                front=re.match(r'\A---\s*\n(.*?)\n---(?:\s*\n|$)',text,re.S)
                meta=yaml.safe_load(front[1]) if front else None
                if not isinstance(meta,dict) or meta.get('type') not in ('paper','theme'):
                    raise ValueError('缺少有效论文/主题属性')
                ready=meta.get('status') in ('reviewed','published') and meta.get('ai_researcher_ready') is True
                notes.append({'path':safe.relative_to(vault).as_posix(),'title':meta.get('title') or path.stem,
                    'type':meta['type'],'status':meta.get('status','unknown'),'ready':ready,
                    'source_hash':meta.get('source_hash'),'note_sha256':hash_text(safe)})
            except (ValueError,OSError,yaml.YAMLError) as exc:
                warnings.append(f'{path.name}：{exc}')
    reference_dir=root/'30_Projects/AI-Researcher/References'
    manifests=sorted(reference_dir.glob('*.manifest.json'))
    ref={'status':'missing','selected_count':0,'added':[],'modified':[],'removed':[],'path':'','sha256':None}
    if len(manifests)>1:
        warnings.append('发现多个 Reference；总览暂按 multi-agent-security 显示，其他主题请单独检查。')
    manifest=reference_dir/'multi-agent-security.manifest.json'
    if not manifest.exists() and len(manifests)==1:manifest=manifests[0]
    try:
        if manifest.exists():
            data=reviews.read_json(reviews.contained(root,manifest.relative_to(root)))
            md=manifest.with_name(manifest.name.replace('.manifest.json','.reference.md'))
            md=reviews.contained(root,md.relative_to(root))
            expected=data.get('reference_sha256')
            if not expected or hash_text(md)!=expected:
                raise ValueError('Reference 与 manifest 哈希不一致或缺少哈希')
            old={n['path']:n['note_sha256'] for n in data['selected']}
            current={n['path']:n['note_sha256'] for n in notes if n['ready']}
            ref.update(status='current' if old==current else 'outdated',path=str(md),sha256=expected,
                selected_count=len(old),added=sorted(current.keys()-old.keys()),removed=sorted(old.keys()-current.keys()),
                modified=sorted(k for k in old.keys()&current.keys() if old[k]!=current[k]))
    except (ValueError,OSError,KeyError,TypeError) as exc:
        ref['status']='invalid';warnings.append(str(exc))
    pending=[]
    represented={n['source_hash'] for n in notes if n.get('source_hash')}
    for pdf in sorted((root/'90_Attachments').glob('*.pdf')):
        try:
            safe=reviews.contained(root,pdf.relative_to(root))
            with safe.open('rb') as f:
                digest=hashlib.file_digest(f,'sha256').hexdigest()
            if digest not in represented:pending.append({'name':pdf.name,'path':str(safe)})
        except (OSError,ValueError) as exc:warnings.append(f'{pdf.name}：{exc}')
    reports=[]
    for item in sorted(reviews.roots()[0].glob('*/manifest.json'),reverse=True):
        try:
            directory,report,evidence=reviews.report_files(item.parent.name)
            meta=reviews.read_json(item)
            outputs=meta.get('output_sha256',{})
            valid=all(outputs.get(n)==reviews.sha(directory/n) for n in ('report.md','selected_evidence.md'))
            current=bool(valid and ref['status']=='current' and meta.get('evidence_sha256')==ref['sha256'])
            cached=reviews.cached_review(item.parent.name,'qwen3.7-flash') if valid else None
            quality=reviews.load_quality(directory,meta,cached)
            reports.append({'id':item.parent.name,'created_at':meta.get('created_at'),'title':meta.get('question') or item.parent.name,
                'valid':valid,'current':current,'reviewed':bool(cached),'review_path':cached['path'] if cached else None,
                'quality':quality,
                'path':str(report),'next':'view_review' if cached else 'review_report'})
        except (ValueError,OSError,KeyError,TypeError) as exc:
            warnings.append(f'{item.parent.name}：{exc}')
    latest=reports[0] if reports else None
    counts={'papers':sum(n['type']=='paper' for n in notes),'reading':sum(n['type']=='paper' and n['status'] not in ('reviewed','published') for n in notes),
        'ready':sum(n['ready'] for n in notes),'unmarked':sum(n['status'] in ('reviewed','published') and not n['ready'] for n in notes),
        'pending_pdf':len(pending),'reports':len(reports),'reviewed_reports':sum(r['reviewed'] for r in reports)}
    if ref['status'] in ('invalid','outdated') or (ref['status']=='missing' and counts['ready']):next_action='export_reference'
    elif latest and not latest['valid']:next_action='inspect_report'
    elif ref['status']=='current' and (not latest or not latest['current']):next_action='generate_synthesis'
    elif latest and latest['quality']['state'] in ('source_attention','revision_required','incomplete_review'):next_action='resolve_quality'
    elif latest:next_action='view_review' if latest['reviewed'] else 'review_report'
    else:next_action='continue_reading'
    return {'checked_at':datetime.now(timezone.utc).isoformat(),'root':str(root),'counts':counts,'reference':ref,
        'notes':notes,'pending_pdfs':pending,'reports':reports,'warnings':warnings,'next_action':next_action,
        'commands':{'export_reference':'cd /d "'+str(reviews.ROOT.parent/'project-01-ai-researcher')+'"\n.\\.venv\\Scripts\\python.exe export_obsidian_reference.py',
        'generate_synthesis':'cd /d "'+str(reviews.ROOT.parent/'project-01-ai-researcher')+'"\n.\\.venv\\Scripts\\python.exe web_ai_researcher.py'},
        'read_only':True,'model_calls':0}
