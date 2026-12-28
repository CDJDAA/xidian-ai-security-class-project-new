"""Local literature review bridge. No model calls on list/read/cache-hit paths."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import threading
import tempfile
from datetime import datetime, timezone
from uuid import uuid4
from api.services.report_quality import load_quality
from api.services.review_preflight import inspect_report, issue_groups

from api.services.paper_discovery import project_root

ROOT = Path(__file__).resolve().parents[2]
LOCK = threading.RLock()
ACTIVE = set()


def roots():
    base = project_root() / '30_Projects'
    return base / 'AI-Researcher/Results', base / 'AI-Scientist-v2/Reviews'


def contained(root, *parts):
    path = root.joinpath(*parts).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError('路径超出允许目录')
    return path


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def reviewer():
    script = ROOT.parent / 'project-02-ai-scientist-v2/review_obsidian.py'
    spec = importlib.util.spec_from_file_location('literature_reviewer', script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return script, module


def report_files(report_id):
    if not re.fullmatch(r'[\w-]+', report_id):
        raise ValueError('无效的报告编号')
    directory = contained(roots()[0], report_id)
    report = contained(directory, 'report.md')
    evidence = contained(directory, 'selected_evidence.md')
    for path in (report, evidence):
        if not path.is_file() or path.stat().st_size > 2_000_000:
            raise ValueError('报告或关联证据不存在，或超过 2 MB')
    return directory, report, evidence


def cached_review(report_id, model):
    _, report, evidence = report_files(report_id)
    _, module = reviewer()
    draft, packet, _ = module.build_packet(report, evidence)
    output = roots()[1]
    for manifest in sorted(output.glob('review_*/manifest.json'), reverse=True):
        try:
            directory = contained(output, manifest.parent.name)
            meta = read_json(directory / 'manifest.json')
            if (meta.get('status') != 'completed' or meta.get('review_scope') == 'partial' or meta.get('model') != model
                    or meta.get('unresolved_issues')
                    or meta.get('manuscript', {}).get('sha256') != sha(report)
                    or meta.get('evidence', {}).get('sha256') != sha(evidence)
                    or meta.get('packet_sha256') != hashlib.sha256(packet.encode()).hexdigest()
                    or (directory/'instructions.txt').read_text(encoding='utf-8') != module.SYSTEM+'\n\n'+module.FORM):
                continue
            review = read_json(directory/'review.json')
            module.validate_review(review, draft)
            module.validate_claim_checks(review, draft, evidence.read_text(encoding='utf-8-sig'))
            if not (directory/'review.md').is_file():
                continue
            return {'id': directory.name, 'path': str(directory), 'created_at': meta.get('created_at'),
                    'review': review, 'markdown': (directory/'review.md').read_text(encoding='utf-8'),
                    'usage':meta.get('usage_record', {'status':'unavailable','cost':None}),
                    'duplicate_issue_groups':issue_groups(review)}
        except (ValueError, KeyError, OSError, TypeError):
            continue
    return None


def previous_review(report_id, model):
    """Display legacy opinions as history; never reuse for the new quality gate."""
    _, report, evidence = report_files(report_id)
    _, module = reviewer()
    for path in sorted(roots()[1].glob('review_*/manifest.json'),reverse=True):
        try:
            directory = contained(roots()[1],path.parent.name)
            meta = read_json(directory/'manifest.json')
            if (meta.get('review_scope') == 'partial' or meta.get('model') != model or meta.get('manuscript',{}).get('sha256') != sha(report)
                    or meta.get('evidence',{}).get('sha256') != sha(evidence)):
                continue
            review = read_json(directory/'review.json')
            module.validate_review(review,report.read_text(encoding='utf-8-sig'))
            return {'id':directory.name,'path':str(directory),'review':review,
                    'markdown':(directory/'review.md').read_text(encoding='utf-8'),
                    'legacy':True,'created_at':meta.get('created_at')}
        except (OSError,ValueError,TypeError,KeyError):
            continue
    return None


def display_review(report_id, model):
    return cached_review(report_id, model) or previous_review(report_id,model)


def reports(model):
    items = []
    for path in sorted(roots()[0].glob('*/manifest.json'), reverse=True):
        try:
            _, report, evidence = report_files(path.parent.name)
            meta = read_json(path)
            cached = cached_review(path.parent.name, model)
            state = load_quality(path.parent, meta, cached)
            previous = previous_review(path.parent.name,model) if not cached else None
            items.append({'id': path.parent.name, 'title': meta.get('question') or path.parent.name,
                          'created_at': meta.get('created_at'), 'status': meta.get('status'),
                          'quality': state,
                          'revision_of':meta.get('revision_of'),
                          'previous_review': {k:v for k,v in previous.items() if k not in ('review','markdown')} if previous else None,
                          'report_path': str(report), 'evidence_path': str(evidence),
                          'cached_review': {k:v for k,v in cached.items() if k not in ('review','markdown')} if cached else None})
        except (OSError, ValueError):
            continue
    parents = {x['revision_of'] for x in items if x.get('revision_of')}
    for item in items:
        item['is_latest_revision'] = item['id'] not in parents
    return items


def task_root():
    path = ROOT / 'cache/literature_reviews'
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_task(task):
    path = contained(task_root(), task['id']+'.json')
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(task, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(path)


def get_task(task_id):
    if not re.fullmatch(r'[0-9a-f]{32}', task_id):
        raise ValueError('无效任务编号')
    with LOCK:
        path = contained(task_root(), task_id+'.json')
        if not path.is_file():
            raise ValueError('任务不存在')
        task = read_json(path)
        if task['status'] in ('queued','running') and task_id not in ACTIVE:
            task.update(status='interrupted', message='服务已重启；可重新检查已有结果，未自动重试模型。')
            save_task(task)
        log = contained(task_root(), task_id+'.log')
        task['log'] = log.read_text(encoding='utf-8', errors='replace')[-16000:] if log.is_file() else ''
        return task


def start(report_id, model):
    if not re.fullmatch(r'[A-Za-z0-9_./:-]{1,100}', model):
        raise ValueError('无效模型名')
    directory, report, evidence = report_files(report_id)
    with LOCK:
        cached = cached_review(report_id, model)
        if cached:
            return {'status':'completed','reused':True,'result':cached,'message':'已复用相同报告、证据、模型和指令的审核；未调用模型。'}
        for task_id in list(ACTIVE):
            task = get_task(task_id)
            if task['report_id']==report_id and task['model']==model:
                return task
        script, module = reviewer()
        module.build_packet(report, evidence)  # Enforce input budget before charging.
        python = script.parent / '.venv-review/Scripts/python.exe'
        if not python.is_file():
            raise ValueError('AI-Scientist-v2 审核环境不存在')
        task={'id':uuid4().hex,'report_id':report_id,'model':model,'status':'queued',
              'created_at':datetime.now(timezone.utc).isoformat(),'reused':False,
              'report_sha256':sha(report),'evidence_sha256':sha(evidence),
              'message':'已排队，本次将调用模型进行文献审核。'}
        save_task(task)
        ACTIVE.add(task['id'])
        thread=threading.Thread(target=worker,args=(task,script,python,report,evidence),daemon=True)
        thread.start()
        return dict(task)


def create_revision(report_id, markdown, change_log):
    directory, report, evidence = report_files(report_id)
    if not isinstance(markdown,str) or not markdown.strip() or len(markdown.encode('utf-8')) > 500_000:
        raise ValueError('修订正文不能为空且不得超过500 KB')
    if not isinstance(change_log,str) or not change_log.strip() or len(change_log)>12000:
        raise ValueError('请提供修改说明，不得超过12000字符')
    root = ROOT.parent/'project-01-ai-researcher'
    with tempfile.TemporaryDirectory(prefix='revision_',dir=task_root()) as temp:
        source = Path(temp)/'revision.md'; source.write_text(markdown,encoding='utf-8')
        from api.services.workflow_control import reference_environment
        result = subprocess.run([str(root/'.venv/Scripts/python.exe'),str(root/'revise_obsidian_report.py'),
            '--parent',str(directory),'--markdown-file',str(source),'--change-log',change_log],
            cwd=root,capture_output=True,text=True,encoding='utf-8',timeout=60,env=reference_environment(root),
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if result.returncode:
        raise ValueError('修订保存失败：'+result.stderr[-2000:])
    value = json.loads(result.stdout)
    child = Path(value['directory']).resolve()
    if not child.is_relative_to(roots()[0].resolve()):
        raise ValueError('修订输出不在允许目录')
    return {'report_id':child.name,'model_calls':0,'message':'已保存为独立修订版，需重新逐主张审核；原版本保留。'}


def confirm_author(report_id, model, expected_hashes, confirmed):
    with LOCK:
        directory, report, evidence = report_files(report_id)
        meta = read_json(directory/'manifest.json')
        if any(meta.get('output_sha256',{}).get(p.name) != sha(p) for p in (report,evidence)):
            raise ValueError('文件与manifest哈希不一致，不能确认')
        cached = cached_review(report_id,model)
        state = load_quality(directory,meta,cached)
        if not confirmed or not state['confirmation_allowed']:
            raise ValueError('需先关闭来源告警、覆盖全部主张并修正审核问题，再由作者明确确认')
        if expected_hashes != state['hashes']:
            raise ValueError('报告、证据或审核已变化，请刷新后重新检查')
        value = {'confirmed':True,'hashes':state['hashes'],'review_id':cached['id'],
                 'confirmed_at':datetime.now(timezone.utc).isoformat(),
                 'scope':'author attestation for this version; not external peer review or PDF verification'}
        path = directory/'author_confirmation.json'
        temporary = path.with_suffix('.tmp')
        temporary.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8'); temporary.replace(path)
        return {'quality':load_quality(directory,meta,cached),'model_calls':0}


def save_review_disposition(report_id, model, issue_ids, rationale):
    with LOCK:
        directory, report, evidence = report_files(report_id)
        cached = cached_review(report_id,model)
        if not cached:
            raise ValueError('没有完整、有效的当前版本逐主张审核')
        review = cached['review']
        issues = review.get('major_concerns',[]) + review.get('minor_comments',[])
        expected = {item['id'] for item in issues}
        if not isinstance(issue_ids,list) or len(issue_ids)!=len(set(issue_ids)) or set(issue_ids)!=expected:
            raise ValueError('处置记录必须覆盖当前审核的每一条意见且不重复')
        if not isinstance(rationale,dict) or set(rationale)!=expected or any(not isinstance(v,str) or not v.strip() for v in rationale.values()):
            raise ValueError('每条审核意见都必须记录采纳或不采纳理由')
        if any(x.get('blocking') for x in review.get('major_concerns',[])):
            raise ValueError('仍有阻断中心论证的问题，需先保存新修订版本')
        meta = read_json(directory/'manifest.json')
        if any(meta.get('output_sha256',{}).get(p.name)!=sha(p) for p in (report,evidence)):
            raise ValueError('报告或证据哈希不匹配')
        value={'report_id':report_id,'report_sha256':sha(report),'evidence_sha256':sha(evidence),
               'review_id':cached['id'],'review_sha256':hashlib.sha256(json.dumps(review,ensure_ascii=False,sort_keys=True).encode()).hexdigest(),
               'issue_ids':issue_ids,'rationale':rationale,'all_issues_recorded':True,
               'recorded_at':datetime.now(timezone.utc).isoformat(),'recorded_by':'codex_assisted_review',
               'author_confirmation':'pending'}
        target=directory/'review_disposition.json';tmp=target.with_suffix('.tmp')
        tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(target)
        return {'quality':load_quality(directory,meta,cached),'disposition':value,'model_calls':0}


def worker(task, script, python, report, evidence):
    try:
        with LOCK:
            task.update(status='running', message='AI-Scientist-v2 正在审阅，完成后自动保存。')
            save_task(task)
        env=os.environ.copy(); env.update(PYTHONUTF8='1', PYTHONIOENCODING='utf-8')
        with (task_root()/(task['id']+'.log')).open('w',encoding='utf-8') as log:
            result=subprocess.run([str(python),str(script),'--input',str(report),'--evidence',str(evidence),
                '--output-dir',str(roots()[1]),'--model',task['model'],'--direct','--max-output-tokens','6000'],
                cwd=script.parent,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=1800,
                creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if result.returncode:
            raise ValueError('审核进程失败，请查看日志；未自动重试或再次消耗 token。')
        if sha(report)!=task['report_sha256'] or sha(evidence)!=task['evidence_sha256']:
            raise ValueError('审核期间报告或证据已变化，不能绑定本次结果；请查看已保存记录。')
        cached=cached_review(task['report_id'],task['model'])
        if not cached:
            raise ValueError('结果已保存，但未通过完整性或引文校验，请查看日志中的目录。')
        task.update(status='completed',result=cached,message='审核完成，结果已自动保存，等待作者确认。')
    except Exception as exc:
        task.update(status='failed',message=str(exc))
    finally:
        with LOCK:
            save_task(task); ACTIVE.discard(task['id'])


def open_folder(report_id, kind, model):
    directory, _, _ = report_files(report_id)
    if kind == 'review':
        cached = display_review(report_id, model)
        if not cached:
            raise ValueError('没有可打开的当前版本审核目录')
        directory = Path(cached['path'])
    elif kind != 'report':
        raise ValueError('无效目录类型')
    if os.name != 'nt':
        raise ValueError('当前仅支持在 Windows 打开本地目录')
    os.startfile(str(directory))
    return {'opened':True}
