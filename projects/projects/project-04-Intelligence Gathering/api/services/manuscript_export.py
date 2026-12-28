"""Version-explicit assembly, readiness checks and portable Markdown/Word export."""
import json
import re
import zipfile
from datetime import datetime, timezone
from uuid import uuid4
from xml.sax.saxutils import escape
from xml.etree import ElementTree as ET
from api.services import chapter_drafts as drafts, manuscript_outline as outlines, review_bridge as bridge
from api.services import reference_verification


def assemble(report_id,run_id,draft_ids):
    directory,hashes=outlines.inputs(report_id)
    run=bridge.read_json(outlines.folder(report_id,run_id)/'manifest.json')
    if run.get('status') in {'queued','running'}: raise ValueError('请等待提纲任务结束后再组装')
    if run.get('inputs')!=hashes: raise ValueError('提纲来源已变化，请重新生成')
    if len(run['chapters'])!=len(run['outline']): raise ValueError('提纲章节尚未全部生成')
    if len(draft_ids)!=len(run['chapters']) or len(set(draft_ids))!=len(draft_ids): raise ValueError('必须为每章选择不同的草稿版本')
    available={d['id']:d for d in drafts.list_drafts(report_id)};chapters=[]
    for i,did in enumerate(draft_ids):
        if did not in available: raise ValueError('草稿不存在或文件完整性检查失败')
        d=available[did];org=d.get('organization') or {}
        if org.get('run_id')!=run_id or org.get('chapter_id')!=f'CH{i+1}': raise ValueError('选择的草稿不属于对应提纲章节')
        if d.get('inputs',{}).get('report_sha256')!=hashes['report.md'] or d.get('inputs',{}).get('evidence_sha256')!=hashes['selected_evidence.md']: raise ValueError('草稿来源版本已过期')
        chapters.append({'chapter_id':f'CH{i+1}','title':run['outline'][i]['title'],'draft_id':did,'markdown':d['markdown'],'sha256':d['draft_sha256']})
    return directory,run,chapters,hashes


def inspect(report_id,chapters,references,report_text,evidence):
    issues=[];coverage=[];used=set();units={}
    for m in re.finditer(r'\[Evidence\s+(E\d+)\s*\|\s*source\s+(S\d+).*?(?=\[Evidence\s+E\d+\s*\||\Z)',evidence,re.S): units[m[1]]=(m[2],m[0])
    claim_sources={}
    for row in report_text.splitlines():
        match=re.match(r'^\s*\|\s*(?:\*\*)?(C\d+)(?:\*\*)?\s*\|',row)
        if match: claim_sources[match[1]]=set(re.findall(r'\bS\d+\b',row))
    sources={v[0] for v in units.values()}
    for c in chapters:
        paragraphs=[p.strip() for p in re.split(r'\n\s*\n',c['markdown']) if p.strip() and not p.strip().startswith('#')]
        cited=0
        for i,p in enumerate(paragraphs,1):
            markers=re.findall(r'\[([CES]\d+)\]',p)
            known=[]
            for marker in markers:
                if marker in units:used.add(units[marker][0]);known.append(marker)
                elif marker in claim_sources:used.update(claim_sources[marker]);known.append(marker)
                elif marker in sources:used.add(marker);known.append(marker)
                else:issues.append({'kind':'invalid_citation','chapter':c['chapter_id'],'paragraph':i,'reason':'未知引用 '+marker})
            if known:cited+=1
            if not known:issues.append({'kind':'citation_gap','chapter':c['chapter_id'],'paragraph':i,'reason':'该段缺少可解析的引用'})
            if '[证据不足]' in p:issues.append({'kind':'evidence_gap','chapter':c['chapter_id'],'paragraph':i,'reason':'保留证据不足标记'})
        checks=drafts.verifications(report_id,c['draft_id'])
        if not checks:issues.append({'kind':'pending_verification','chapter':c['chapter_id'],'reason':'此版本尚无有效逐段核验'})
        else:
            for i,check in enumerate(checks[0]['checks'],1):
                if check['verdict']!='supported':issues.append({'kind':'semantic_gap','chapter':c['chapter_id'],'paragraph':i,'reason':check['verdict']+'：'+check['reason']})
        coverage.append({'chapter':c['chapter_id'],'paragraphs':len(paragraphs),'cited':cited,'ratio':cited/len(paragraphs) if paragraphs else 0})
    if not isinstance(references,list) or len(references)>200:raise ValueError('参考文献必须为数组，最多200条')
    by_source={}
    for ref in references:
        if not isinstance(ref,dict) or not isinstance(ref.get('source_id'),str) or not re.fullmatch(r'S\d+',ref['source_id']):raise ValueError('参考文献需包含有效source_id')
        if ref['source_id'] in by_source:raise ValueError('参考文献source_id重复')
        for k in ('title','authors','year','venue','doi','url'):
            if k in ref and (not isinstance(ref[k],str) or len(ref[k])>2000):raise ValueError('参考文献字段必须为文本且不超过2000字符')
        by_source[ref['source_id']]=ref
    for sid in sorted(used):
        ref=by_source.get(sid,{})
        missing=[k for k in ('title','authors','year','venue') if not ref.get(k,'').strip()]
        if not ref.get('doi','').strip() and not ref.get('url','').strip():missing.append('doi或url')
        if missing:issues.append({'kind':'reference_incomplete','source_id':sid,'reason':'缺少 '+', '.join(missing)})
        if ref.get('year') and not re.fullmatch(r'\d{4}',ref['year']):issues.append({'kind':'reference_year','source_id':sid,'reason':'年份需为四位数字'})
        if ref.get('doi') and not re.fullmatch(r'(?:https://doi.org/)?10\.\d{4,9}/\S+',ref['doi']):issues.append({'kind':'reference_doi','source_id':sid,'reason':'DOI格式异常'})
    for sid in by_source.keys()-used:issues.append({'kind':'unused_reference','source_id':sid,'reason':'参考文献未被正文引用'})
    issues.extend(outlines.deterministic_issues(chapters))
    return {'coverage':coverage,'issues':issues,'used_sources':sorted(used),'references':references,
      'reference_scope':'仅检查字段完整性、编号覆盖和格式，不代表书目信息已外部验证'}


def package(report_id,run_id,draft_ids,references,semantic=False,model='qwen3.7-flash'):
    directory,run,chapters,hashes=assemble(report_id,run_id,draft_ids)
    check=inspect(report_id,chapters,references,(directory/'report.md').read_text(encoding='utf-8-sig'),(directory/'selected_evidence.md').read_text(encoding='utf-8-sig'))
    trace=reference_verification.trace(directory,chapters,references)
    check['citation_trace']=trace
    checked={r['source_id']:r for r in trace['bibliography']}
    for sid in check['used_sources']:
        status=checked.get(sid,{}).get('status','not_checked')
        if status!='metadata_matched':check['issues'].append({'kind':'bibliography_verification','source_id':sid,'status':status,'reason':'书目尚未完成多源字段匹配，需查看差异或补充核验'})
    for row in trace['rows']:
        if row['gaps']:check['issues'].append({'kind':'original_source_gap','chapter':row['chapter'],'paragraph':row['paragraph'],'citation':row['citation'],'reason':', '.join(row['gaps'])})
    # Never apply the old generation audit to newly selected revisions.
    check['transition_status']='pending';check['model_calls']=0
    if semantic:
        if not re.fullmatch(r'[A-Za-z0-9_./:-]{1,100}',model):raise ValueError('模型名无效')
        issues,usage=outlines.audit(model,chapters,run['outline'],run['terminology'])
        check.update(transition_status='checked',semantic_issues=issues,usage=usage,model_calls=1)
        check['issues'].extend(issues)
    else:
        check['issues'].append({'kind':'transition_pending','reason':'尚未对本次选择的章节版本执行模型衔接与一致性检查'})
    if outlines.inputs(report_id)[1]!=hashes:raise ValueError('检查期间来源变化，请重试')
    for c in chapters:
        path=bridge.contained(bridge.contained(directory,'chapter_drafts'),c['draft_id'])/'draft.md'
        if bridge.sha(path)!=c['sha256']:raise ValueError('检查期间章节变化')
    check['ready']=not check['issues']
    return directory,run,chapters,hashes,check


def markdown_text(run,chapters,check):
    text='# 论文整稿草稿\n\n本稿按选定章节版本组装，保留内部证据标记。未解决问题见文末检查记录。\n\n'
    for c in chapters:
        text+=f"## {c['chapter_id']} {c['title']}\n\n"+c['markdown']+'\n\n'
    text+='## 参考文献与来源映射\n\n'
    by_id={r['source_id']:r for r in check['references']}
    for sid in check['used_sources']:
        r=by_id.get(sid,{})
        text+=f"[{sid}] "+'；'.join(r.get(k,'').strip() or f'【缺少{k}】' for k in ('authors','year','title','venue'))+'；'+(r.get('doi') or r.get('url') or '【缺少DOI或URL】')+'\n\n'
    text+='## 证据编号与来源映射\n\n'+check.get('source_mapping','')+'\n\n'
    text+='## 引用到原文核验记录\n\n'+check.get('citation_trace',{}).get('scope','')+'\n\n'
    for row in check.get('citation_trace',{}).get('rows',[]):
        text+=json.dumps(row,ensure_ascii=False)+'\n\n'
    for row in check.get('citation_trace',{}).get('bibliography',[]):
        text+=json.dumps(row,ensure_ascii=False)+'\n\n'
    text+='## 整稿检查记录\n\n'+check['reference_scope']+'。\n\n'
    for c in check['coverage']:text+=f"- {c['chapter']} 引用覆盖 {c['cited']}/{c['paragraphs']} 段\n"
    for issue in check['issues']:text+='\n- '+json.dumps(issue,ensure_ascii=False)
    return text+'\n'


def word_bytes(markdown):
    """Minimal portable OOXML with native headings, paragraphs and CJK fonts."""
    from io import BytesIO
    paragraphs=[]
    for block in re.split(r'\n\s*\n',markdown):
        for line in block.splitlines() if block.startswith('#') else [block]:
            if not line.strip():continue
            m=re.match(r'^(#{1,6})\s+(.*)',line)
            style='Title' if m and len(m[1])==1 else 'Heading1' if m else 'Normal'
            text=m[2] if m else line
            text=re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]','',text)
            runs='<w:br/>'.join('<w:t xml:space="preserve">'+escape(part)+'</w:t>' for part in text.split('\n'))
            paragraphs.append(f'<w:p><w:pPr><w:pStyle w:val="{style}"/></w:pPr><w:r>{runs}</w:r></w:p>')
    ns='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    document=f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="{ns}"><w:body>'+''.join(paragraphs)+'<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr></w:body></w:document>'
    styles=f'<w:styles xmlns:w="{ns}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="宋体"/><w:sz w:val="22"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="140" w:line="320" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style><w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:pPr><w:keepNext/></w:pPr><w:rPr><w:b/><w:color w:val="000000"/><w:sz w:val="36"/></w:rPr></w:style><w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:pPr><w:keepNext/><w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:b/><w:sz w:val="28"/></w:rPr></w:style></w:styles>'
    buf=BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>')
        z.writestr('_rels/.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr('word/_rels/document.xml.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>')
        z.writestr('word/document.xml',document);z.writestr('word/styles.xml',styles)
    return buf.getvalue()


def create(report_id,run_id,draft_ids,references,semantic=False,model='qwen3.7-flash',version_id=None):
    from api.services import manuscript_versions as versions
    version=None;context=None
    if version_id:
        version=versions.validate_selection(report_id,run_id,version_id,draft_ids,references)
        context=versions.check_context(report_id,run_id,draft_ids,references)
    directory,run,chapters,hashes,check=package(report_id,run_id,draft_ids,references,semantic,model)
    if version and (versions.check_context(report_id,run_id,draft_ids,references)!=context):
        raise ValueError('检查期间核验记录或PDF状态变化，请重新检查')
    markers=set(re.findall(r'\[([CE]\d+)\]','\n'.join(c['markdown'] for c in chapters)))
    report=(directory/'report.md').read_text(encoding='utf-8-sig');evidence=(directory/'selected_evidence.md').read_text(encoding='utf-8-sig')
    mapping=[]
    for row in report.splitlines():
        match=re.match(r'^\s*\|\s*(?:\*\*)?(C\d+)(?:\*\*)?\s*\|',row)
        if match and match[1] in markers:
            mapping.append(row);markers.update(re.findall(r'\bE\d+\b',row))
    for match in re.finditer(r'\[Evidence\s+(E\d+)\s*\|.*?(?=\[Evidence\s+E\d+\s*\||\Z)',evidence,re.S):
        if match[1] in markers:mapping.append(match[0].strip())
    check['source_mapping']='\n\n'.join(mapping)
    export_id=uuid4().hex;root=bridge.contained(directory,'manuscript_exports');target=bridge.contained(root,export_id);target.mkdir(parents=True)
    markdown=markdown_text(run,chapters,check)
    (target/'manuscript.md').write_text(markdown,encoding='utf-8')
    (target/'manuscript.docx').write_bytes(word_bytes(markdown))
    value={'id':export_id,'run_id':run_id,'created_at':datetime.now(timezone.utc).isoformat(),'draft_ids':draft_ids,'inputs':hashes,'chapters':[{k:c[k] for k in ('chapter_id','draft_id','sha256')} for c in chapters],'check':check,
      'manuscript_version_id':version_id,'manuscript_fingerprint':version['fingerprint'] if version else None,'check_context':context,
      'files':{name:bridge.sha(target/name) for name in ('manuscript.md','manuscript.docx')}}
    (target/'manifest.json').write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    packet = review_packet(report_id, export_id)
    value['word_validation'] = {'status': 'text_matched',
        'docx_sha256': packet['docx_sha256'], 'markdown_sha256': packet['markdown_sha256'],
        'review_status': 'prepared_not_reviewed'}
    (target/'manifest.json').write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    return value


def download(report_id,export_id,format):
    if format not in {'md','docx'} or not re.fullmatch(r'[0-9a-f]{32}',export_id):raise ValueError('无效导出参数')
    directory,_,_=bridge.report_files(report_id);target=bridge.contained(bridge.contained(directory,'manuscript_exports'),export_id)
    manifest=bridge.read_json(target/'manifest.json');path=bridge.contained(target,'manuscript.'+format)
    if bridge.sha(path)!=manifest['files'][path.name]:raise ValueError('导出文件完整性检查失败')
    return path


def review_packet(report_id, export_id):
    """Freeze review input from the actual DOCX, not a pre-export draft."""
    docx = download(report_id, export_id, 'docx')
    md = download(report_id, export_id, 'md')
    manifest = bridge.read_json(docx.parent / 'manifest.json')
    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    try:
        with zipfile.ZipFile(docx) as archive:
            root = ET.fromstring(archive.read('word/document.xml'))
        paragraphs = []
        for paragraph in root.findall('.//w:body/w:p', ns):
            parts = []
            for node in paragraph.iter():
                if node.tag == '{%s}t' % ns['w']: parts.append(node.text or '')
                elif node.tag == '{%s}br' % ns['w']: parts.append('\n')
            paragraphs.append(''.join(parts))
    except (zipfile.BadZipFile, ET.ParseError, KeyError) as exc:
        raise ValueError('Word 文件无法读取，不能进入再次审阅') from exc
    # Exactly mirror the portable exporter transformation, preserving whitespace.
    expected = []
    for block in re.split(r'\n\s*\n', md.read_text(encoding='utf-8')):
        for line in block.splitlines() if block.startswith('#') else [block]:
            if not line.strip(): continue
            match = re.match(r'^(#{1,6})\s+(.*)', line)
            expected.append(re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', match[2] if match else line))
    if paragraphs != expected:
        raise ValueError('Word 与导出 Markdown 内容不一致，请重新导出')
    return {'report_id': report_id, 'export_id': export_id,
            'run_id': manifest['run_id'], 'manuscript_version_id': manifest.get('manuscript_version_id'),
            'docx_sha256': bridge.sha(docx), 'markdown_sha256': bridge.sha(md),
            'manuscript': '\n\n'.join(paragraphs), 'model_calls': 0,
            'scope': 'exported Word text; tables/images/formulas require visual review',
            'review_status': 'prepared_not_reviewed'}
