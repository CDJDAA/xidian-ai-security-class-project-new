import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Button } from '@/components/ui/button'
import ManuscriptExport from './ManuscriptExport'

type Chapter={chapter_id:string;draft_id:string;title:string;markdown:string;validation_errors:string[]}
type Issue={kind:string;chapters:string[];reason:string;quote?:string;quotes?:{chapter:string;text:string}[]}
type Run={id:string;status:string;message:string;stale:boolean;chapters:Chapter[];issues?:Issue[];terminology:string;outline:{title:string;purpose:string}[]}
const initial=[{title:'引言',purpose:'说明研究问题、研究边界与文章组织；避免提前展开机制和防御细节。'},{title:'攻击入口与传播机制',purpose:'基于证据梳理入口、跨智能体传播路径及成立条件。'},{title:'防御方法与局限',purpose:'分析现有防御的适用条件、证据范围与不足，避免跨研究指标直接比较。'},{title:'讨论与研究展望',purpose:'综合前文，提出有依据的研究问题；不重复已有分析，不声称已完成实验。'}]
const labels:Record<string,string>={duplicate:'章节重复',contradiction:'结论矛盾',terminology:'术语不一致',order:'论证顺序',cross_reference:'交叉引用'}

export default function ManuscriptOutline({reportId,onChapter}:{reportId:string;onChapter:(draft:{id:string;section:string;markdown:string;validation_errors:string[]})=>void}) {
  const [outline,setOutline]=useState(initial)
  const [terms,setTerms]=useState('提示注入：统一使用“提示注入”；多智能体系统：统一使用“多智能体系统”；笔记分析和二手来源必须明确标注。')
  const [selected,setSelected]=useState('')
  const path='/api/literature-reviews/reports/'+encodeURIComponent(reportId)+'/manuscript-outlines'
  async function request<T>(body?:object):Promise<T>{const r=await fetch(path,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:undefined);const data=await r.json();if(!r.ok)throw new Error(typeof data.detail==='string'?data.detail:'提纲任务失败');return data}
  const runs=useQuery({queryKey:['manuscriptOutlines',reportId],queryFn:()=>request<{runs:Run[]}>(),retry:false,refetchInterval:q=>q.state.data?.runs.some(r=>['running','queued'].includes(r.status))?2000:false})
  const start=useMutation({mutationFn:()=>request<Run>({model:'qwen3.7-flash',outline,terminology:terms}),onSuccess:r=>{setSelected(r.id);runs.refetch()}})
  const run=runs.data?.runs.find(r=>r.id===selected)||runs.data?.runs[0]
  const busy=runs.data?.runs.some(r=>['running','queued'].includes(r.status))
  return <details className="rounded border border-cyan-400/20 p-4 text-sm"><summary>按论文提纲生成多章与一致性检查</summary><div className="mt-3 space-y-3">
    <p className="text-xs text-zinc-400">按下列顺序逐章生成，每章读取前文章节。最后检查重复、矛盾、术语及交叉引用；共调用模型“章节数＋1”次，消耗token。完整输入上限55,000字符，超出时停止并保留已生成章节。</p>
    {outline.map((s,i)=><div key={i} className="space-y-2 rounded border border-white/10 p-3"><label className="block text-xs">CH{i+1} 标题<input aria-label={`章节${i+1}标题`} maxLength={160} value={s.title} disabled={start.isPending||busy} onChange={e=>setOutline(old=>old.map((s,j)=>j===i?{...s,title:e.target.value}:s))} className="ml-2 rounded bg-[#171717] p-2"/></label><label className="block text-xs">本章论证职责<textarea aria-label={`章节${i+1}职责`} maxLength={1500} value={s.purpose} disabled={start.isPending||busy} onChange={e=>setOutline(old=>old.map((s,j)=>j===i?{...s,purpose:e.target.value}:s))} className="block w-full rounded bg-[#171717] p-2"/></label><div className="flex gap-2"><Button size="sm" variant="outline" disabled={!i||busy} onClick={()=>setOutline(old=>{const a=[...old];[a[i-1],a[i]]=[a[i],a[i-1]];return a})}>上移</Button><Button size="sm" variant="outline" disabled={outline.length<=2||busy} onClick={()=>setOutline(old=>old.filter((_,j)=>j!==i))}>删除</Button></div></div>)}
    <Button variant="outline" disabled={outline.length>=8||busy} onClick={()=>setOutline(old=>[...old,{title:'新章节',purpose:''}])}>添加章节（最多8章）</Button>
    <label className="block text-xs">统一术语与写作约定<textarea className="block w-full rounded bg-[#171717] p-2" rows={3} maxLength={4000} value={terms} disabled={busy} onChange={e=>setTerms(e.target.value)}/></label>
    <Button disabled={busy||start.isPending||outline.some(s=>!s.title.trim()||!s.purpose.trim())} onClick={()=>start.mutate()}>{busy?'多章任务进行中…':'开始按提纲生成（消耗token）'}</Button>
    {(start.error||runs.error)&&<p role="alert" className="text-amber-300">{start.error?.message||runs.error?.message}</p>}
    {!!runs.data?.runs.length&&<select aria-label="提纲历史版本" className="block w-full bg-[#171717] p-2" value={run?.id||''} onChange={e=>setSelected(e.target.value)}>{runs.data.runs.map(r=><option key={r.id} value={r.id}>{r.id.slice(0,8)} · {r.status} · {r.chapters.length}章</option>)}</select>}
    {run&&<div className="space-y-3"><p role="status">{run.message}</p>{run.stale&&<p className="text-amber-300">来源版本已变化，此结果仅供历史参考。</p>}<details><summary>本次提纲与术语约定</summary><pre className="whitespace-pre-wrap text-xs">{run.outline.map((s,i)=>`CH${i+1} ${s.title}：${s.purpose}`).join('\n')}{'\n'+run.terminology}</pre></details>
      {run.chapters.map(c=><div key={c.chapter_id} className="rounded border border-white/10 p-3"><p>{c.chapter_id} · {c.title}</p><Button variant="outline" onClick={()=>onChapter({id:c.draft_id,section:c.title,markdown:c.markdown,validation_errors:c.validation_errors})}>打开本章核验与修订</Button><details><summary>章节正文</summary><pre className="whitespace-pre-wrap text-xs leading-6">{c.markdown}</pre></details></div>)}
      {run.status==='completed'&&<p className="text-xs text-zinc-400">一致性检查发现 {run.issues?.length||0} 项问题。未发现问题不代表学术核验通过。</p>}
      {run.issues?.map((issue,i)=><details key={i} className="rounded border border-amber-300/20 p-3"><summary>{labels[issue.kind]||issue.kind} · {issue.chapters.join(' / ')}</summary><p>{issue.reason}</p>{issue.quote&&<blockquote className="whitespace-pre-wrap">{issue.quote}</blockquote>}{issue.quotes?.map((q,j)=><blockquote key={j} className="mt-2 whitespace-pre-wrap text-xs">{q.chapter}：{q.text}</blockquote>)}</details>)}
      <ManuscriptExport key={run.id} reportId={reportId} runId={run.id} chapters={run.chapters} disabled={run.stale||['queued','running'].includes(run.status)}/>
    </div>}
  </div></details>
}
