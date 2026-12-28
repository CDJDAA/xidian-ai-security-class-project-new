"""Partial review jobs use separate artifacts and never satisfy the full gate."""
import hashlib
import json
import os
import subprocess
import threading
from pathlib import Path
from datetime import datetime, timezone
from uuid import uuid4
from api.services import review_bridge as bridge

def start(report_id,model,claim_ids):
    if not __import__('re').fullmatch(r'[A-Za-z0-9_./:-]{1,100}',model):raise ValueError('模型名无效')
    directory,report,evidence=bridge.report_files(report_id)
    script,module=bridge.reviewer()
    _,packet,_=module.build_packet(report,evidence,claim_ids)
    signature=hashlib.sha256((packet+module.SYSTEM+module.FORM+model+json.dumps(sorted(claim_ids))+
        bridge.sha(script)+bridge.sha(script.with_name('local_review.py'))+bridge.sha(report)+bridge.sha(evidence)).encode()).hexdigest()
    output=bridge.task_root()/'local_results';output.mkdir(exist_ok=True)
    with bridge.LOCK:
        for path in bridge.task_root().glob('*.json'):
            try:
                task=bridge.read_json(path)
                if task.get('local_signature')==signature and task.get('status')=='completed':
                    result=Path(task['result_path']).resolve()
                    if not result.is_relative_to(output.resolve()):continue
                    manifest=bridge.read_json(result/'manifest.json')
                    if manifest.get('status')=='completed' and manifest.get('review_scope')=='partial' and task.get('result_sha256')==bridge.sha(result/'review.json'):
                        return {**task,'reused':True,'message':'已复用局部审核，未调用模型；不计入整篇确认。'}
            except (OSError,ValueError,KeyError):pass
        for task_id in bridge.ACTIVE:
            task=bridge.get_task(task_id)
            if task.get('local_signature')==signature:return task
        task={'id':uuid4().hex,'report_id':report_id,'model':model,'status':'queued','scope':'partial',
              'local_signature':signature,'claim_ids':claim_ids,'created_at':datetime.now(timezone.utc).isoformat(),
              'report_sha256':bridge.sha(report),'evidence_sha256':bridge.sha(evidence),
              'message':'局部复审已排队，仅检查指定主张与上下文，不替代整篇审核。'}
        bridge.save_task(task);bridge.ACTIVE.add(task['id'])
        threading.Thread(target=worker,args=(task,script,report,evidence,output),daemon=True).start()
        return dict(task)

def worker(task,script,report,evidence,output):
    try:
        task.update(status='running');bridge.save_task(task)
        folder=output/task['id'];folder.mkdir()
        env=os.environ.copy();env.update(PYTHONUTF8='1',PYTHONIOENCODING='utf-8')
        with (bridge.task_root()/(task['id']+'.log')).open('w',encoding='utf-8') as log:
            run=subprocess.run([str(script.parent/'.venv-review/Scripts/python.exe'),str(script),
                '--input',str(report),'--evidence',str(evidence),'--output-dir',str(folder),
                '--model',task['model'],'--direct','--max-output-tokens','6000','--claim-ids',','.join(task['claim_ids'])],
                cwd=script.parent,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=1800,
                creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if run.returncode:raise ValueError('局部审核失败，结果与日志已保留，未自动重试。')
        if bridge.sha(report)!=task['report_sha256'] or bridge.sha(evidence)!=task['evidence_sha256']:
            raise ValueError('输入在运行期间变化，不能绑定结果')
        manifests=list(folder.glob('review_*/manifest.json'))
        if len(manifests)!=1:raise ValueError('局部审核输出不完整')
        result=manifests[0].parent;meta=bridge.read_json(manifests[0])
        if meta.get('status')!='completed' or meta.get('review_scope')!='partial':raise ValueError('局部审核引文未通过校验')
        task.update(status='completed',result_path=str(result),result_sha256=bridge.sha(result/'review.json'),
                    local_review=bridge.read_json(result/'review.json'),message='局部复审完成；仅供修订参考，不计入整篇确认。')
    except Exception as exc:task.update(status='failed',message=str(exc))
    finally:
        with bridge.LOCK:bridge.save_task(task);bridge.ACTIVE.discard(task['id'])
