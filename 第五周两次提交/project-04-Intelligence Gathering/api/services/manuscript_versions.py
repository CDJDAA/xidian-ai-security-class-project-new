"""Immutable manuscript selections with optimistic current-version updates."""
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from api.services import manuscript_export as exports, manuscript_outline as outlines
from api.services import chapter_drafts as drafts, reference_verification as refs, review_bridge as bridge


def root(report_id,run_id):
    return bridge.contained(outlines.folder(report_id,run_id),'manuscript_versions')


def current_id(path):
    pointer=path/'current.json'
    return bridge.read_json(pointer).get('id') if pointer.exists() else None


def load(report_id,run_id,version_id):
    if not re.fullmatch(r'[0-9a-f]{32}',version_id):raise ValueError('无效整稿版本编号')
    path=bridge.contained(root(report_id,run_id),version_id+'.json')
    record=bridge.read_json(path)
    if record.get('record_sha256')!=refs.digest({k:v for k,v in record.items() if k!='record_sha256'}):
        raise ValueError('整稿版本记录完整性校验失败')
    if record.get('id')!=version_id or record.get('run_id')!=run_id:raise ValueError('整稿版本不属于本提纲')
    return record


def content_snapshot(report_id,run_id,draft_ids,references):
    if references:refs.validate_references(references)
    directory,run,chapters,hashes=exports.assemble(report_id,run_id,draft_ids)
    return {'run_id':run_id,'draft_ids':draft_ids,'references':references,'inputs':hashes,
      'outline_sha256':refs.digest({'outline':run['outline'],'terminology':run.get('terminology','')}),
      'chapters':[{k:c[k] for k in ('chapter_id','draft_id','sha256')} for c in chapters]}


def check_context(report_id,run_id,draft_ids,references):
    directory,_,chapters,_=exports.assemble(report_id,run_id,draft_ids)
    # A new local check, bibliography correction, or changed PDF makes old checks historical.
    trace=refs.trace(directory,chapters,references)
    verification={c['draft_id']:drafts.verifications(report_id,c['draft_id'])[:1] for c in chapters}
    implementation={module.__name__:bridge.sha(Path(module.__file__)) for module in (drafts,refs,exports,outlines)}
    return refs.digest({'trace':trace,'verification':verification,'schema':'manuscript-check-context-v1','implementation':implementation})


def save(report_id,run_id,draft_ids,references,note,expected_current,make_current=True):
    if not isinstance(note,str) or not note.strip() or len(note)>4000:raise ValueError('请填写整稿版本说明（最多4000字）')
    with bridge.LOCK:
        path=root(report_id,run_id);actual=current_id(path)
        if actual!=expected_current:raise ValueError('当前整稿版本已被其他操作更新，请刷新版本列表后再保存')
        snapshot=content_snapshot(report_id,run_id,draft_ids,references)
        fingerprint=refs.digest(snapshot)
        if actual and load(report_id,run_id,actual)['fingerprint']==fingerprint:
            return {**load(report_id,run_id,actual),'reused':True}
        record={'id':uuid4().hex,'run_id':run_id,'parent_id':actual,
          'created_at':datetime.now(timezone.utc).isoformat(),'note':note.strip(),
          'snapshot':snapshot,'fingerprint':fingerprint,'model_calls':0}
        record['record_sha256']=refs.digest(record)
        path.mkdir(parents=True,exist_ok=True)
        (path/(record['id']+'.json')).write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
        if make_current:
            temp=path/'current.tmp';temp.write_text(json.dumps({'id':record['id']}),encoding='utf-8');temp.replace(path/'current.json')
        return record


def validate_selection(report_id,run_id,version_id,draft_ids,references):
    version=load(report_id,run_id,version_id)
    snapshot=content_snapshot(report_id,run_id,draft_ids,references)
    if refs.digest(snapshot)!=version['fingerprint']:
        raise ValueError('章节、参考文献或来源与保存的整稿版本不一致，请先保存新版本')
    return version


def adopt(report_id,run_id,version_id,expected_current):
    with bridge.LOCK:
        path=root(report_id,run_id);actual=current_id(path)
        if actual!=expected_current:raise ValueError('当前整稿版本已变化，请刷新后再采纳候选')
        version=load(report_id,run_id,version_id)
        if not version.get('auto_revision',{}).get('requires_author_acceptance'):raise ValueError('该版本不是待作者确认的自动修订候选')
        if version.get('snapshot',{}).get('inputs')!=outlines.inputs(report_id)[1]:raise ValueError('候选来源已过期，不能设为当前版本')
        if version.get('auto_revision',{}).get('requires_author_acceptance'):
            export_root=bridge.contained(bridge.report_files(report_id)[0],'manuscript_exports')
            valid=False
            for item in export_root.glob('*/manifest.json'):
                try:
                    export=bridge.read_json(item)
                    if export.get('manuscript_version_id')==version_id and export.get('check',{}).get('transition_status')=='checked' and export.get('check',{}).get('ready') is True:
                        valid=True;break
                except (OSError,ValueError):continue
            if not valid:raise ValueError('候选尚未完成无待处理项的整稿复查，不能采纳')
        temp=path/'current.tmp';temp.write_text(json.dumps({'id':version_id}),encoding='utf-8');temp.replace(path/'current.json')
        return {'current_id':version_id,'message':'作者已明确采纳该候选为当前整稿版本；仍须重新检查和导出。'}


def list_versions(report_id,run_id):
    path=root(report_id,run_id);rows=[]
    directory,_,_=bridge.report_files(report_id)
    export_root=bridge.contained(directory,'manuscript_exports')
    history=[]
    for item in sorted(export_root.glob('*/manifest.json'),key=lambda p:p.stat().st_mtime,reverse=True):
        try:history.append(bridge.read_json(bridge.contained(export_root,item.parent.name)/'manifest.json'))
        except (ValueError,OSError):continue
    for item in sorted(path.glob('*.json'),key=lambda p:p.stat().st_mtime,reverse=True):
        if item.name=='current.json':continue
        try:record=load(report_id,run_id,item.stem)
        except (ValueError,OSError):continue
        snapshot=record['snapshot'];reasons=[];context=None
        try:
            actual=content_snapshot(report_id,run_id,snapshot['draft_ids'],snapshot['references'])
            if refs.digest(actual)!=record['fingerprint']:reasons.append('章节、提纲或来源内容变化')
            else:context=check_context(report_id,run_id,snapshot['draft_ids'],snapshot['references'])
        except (ValueError,OSError,KeyError):reasons.append('来源过期或选中章节缺失，需检查版本')
        checks=[]
        for export in history:
            if export.get('manuscript_version_id')!=record['id']:continue
            valid=not reasons and export.get('manuscript_fingerprint')==record['fingerprint'] and export.get('check_context')==context
            try:
                folder=bridge.contained(export_root,export['id'])
                valid=bool(valid and export.get('files') and all(bridge.sha(bridge.contained(folder,name))==sha for name,sha in export['files'].items()))
            except (ValueError,OSError):valid=False
            checks.append({'id':export['id'],'created_at':export['created_at'],'valid':valid,
              'ready':bool(valid and export['check']['ready']),'transition_status':export['check'].get('transition_status'),
              'reason':'' if valid else '输入、核验记录、PDF状态或导出文件已变化，检查仅供历史参考'})
        record.update(stale=bool(reasons),stale_reasons=reasons,exports=checks,
            check_state='valid' if any(c['valid'] for c in checks) else 'outdated' if checks else 'pending')
        rows.append(record)
    return {'current_id':current_id(path),'versions':rows,'model_calls':0}
