import { useEffect, useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Button } from '@/components/ui/button'

type Evidence = {id:string;quote:string;source:string;pdf_page:number|null;reason:string}
type Verification = {id:string;created_at:string;checks:{paragraph:string;verdict:string;reason:string;evidence:Evidence[]}[]}
const labels:Record<string,string>={supported:'支持',partial:'部分支持',unsupported:'证据不足',contradicted:'与证据冲突'}
type Decision={paragraph_index:number;action:string;reason:string;replacement:string}
type RevisedDraft={id:string;section:string;markdown:string;validation_errors:string[]}

export default function ChapterVerification({reportId,draftId,onSaved}:{reportId:string;draftId:string;onSaved:(draft:RevisedDraft)=>void}) {
  const [decisions,setDecisions]=useState<Decision[]>([])
  const path='/api/literature-reviews/reports/'+encodeURIComponent(reportId)+'/chapter-drafts/'+encodeURIComponent(draftId)
  async function request<T>(suffix:string,body?:object):Promise<T>{
    const response=await fetch(path+suffix,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:undefined)
    const value=await response.json()
    if(!response.ok)throw new Error(typeof value.detail==='string'?value.detail:'核验请求失败')
    return value
  }
  const history=useQuery({queryKey:['chapterVerification',reportId,draftId],queryFn:()=>request<{verifications:Verification[]}>('/verifications'),retry:false})
  const verify=useMutation({mutationFn:()=>request<Verification>('/verify',{report_id:reportId,model:'qwen3.7-flash'}),onSuccess:()=>history.refetch()})
  const current=history.data?.verifications[0]
  useEffect(()=>{setDecisions(current?.checks.map((_,i)=>({paragraph_index:i,action:'',reason:'',replacement:''}))||[])},[current?.id])
  const save=useMutation({mutationFn:()=>request<RevisedDraft>('/author-revision',{verification_id:current?.id,decisions}),onSuccess:onSaved})
  function update(index:number,patch:Partial<Decision>){setDecisions(old=>old.map((d,i)=>i===index?{...d,...patch}:d))}
  return <div className="space-y-3 rounded border border-white/10 p-3">
    <Button disabled={verify.isPending} onClick={()=>verify.mutate()}>{verify.isPending?'正在逐段核验…':'逐段证据语义核验（消耗token）'}</Button>
    <p className="text-xs text-zinc-400">核验限于冻结证据摘录和已登记PDF页码，不代表整篇原始论文已核实。新草稿需要重新核验。</p>
    {(verify.error||history.error||save.error)&&<p role="alert" className="text-xs text-amber-300">{verify.error?.message||history.error?.message||save.error?.message}</p>}
    {current&&<><p className="text-xs text-zinc-400">核验时间：{current.created_at} · 已保存 {history.data?.verifications.length} 次核验</p>{current.checks.map((check,i)=><details key={i} className="rounded bg-[#171717] p-3 text-xs leading-6">
      <summary>第 {i+1} 段 · {labels[check.verdict]||check.verdict}</summary>
      <blockquote className="mt-2 whitespace-pre-wrap text-zinc-200">{check.paragraph}</blockquote><p>{check.reason}</p>
      <div className="mt-3 space-y-2">
        <label className="block">作者处置<select aria-label={`第${i+1}段处置`} className="ml-2 rounded bg-[#202020] p-2" value={decisions[i]?.action||''} onChange={e=>update(i,{action:e.target.value,replacement:''})}><option value="">请选择</option><option value="adopt">采纳核验判定</option><option value="modify">修改段落</option><option value="reject">不采纳（保留原文）</option></select></label>
        <label className="block">处置理由（必填）<textarea aria-label={`第${i+1}段处置理由`} className="block w-full rounded bg-[#202020] p-2" maxLength={4000} value={decisions[i]?.reason||''} onChange={e=>update(i,{reason:e.target.value})}/></label>
        {(decisions[i]?.action==='modify'||(decisions[i]?.action==='adopt'&&check.verdict!=='supported'))&&<label className="block">修订后的完整段落（保留引用；证据缺失请标记[证据不足]）<Button variant="outline" size="sm" onClick={()=>update(i,{replacement:check.paragraph})}>载入原段落</Button><textarea aria-label={`第${i+1}段新正文`} rows={5} maxLength={50000} className="block w-full rounded bg-[#202020] p-2" value={decisions[i]?.replacement||''} onChange={e=>update(i,{replacement:e.target.value})}/></label>}
      </div>
      {check.evidence.map((e,j)=><div key={j} id={'verification-evidence-'+i+'-'+j} className="mt-2 border-l border-cyan-300/30 pl-3"><a className="text-cyan-300 underline" href={'#verification-evidence-'+i+'-'+j}>{e.id} · {e.source}{e.pdf_page?` · PDF物理页 ${e.pdf_page}`:' · 当前证据摘录'}</a><blockquote className="whitespace-pre-wrap">{e.quote}</blockquote><p>{e.reason}</p></div>)}
    </details>)}<Button disabled={verify.isPending||save.isPending||decisions.length!==current.checks.length||decisions.some((d,i)=>!d.action||!d.reason.trim()||((d.action==='modify'||(d.action==='adopt'&&current.checks[i].verdict!=='supported'))&&(!d.replacement.trim()||d.replacement.trim()===current.checks[i].paragraph.trim())))} onClick={()=>save.mutate()}>{save.isPending?'正在保存…':'保存独立修订版（需重新核验）'}</Button><p className="text-xs text-zinc-400">每条均须选择处置并填写理由。采纳问题判定需修改正文；不采纳保留原文。保存不调用模型，不代表问题已被证实解决。</p></>}
  </div>
}
