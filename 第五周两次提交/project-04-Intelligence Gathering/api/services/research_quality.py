"""Hash-bound source records and explicit cross-round issue decisions."""
import hashlib
import json
import re
import subprocess
from pathlib import Path
from datetime import datetime, timezone

def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True).encode()).hexdigest()

def claims(directory):
    text=(directory/'report.md').read_text(encoding='utf-8-sig')
    return {m[1]:m[0] for m in re.finditer(r'^\s*\|\s*(C\d+)\s*\|.*$',text,re.M)}

def read_bound(directory,name):
    path=directory/name
    if not path.exists():return None
    value=json.loads(path.read_text(encoding='utf-8'))
    actual=hashlib.sha256((directory/'report.md').read_bytes()).hexdigest()
    if value.get('report_sha256')!=actual:raise ValueError('记录与当前报告哈希不一致')
    return value

def write_bound(directory,name,value):
    value={**value,'report_sha256':hashlib.sha256((directory/'report.md').read_bytes()).hexdigest(),
           'recorded_at':datetime.now(timezone.utc).isoformat()}
    target=directory/name; temp=target.with_suffix('.tmp')
    temp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8');temp.replace(target)
    return value

def save_bindings(directory,bindings,vault):
    """Verify exact local page quotes, never infer semantic support from a match."""
    rows=claims(directory)
    if not isinstance(bindings,list) or not bindings:raise ValueError('原文绑定不能为空')
    seen=set()
    for item in bindings:
        if not isinstance(item,dict):raise ValueError('原文绑定必须是对象')
        if not isinstance(item.get('file'),str) or not item['file'].strip():raise ValueError('缺少PDF文件路径')
        if not isinstance(item.get('sha256'),str) or not re.fullmatch(r'[0-9a-f]{64}',item['sha256']):raise ValueError('PDF哈希格式无效')
        if not isinstance(item.get('quote'),str):raise ValueError('原文引文必须是文本')
        key=(item.get('claim_id'),item.get('file'),item.get('pdf_page'),item.get('quote'))
        if item.get('claim_id') not in rows or key in seen:raise ValueError('未知主张或重复绑定')
        seen.add(key)
        path=(vault/item['file']).resolve()
        if not path.is_relative_to(vault.resolve()) or path.suffix.lower()!='.pdf':raise ValueError('PDF路径不合法')
        if hashlib.sha256(path.read_bytes()).hexdigest()!=item.get('sha256'):raise ValueError('原PDF哈希不匹配')
        page=item.get('pdf_page')
        if type(page)!=int or page<1:raise ValueError('物理页码必须为正整数')
        text=pdf_page_text(path,page)
        quote=item.get('quote','')
        if not quote.strip() or quote not in text:raise ValueError('引文不是指定PDF页的连续原文')
        for field in ('version','locator','scope','limitations'):
            if not isinstance(item.get(field),str) or not item[field].strip():raise ValueError('缺少绑定字段：'+field)
        item['verification']='page_quote_matched; semantic_support_requires_review'
        item['claim_row_sha256']=hashlib.sha256(rows[item['claim_id']].encode()).hexdigest()
    return write_bound(directory,'primary_source_bindings.json',{'bindings':bindings,'full_text_verified':False})

def pdf_page_text(path,page):
    # Reuse the existing lightweight PDF environment rather than the GPU stack.
    python=Path(__file__).resolve().parents[3]/'project-02-ai-scientist-v2/.venv-review/Scripts/python.exe'
    code='import sys;from pypdf import PdfReader;r=PdfReader(sys.argv[1]);print(r.pages[int(sys.argv[2])-1].extract_text())'
    result=subprocess.run([str(python),'-X','utf8','-c',code,str(path),str(page)],capture_output=True,
                          text=True,encoding='utf-8',timeout=60,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if result.returncode:raise ValueError('PDF页面提取失败，请检查页码和02审阅环境')
    return result.stdout.rstrip('\r\n')

def history(directory):
    records=[];seen=set(); current=directory
    while current.exists() and current.name not in seen and len(seen)<128:
        seen.add(current.name)
        bound=read_bound(current,'issue_history.json')
        if bound:records.extend({**x,'report_id':current.name} for x in reversed(bound.get('events',[])))
        meta=json.loads((current/'manifest.json').read_text(encoding='utf-8-sig'))
        parent=meta.get('revision_of')
        if not parent or not re.fullmatch(r'[\w-]+',parent):break
        next_dir=current.parent/parent
        if not (next_dir/'report.md').exists():break
        if hashlib.sha256((next_dir/'report.md').read_bytes()).hexdigest()!=meta.get('parent_report_sha256'):
            raise ValueError('父版本哈希不一致，不能继承问题历史')
        current=next_dir
    return records

def record_issue(directory,review_id,review,event):
    for key in ('issue_id','problem_key','category','state','reason','new_evidence_quote','new_evidence_source'):
        if key in event and not isinstance(event[key],str):raise ValueError('问题记录字段必须为文本：'+key)
    issues={i['id']:i for group in ('major_concerns','minor_comments') for i in review.get(group,[])}
    if event.get('issue_id') not in issues:raise ValueError('意见不属于当前完整审核')
    if event.get('category') not in ('fact','argument','style'):raise ValueError('问题分类无效')
    if event.get('state') not in ('open','resolved','not_adopted','reopened'):raise ValueError('问题状态无效')
    if not re.fullmatch(r'[\w.-]{1,100}',event.get('problem_key','')):raise ValueError('需提供稳定问题编号')
    if not event.get('reason','').strip():raise ValueError('需记录处理理由')
    previous=next((x for x in history(directory) if x['problem_key']==event['problem_key']),None)
    if previous and previous['state'] in ('resolved','not_adopted'):
        if event['state']!='reopened':raise ValueError('已关闭问题再次提出必须显式重新打开')
        if not event.get('new_evidence_quote','').strip() or not event.get('new_evidence_source','').strip():
            raise ValueError('重新打开问题必须提供新证据原文和来源')
        evidence=(directory/'selected_evidence.md').read_text(encoding='utf-8-sig')
        if event['new_evidence_quote'] not in evidence or event['new_evidence_source'] not in evidence:
            raise ValueError('重新打开的证据不在当前冻结材料中')
        if event.get('new_evidence_quote')==previous.get('new_evidence_quote'):raise ValueError('证据未变化')
    issue=issues[event['issue_id']]
    if issue.get('blocking') and event['state'] in ('resolved','not_adopted'):
        raise ValueError('阻断意见需修订并重新审核，不能仅用记录关闭')
    bound=read_bound(directory,'issue_history.json') or {'events':[]}
    bound['events'].append({**event,'review_id':review_id,'review_sha256':digest(review),
                            'issue_snapshot':issue,'recorded_at':datetime.now(timezone.utc).isoformat()})
    return write_bound(directory,'issue_history.json',bound)
