"""Conservative metadata comparison and citation traceability; never invent sources."""
import hashlib
import json
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from urllib.parse import quote
from uuid import uuid4

import httpx
from api.services import review_bridge as bridge, research_quality

VERSION='reference-check-v1'
FIELDS=('title','authors','year','venue','volume','issue','pages','doi')

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def normalized(value):
    value=re.sub('<[^>]+>','',str(value))
    return ''.join(c for c in unicodedata.normalize('NFKD',value).casefold() if c.isalnum())

def doi_value(value):
    value=re.sub(r'^https?://(?:dx\.)?doi\.org/|^doi:\s*','',value.strip(),flags=re.I)
    return value.lower()

def validate_references(references):
    if not isinstance(references,list) or not references or len(references)>200: raise ValueError('参考文献须为1至200项的数组')
    ids=set()
    for r in references:
        if not isinstance(r,dict) or not re.fullmatch(r'S\d+',str(r.get('source_id',''))):raise ValueError('source_id须为S编号')
        if r['source_id'] in ids:raise ValueError('source_id重复')
        ids.add(r['source_id'])
        if any(not isinstance(v,str) or len(v)>2000 for v in r.values()):raise ValueError('参考文献字段均须为不超过2000字符的文本')

def crossref(item):
    def year(key):
        parts=(item.get(key) or {}).get('date-parts') or []
        return str(parts[0][0]) if parts and parts[0] else ''
    years=list(dict.fromkeys(filter(None,[year('published-print'),year('published-online'),year('issued')])) )
    return {'title':(item.get('title') or [''])[0],'authors':'; '.join(' '.join(filter(None,[a.get('given'),a.get('family')])) or a.get('name','') for a in item.get('author',[])),
      'year':years[0] if years else '', 'years':years,'venue':(item.get('container-title') or [''])[0],
      'volume':item.get('volume',''),'issue':item.get('issue',''),'pages':item.get('page') or item.get('article-number',''),
      'doi':doi_value(item.get('DOI','')),'url':item.get('URL','')}

def openalex(item):
    location=item.get('primary_location') or {};source=location.get('source') or {};biblio=item.get('biblio') or {}
    first=biblio.get('first_page') or '';last=biblio.get('last_page') or ''
    return {'title':item.get('title') or '', 'authors':'; '.join((a.get('author') or {}).get('display_name','') for a in item.get('authorships',[])),
      'year':str(item.get('publication_year') or ''),'venue':source.get('display_name') or '',
      'volume':biblio.get('volume') or '', 'issue':biblio.get('issue') or '', 'pages':first+('-'+last if last and last!=first else ''),
      'doi':doi_value(item.get('doi') or ''),'url':item.get('id') or ''}

def fetch(url,params=None):
    try:
        with httpx.Client(timeout=15,follow_redirects=False,headers={'User-Agent':'EvidenceManuscript/1.0 (bibliographic verification)'}) as client:
            response=client.get(url,params=params)
        if response.status_code!=200:return {'status':'not_found' if response.status_code==404 else 'unavailable','http_status':response.status_code,'url':url}
        return {'status':'found','data':response.json(),'url':url}
    except (httpx.HTTPError,ValueError):return {'status':'unavailable','url':url}

def compare(reference,record):
    fields=[]
    for key in FIELDS:
        supplied=reference.get(key,'').strip();actual=record.get(key,'')
        status='missing_input' if not supplied else 'missing_provider' if not actual else 'match' if normalized(supplied)==normalized(actual) else 'difference'
        if key=='doi' and supplied and actual:status='match' if doi_value(supplied)==doi_value(actual) else 'difference'
        if key=='year' and supplied in record.get('years',[]) and supplied!=actual:status='publication_date_variant'
        fields.append({'field':key,'input':supplied,'record':actual,'status':status})
    return fields

def lookup(reference):
    doi=doi_value(reference.get('doi',''))
    row={'source_id':reference['source_id'],'input':reference,'providers':[],'status':'unverifiable','notes':[]}
    if not doi:
        if not reference.get('title','').strip():row['notes'].append('缺少DOI和标题，无法查询');return row
        response=fetch('https://api.crossref.org/works',{'query.bibliographic':reference['title']+' '+reference.get('authors',''),'rows':3})
        candidates=(response.get('data',{}).get('message') or {}).get('items',[]) if response['status']=='found' else []
        row.update(status='candidate_only' if candidates else 'unverifiable',candidates=[crossref(r) for r in candidates],providers=[{k:v for k,v in response.items() if k!='data'}])
        row['notes'].append('标题检索仅返回候选；需人工确认DOI后重新核验。预印本、中文文献等可能未被覆盖。')
        return row
    if not re.fullmatch(r'10\.\d{4,9}/\S+',doi):row.update(status='needs_fix');row['notes'].append('DOI格式无效');return row
    urls=[('Crossref','https://api.crossref.org/works/'+quote(doi,safe=''),crossref),('OpenAlex','https://api.openalex.org/works/https://doi.org/'+quote(doi,safe=''),openalex)]
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses=list(pool.map(lambda item:fetch(item[1]),urls))
    for (name,url,parse),response in zip(urls,responses):
        provider={'name':name,**{k:v for k,v in response.items() if k!='data'}}
        if response['status']=='found':
            try:
                record=parse(response['data']['message'] if name=='Crossref' else response['data'])
                provider.update(record=record,fields=compare(reference,record))
            except (TypeError,KeyError,IndexError,AttributeError):provider['status']='invalid_response'
        row['providers'].append(provider)
    found=[p for p in row['providers'] if p.get('record')]
    if not found:row['notes'].append('登记库未找到或查询失败；不能据此断言文献不存在');return row
    row['suggested']=found[0]['record']
    differences=[f for p in found for f in p['fields'] if f['status']=='difference']
    core_conflict=any(f['field'] in {'title','doi'} for f in differences)
    if core_conflict:row['status']='needs_fix'
    elif differences or any(f['status']=='publication_date_variant' for p in found for f in p['fields']):row['status']='check_suggested'
    else:
        complete=all(reference.get(k,'').strip() and all(p['record'].get(k) for p in found) for k in ('title','authors','year','venue'))
        consistent=len(found)==2 and all(normalized(found[0]['record'].get(k,''))==normalized(found[1]['record'].get(k,'')) for k in ('title','authors','year','venue','doi'))
        row['status']='metadata_matched' if complete and consistent else 'single_source_or_incomplete'
    row['notes'].append('Crossref与OpenAlex可能共享登记数据；字段差异包含缩写及出版版本差异，需人工核实。书目匹配不代表正文主张被论文支持。')
    return row

def verify(report_id,references):
    validate_references(references)
    if len(references)>10:raise ValueError('每批最多核验10条，请分批提交')
    directory,report,evidence=bridge.report_files(report_id)
    hashes={'report':bridge.sha(report),'evidence':bridge.sha(evidence)}
    with ThreadPoolExecutor(max_workers=3) as pool:rows=list(pool.map(lookup,references))
    if hashes!={'report':bridge.sha(report),'evidence':bridge.sha(evidence)}:raise ValueError('核验期间报告或证据变化')
    record={'id':uuid4().hex,'version':VERSION,'created_at':datetime.now(timezone.utc).isoformat(),'inputs':hashes,'references_sha256':digest(references),'rows':rows,'model_calls':0}
    root=bridge.contained(directory,'reference_verifications');root.mkdir(exist_ok=True)
    (root/(record['id']+'.json')).write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    return record

def cached_rows(directory,references):
    root=bridge.contained(directory,'reference_verifications');results={}
    for path in sorted(root.glob('*.json'),key=lambda p:p.stat().st_mtime,reverse=True):
        try:
            value=bridge.read_json(bridge.contained(root,path.name))
            if value.get('version')!=VERSION or value.get('inputs')!={'report':bridge.sha(directory/'report.md'),'evidence':bridge.sha(directory/'selected_evidence.md')}:continue
            for row in value['rows']:
                if row['source_id'] not in results and any(digest(r)==digest(row['input']) for r in references):results[row['source_id']]={**row,'verification_id':value['id'],'checked_at':value['created_at']}
        except (OSError,ValueError,KeyError,TypeError):continue
    return results

def trace(directory,chapters,references):
    report=(directory/'report.md').read_text(encoding='utf-8-sig');evidence=(directory/'selected_evidence.md').read_text(encoding='utf-8-sig')
    refs={r['source_id']:r for r in references};rows=[];units={};claims={}
    for m in re.finditer(r'\[Evidence\s+(E\d+)\s*\|\s*source\s+(S\d+)\s*\|\s*kind\s+(\w+)\]\s*\n(.*?)(?=\[Evidence\s+E\d+\s*\||\Z)',evidence,re.S):units[m[1]]={'id':m[1],'source_id':m[2],'kind':m[3],'excerpt':m[4].strip()}
    for line in report.splitlines():
        m=re.match(r'^\s*\|\s*(?:\*\*)?(C\d+)(?:\*\*)?\s*\|',line)
        if m:claims[m[1]]={'row':line,'evidence_ids':re.findall(r'\bE\d+\b',line),'source_ids':re.findall(r'\bS\d+\b',line)}
    try:bindings=(research_quality.read_bound(directory,'primary_source_bindings.json') or {}).get('bindings',[])
    except (OSError,ValueError):bindings=[]
    verified=cached_rows(directory,references)
    for chapter in chapters:
        for number,p in enumerate([p.strip() for p in re.split(r'\n\s*\n',chapter['markdown']) if p.strip() and not p.strip().startswith('#')],1):
            for marker in dict.fromkeys(re.findall(r'\[([CES]\d+)\]',p)):
                claim=claims.get(marker,{})
                ids=claim.get('evidence_ids',[]) if marker.startswith('C') else [marker] if marker.startswith('E') else [u for u,v in units.items() if v['source_id']==marker]
                links=[units[i] for i in ids if i in units]
                source_ids=set(claim.get('source_ids',[]))|{u['source_id'] for u in links}|({marker} if marker.startswith('S') else set())
                pages=[]
                for binding in bindings:
                    # A C binding is not automatically a binding for every E or S source in that claim.
                    if binding.get('claim_id')!=marker:continue
                    file=binding.get('file','');path=(bridge.project_root().parent/file).resolve();vault=bridge.project_root().parent.resolve()
                    try:current=path.is_relative_to(vault) and path.suffix.lower()=='.pdf' and bridge.sha(path)==binding.get('sha256')
                    except OSError:current=False
                    pages.append({k:binding.get(k) for k in ('file','sha256','pdf_page','quote','scope','limitations')}|{'status':'recorded_quote_file_current' if current else 'stale_or_missing_pdf','paper_identity':'not_verified_against_bibliographic_record'})
                rows.append({'chapter':chapter['chapter_id'],'paragraph':number,'citation':marker,'claim_row':claim.get('row'), 'evidence':links,
                  'originals':[{'source_id':sid,'doi':doi_value(refs.get(sid,{}).get('doi','')),'url':refs.get(sid,{}).get('url',''),
                    'bibliographic_status':verified.get(sid,{}).get('status','not_checked')} for sid in sorted(source_ids)],'pdf_bindings':pages,
                  'gaps':(['no_evidence_mapping'] if not links else [])+(['no_verified_pdf_page'] if not any(b['status']=='recorded_quote_file_current' for b in pages) else ['pdf_paper_identity_unverified'])})
    return {'rows':rows,'bibliography':list(verified.values()),'scope':'书目身份、笔记摘录映射和PDF页码绑定分开记录；未读取未提供的原论文，PDF身份与语义支持仍需核验。'}
