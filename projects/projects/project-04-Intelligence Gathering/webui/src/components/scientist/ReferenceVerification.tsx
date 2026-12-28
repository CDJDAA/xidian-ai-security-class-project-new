import { useEffect } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Button } from '@/components/ui/button'

type Ref=Record<string,string>
type Row={source_id:string;status:string;notes:string[];suggested?:Ref;candidates?:Ref[];providers:{name?:string;url:string;status:string;fields?:{field:string;input:string;record:string;status:string}[]}[]}
type Trace={rows:{chapter:string;paragraph:number;citation:string;claim_row?:string;evidence:{id:string;source_id:string;kind:string;excerpt:string}[];originals:{source_id:string;doi:string;url:string;bibliographic_status:string}[];pdf_bindings:{file:string;pdf_page:number;quote:string;status:string;paper_identity:string}[];gaps:string[]}[];bibliography:Row[];scope:string}
const labels:Record<string,string>={metadata_matched:'多源书目字段匹配',needs_fix:'字段冲突需修正',check_suggested:'有差异需核对',single_source_or_incomplete:'单来源或字段不全',candidate_only:'仅检索候选',unverifiable:'暂无法核验',not_checked:'未核验'}
const safeUrl=(url:string)=>/^https?:\/\//i.test(url)?url:undefined

export default function ReferenceVerification({reportId,runId,draftIds,references,onReferences}:{reportId:string;runId:string;draftIds:string[];references:string;onReferences:(text:string)=>void}){
  const base='/api/literature-reviews/reports/'+encodeURIComponent(reportId)
  function parsed():Ref[]{const refs=JSON.parse(references);if(!Array.isArray(refs)||refs.length>200||!refs.length)throw new Error('请先填写1至200项参考文献JSON数组');return refs}
  async function post<T>(url:string,body:object):Promise<T>{const r=await fetch(base+url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});const value=await r.json();if(!r.ok)throw new Error(typeof value.detail==='string'?value.detail:'请求失败');return value}
  const verify=useMutation({mutationFn:async()=>{const refs=parsed();const rows:Row[]=[];for(let i=0;i<refs.length;i+=10){const result=await post<{rows:Row[]}>('/reference-verifications',{references:refs.slice(i,i+10)});rows.push(...result.rows)}return rows}})
  const trace=useMutation({mutationFn:()=>post<Trace>('/manuscript-outlines/'+encodeURIComponent(runId)+'/citation-trace',{draft_ids:draftIds,references:JSON.parse(references)})})
  const selection=JSON.stringify(draftIds)
  useEffect(()=>{verify.reset();trace.reset()},[references,selection]) // Results apply only to the submitted versions and metadata.
  const rows=verify.data||trace.data?.bibliography
  function apply(row:Row){if(!row.suggested)return;const fields=['title','authors','year','venue','volume','issue','pages','doi'];onReferences(JSON.stringify(parsed().map(r=>r.source_id!==row.source_id?r:{...r,...Object.fromEntries(fields.filter(k=>row.suggested![k]).map(k=>[k,row.suggested![k]]))}),null,2))}
  return <div className="space-y-3 rounded border border-white/10 p-3 text-xs">
    <div className="flex flex-wrap gap-2"><Button variant="outline" disabled={verify.isPending||trace.isPending} onClick={()=>verify.mutate()}>{verify.isPending?'正在分批核验书目…':'联网核验书目（不调用模型）'}</Button><Button variant="outline" disabled={verify.isPending||trace.isPending} onClick={()=>trace.mutate()}>{trace.isPending?'正在建立映射…':'查看引用到原文映射与已存核验'}</Button></div>
    <p className="text-zinc-400">联网核验将向Crossref/OpenAlex发送DOI或书目检索字段；每批最多10条。字段匹配不代表独立出版社核实、PDF身份一致或主张得到支持。修改元数据后需重新核验。</p>
    {(verify.error||trace.error)&&<p role="alert" className="text-amber-300">{verify.error?.message||trace.error?.message}；已完成批次仍保留，可查看已存核验。</p>}
    {rows?.map(row=><details key={row.source_id} className="rounded bg-[#171717] p-3"><summary>{row.source_id} · {labels[row.status]||row.status}</summary>{row.notes?.map((n,i)=><p key={i}>{n}</p>)}{row.providers.map((p,i)=><div key={i} className="mt-2"><a className="text-cyan-300 underline" target="_blank" rel="noreferrer" href={safeUrl(p.url)}>{p.name||'Crossref检索'} · {p.status}</a>{p.fields?.map(f=><p key={f.field}>{f.field} · {f.status}：录入 {f.input||'缺失'} → 记录 {f.record||'缺失'}</p>)}</div>)}{row.suggested&&<Button size="sm" variant="outline" onClick={()=>apply(row)}>人工确认后用该记录填入字段（需重新核验）</Button>}{row.candidates?.map((c,i)=><pre key={i} className="mt-2 whitespace-pre-wrap">候选 {i+1}：{JSON.stringify(c,null,2)}</pre>)}</details>)}
    {trace.data&&<><p>{trace.data.scope}</p>{trace.data.rows.map((row,i)=><details key={i} className="rounded bg-[#171717] p-3"><summary>{row.chapter} 第{row.paragraph}段 [{row.citation}] · 缺口 {row.gaps.length}</summary>{row.claim_row&&<p>{row.claim_row}</p>}{row.originals.map(o=><p key={o.source_id}>{o.source_id} · {labels[o.bibliographic_status]||o.bibliographic_status} · {o.doi?<a className="text-cyan-300 underline" href={'https://doi.org/'+encodeURIComponent(o.doi)} target="_blank" rel="noreferrer">{o.doi}</a>:safeUrl(o.url)?<a className="text-cyan-300 underline" href={o.url} target="_blank" rel="noreferrer">来源页面</a>:'缺少论文标识'}</p>)}{row.evidence.map(e=><details key={e.id}><summary>{e.id} → {e.source_id} · {e.kind}</summary><blockquote className="whitespace-pre-wrap">{e.excerpt}</blockquote></details>)}{row.pdf_bindings.map((p,j)=><div key={j} className="mt-2"><p>{p.file} · PDF物理页{p.pdf_page} · {p.status}</p><blockquote className="whitespace-pre-wrap">{p.quote}</blockquote><p>PDF与书目论文身份尚未核对</p></div>)}{row.gaps.map(g=><p key={g} className="text-amber-300">{g==='no_verified_pdf_page'?'缺少有效PDF页码绑定':g==='no_evidence_mapping'?'引用尚未映射到证据摘录':g}</p>)}</details>)}</>}
  </div>
}
