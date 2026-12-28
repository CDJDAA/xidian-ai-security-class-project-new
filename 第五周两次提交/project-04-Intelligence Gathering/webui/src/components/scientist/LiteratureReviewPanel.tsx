import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BookOpen, CheckCircle2, ChevronRight, CircleAlert, ClipboardCheck, FileText, FolderOpen, Loader2, RefreshCw } from 'lucide-react'
import { Button } from '@/components/ui/button'
import ChapterVerification from './ChapterVerification'
import ManuscriptOutline from './ManuscriptOutline'

type Issue = { id: string; concern: string; claim_quote: string; claim_pointer: string; evidence_pointer: string; resolution_test: string; blocking: boolean }
type ClaimCheck = { claim_id: string; verdict: string; evidence_source: string; evidence_quote: string; reason: string }
type Review = { claim_checks?: ClaimCheck[]; summary: string; strengths: string[]; major_concerns: Issue[]; minor_comments: Issue[]; revision_order: string[]; limitations: string[]; not_assessable: string[] }
type Result = { legacy?: boolean; id: string; path: string; review: Review; markdown: string; created_at: string; usage?: {status: string; requests?: number; provider_usage?: unknown[]}; duplicate_issue_groups?: string[][] }
type Quality = { open_research_issues?:string[]; disposition?: {rationale: Record<string,string>} | null; hashes: Record<string,string>; state: string; source_warnings: string[]; claim_count: number; checked_claim_count: number; confirmation_allowed: boolean; author_confirmed: boolean }
const qualityLabels: Record<string,string> = { source_attention: "来源告警待修正", pending_review: "待逐主张审核", incomplete_review: "缺少完整逐主张审核", revision_required: "审核意见待修订", pending_author_confirmation: "待作者确认", author_confirmed: "作者已确认" }
type Report = { revision_of?: string; is_latest_revision?: boolean; quality: Quality; id: string; title: string; created_at: string; report_path: string; evidence_path: string; cached_review: { id: string } | null }
type Preflight = {integrity_errors:string[]; packet_chars:number; packet_limit:number; numeric_checks:{line:number;values:string[];checklist:string[]}[]; pdf_verification: unknown; evidence_units:{id:string;source_id:string;kind:string;segments:{id:string;text:string}[]}[]; revision_plan:{mode:string;reason:string;changed_claim_ids:string[];changed_passages:string[]}}
type ResearchRecords = {bindings: {bindings:{claim_id:string;file:string;pdf_page:number;quote:string;scope:string;limitations:string;verification:string}[]} | null;issue_history:{problem_key:string;issue_id:string;category:string;state:string;reason:string;report_id:string}[]}
type Task = { id?: string; report_id?: string; status: string; message: string; log?: string; reused?: boolean; result?: Result }
type ChapterDraft = { id: string; section: string; markdown: string; created_at?: string; validation_errors: string[]; usage?: Record<string, number>; parent_id?:string; decisions?:{paragraph_index:number;action:string;reason:string;original:string;replacement:string|null}[] }

async function request<T>(path: string, body?: object): Promise<T> {
  const response = await fetch('/api/literature-reviews' + path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : undefined)
  const data = await response.json()
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : '请求失败，请检查本地服务')
  return data
}

const model = 'qwen3.7-flash'
const taskKey = 'literature-review-task'

export default function LiteratureReviewPanel({ initialReportId = '' }: { initialReportId?: string }) {
  const client = useQueryClient()
  const [selected, setSelected] = useState(initialReportId)
  useEffect(() => { if (initialReportId) setSelected(initialReportId) }, [initialReportId])
  const [taskId, setTaskId] = useState(() => localStorage.getItem(taskKey) || '')
  const [notice, setNotice] = useState('')
  const [revision, setRevision] = useState<string | null>(null)
  const [changeLog, setChangeLog] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const [disposition, setDisposition] = useState<Record<string,string>>({})
  const [localClaims,setLocalClaims]=useState('')
  const [bindingJson,setBindingJson]=useState('[]')
  const [issueId,setIssueId]=useState('')
  const [problemKey,setProblemKey]=useState('')
  const [category,setCategory]=useState('argument')
  const [issueState,setIssueState]=useState('open')
  const [issueReason,setIssueReason]=useState('')
  const [reopenQuote,setReopenQuote]=useState('')
  const [reopenSource,setReopenSource]=useState('')
  const [draftSection,setDraftSection]=useState('引言')
  const [draftFocus,setDraftFocus]=useState('')
  const [activeDraft,setActiveDraft]=useState<ChapterDraft|null>(null)
  useEffect(() => { setRevision(null); setChangeLog(''); setConfirmed(false); setActiveDraft(null) }, [selected])
  const [launched, setLaunched] = useState<Task | null>(null)
  const reports = useQuery({ queryKey: ['reviewReports'], queryFn: () => request<{ reports: Report[] }>('/reports'), retry: false })
  const list = reports.data?.reports || []
  const report = list.find(r => r.id === selected)
  useEffect(() => { setDisposition(report?.quality.disposition?.rationale || {}) }, [selected, report?.quality.disposition])
  const preflight = useQuery({queryKey:['reviewPreflight',selected],queryFn:()=>request<Preflight>('/reports/'+encodeURIComponent(selected)+'/preflight'),enabled:!!selected,retry:false})
  const records=useQuery({queryKey:['researchRecords',selected],queryFn:()=>request<ResearchRecords>('/reports/'+encodeURIComponent(selected)+'/research-quality'),enabled:!!selected,retry:false})
  useEffect(()=>{setBindingJson(JSON.stringify(records.data?.bindings?.bindings || [],null,2));setIssueId('');setProblemKey('');setIssueReason('');setReopenQuote('');setReopenSource('');setLocalClaims('')},[selected,records.data])
  const identity = useQuery({queryKey:['serviceIdentity'],queryFn:async()=>{const r=await fetch('/api/workflow/identity');if(!r.ok)throw new Error('当前服务不支持版本识别，请检查是否仍连接旧进程');return r.json() as Promise<{revision:string;pid:number;root:string;restart_required:boolean}>},retry:false})
  useEffect(() => { if (!selected && list.length) setSelected(list[0].id) }, [list, selected])
  const result = useQuery({ queryKey: ['literatureResult', selected], queryFn: () => request<{ result: Result | null }>('/reports/' + encodeURIComponent(selected) + '/result'), enabled: !!selected, retry: false })
  const chapterDrafts = useQuery({ queryKey: ['chapterDrafts', selected], queryFn: () => request<{ drafts: ChapterDraft[] }>('/reports/' + encodeURIComponent(selected) + '/chapter-drafts'), enabled: !!selected, retry: false })
  const task = useQuery({ queryKey: ['literatureTask', taskId], queryFn: () => request<Task>('/tasks/' + taskId), enabled: !!taskId, retry: false,
    refetchInterval: query => ['queued', 'running'].includes(query.state.data?.status || '') ? 2000 : false })
  useEffect(() => {
    if (task.data?.status === 'completed') {
      client.invalidateQueries({ queryKey: ['reviewReports'] })
      client.invalidateQueries({ queryKey: ['literatureResult'] })
    }
  }, [task.data?.status, client])
  const current = task.data?.report_id === selected ? task.data : launched?.report_id === selected ? launched : null
  const busy = ['queued', 'running'].includes(current?.status || '')
  const displayed = result.data?.result
  const cached = displayed?.legacy ? null : displayed
  const review = displayed?.review
  const start = useMutation({ mutationFn: () => request<Task>('/start', { report_id: selected, model }),
    onSuccess: data => {
      setLaunched({ ...data, report_id: selected }); setNotice(data.message)
      if (data.id) { setTaskId(data.id); localStorage.setItem(taskKey, data.id) }
      client.invalidateQueries({ queryKey: ['literatureResult', selected] })
    }, onError: (error: Error) => setNotice(error.message) })
  const saveRevision = useMutation({ mutationFn: () => request<{ report_id: string; message: string }>('/reports/' + encodeURIComponent(selected) + '/revision', { markdown: revision, change_log: changeLog }), onSuccess: data => { setNotice(data.message); setSelected(data.report_id); reports.refetch(); client.invalidateQueries({ queryKey: ['workflowOverview'] }) }, onError: (error: Error) => setNotice(error.message) })
  const confirmAuthor = useMutation({ mutationFn: () => request('/reports/' + encodeURIComponent(selected) + '/confirm', { model, confirmed, expected_hashes: report?.quality.hashes }), onSuccess: () => { setNotice('已记录作者对当前版本的确认'); setConfirmed(false); reports.refetch(); client.invalidateQueries({ queryKey: ['workflowOverview'] }) }, onError: (error: Error) => setNotice(error.message) })
  const recordDisposition = useMutation({ mutationFn: () => request('/reports/' + encodeURIComponent(selected) + '/review-disposition', { model, issue_ids: [...(review?.major_concerns || []), ...(review?.minor_comments || [])].map(x => x.id), rationale: disposition }), onSuccess: () => { setNotice('已保存逐条意见处置记录；尚待作者检查与确认'); reports.refetch(); client.invalidateQueries({ queryKey: ['workflowOverview'] }) }, onError: (error: Error) => setNotice(error.message) })
  const saveBindings=useMutation({mutationFn:()=>request('/reports/'+encodeURIComponent(selected)+'/source-bindings',{bindings:JSON.parse(bindingJson)}),onSuccess:()=>{setNotice('已核对PDF哈希及指定页逐字引文；语义支持仍需审核');records.refetch();reports.refetch()},onError:(e:Error)=>setNotice(e.message)})
  const saveIssue=useMutation({mutationFn:()=>request('/reports/'+encodeURIComponent(selected)+'/issue-history',{model,event:{issue_id:issueId,problem_key:problemKey,category,state:issueState,reason:issueReason,new_evidence_quote:reopenQuote,new_evidence_source:reopenSource}}),onSuccess:()=>{setNotice('已保存问题历史；不替代审核处置或作者确认');records.refetch();reports.refetch()},onError:(e:Error)=>setNotice(e.message)})
  const startLocal=useMutation({mutationFn:()=>request<Task>('/local/start',{report_id:selected,model,claim_ids:localClaims.split(/[,，\s]+/).filter(Boolean)}),onSuccess:data=>{setLaunched(data);setNotice(data.message);if(data.id){setTaskId(data.id);localStorage.setItem(taskKey,data.id)}},onError:(e:Error)=>setNotice(e.message)})
  const generateChapter = useMutation({mutationFn:()=>request<ChapterDraft>('/reports/'+encodeURIComponent(selected)+'/chapter-drafts',{model,section:draftSection,focus:draftFocus}),onSuccess:data=>{setActiveDraft(data);setNotice('章节初稿已保存为独立版本');chapterDrafts.refetch()},onError:(e:Error)=>setNotice(e.message)})
  async function editRevision() {
    try { const data = await request<{ markdown: string }>('/reports/' + encodeURIComponent(selected) + '/document'); setRevision(data.markdown) }
    catch (error) { setNotice((error as Error).message) }
  }
  async function open(kind: string) {
    try { await request('/open/' + kind, { report_id: selected, model }); setNotice('已打开本地目录') }
    catch (error) { setNotice((error as Error).message) }
  }
  return <section className="rounded-xl border border-white/[0.08] bg-[#202020] overflow-hidden">
    <div className="p-5 border-b border-white/[0.06] flex flex-wrap justify-between gap-3 items-start">
      <div><div className="flex items-center gap-2"><ClipboardCheck className="w-5 h-5 text-cyan-300" /><h2 className="font-medium">文献写作审核</h2><span className="rounded-full bg-cyan-400/10 text-cyan-200 text-xs px-2 py-1">AI-Scientist-v2</span></div>
        <p className="text-sm text-zinc-400 mt-2">读取 AI-Researcher 报告与对应证据，审阅论证、来源和表达，完成后自动保存。</p></div>
      <Button size="sm" variant="outline" disabled={reports.isFetching} onClick={() => { reports.refetch(); result.refetch() }}><RefreshCw className={reports.isFetching ? 'animate-spin' : ''} />刷新</Button>
    </div>
    <div className="p-5 space-y-5">
      <p className="text-xs text-zinc-400">{identity.error ? identity.error.message : identity.data ? `服务版本 ${identity.data.revision} · PID ${identity.data.pid} · ${identity.data.restart_required ? '代码已更新，需要重启服务' : '运行代码与磁盘一致'}` : '正在识别服务版本…'}</p>
      <div className="flex flex-wrap gap-2 items-center text-xs text-zinc-400"><span>Obsidian 成果</span><ChevronRight className="w-3 h-3" /><span>选择报告</span><ChevronRight className="w-3 h-3" /><span>自动关联证据</span><ChevronRight className="w-3 h-3" /><span>审核与归档</span></div>
      {reports.error && <p role="alert" className="text-amber-300">{reports.error.message}</p>}
      <div className="grid md:grid-cols-[1.5fr_1fr] gap-4">
        <div><label htmlFor="review-report" className="block text-sm mb-2 text-zinc-300">待审报告</label>
          <select id="review-report" value={selected} disabled={busy || start.isPending} onChange={e => { setSelected(e.target.value); setNotice(''); setLaunched(null) }} className="w-full rounded-lg border border-white/10 bg-[#171717] p-3 text-sm text-zinc-200 focus:outline-none focus:border-cyan-400/50">
            {!list.length && <option value="">{reports.isLoading ? '正在读取报告…' : '暂无报告，请先在 AI-Researcher 生成文献综合'}</option>}
            {list.map(r => <option key={r.id} value={r.id}>{r.is_latest_revision ? '[当前分支末版] ' : '[历史版本] '}{r.created_at?.replace('T', ' ').slice(0, 19)} · {r.title.split('\n')[0].slice(0, 46)}{r.cached_review ? ' · 已有审核' : ''}</option>)}
          </select></div>
        <div className="rounded-lg bg-[#171717] border border-white/[0.06] px-4 py-3"><div className="text-xs text-zinc-500">审核模型</div><div className="mt-1 text-sm text-zinc-200">{model}</div><p className="mt-1 text-xs text-zinc-500">只运行文献审核，不启动实验或 Docker。</p></div>
      </div>
      {report && <div className="rounded-lg border border-white/[0.06] bg-[#171717] p-4 space-y-3 text-xs">
        <p>版本：{report.id} · 父版本：{report.revision_of || '初始版本'}</p>
        <div><span className="text-zinc-500">报告</span><p className="mt-1 text-zinc-300 break-all">{report.report_path}</p></div>
        <div><span className="text-zinc-500">已自动关联的证据摘录</span><p className="mt-1 text-zinc-300 break-all">{report.evidence_path}</p></div>
      </div>}
      {report && <div className="space-y-3 border border-cyan-400/20 rounded-lg p-4">
        <h3 className="flex items-center gap-2 text-sm text-zinc-200"><FileText className="h-4 w-4 text-cyan-300" />带引用和证据标记的章节初稿</h3>
        <p className="text-xs text-zinc-400">只依据当前报告和关联证据生成；输入上限 55,000 字符。每次生成单独存档，不覆盖报告。标记格式检查不代表来源语义已核实。</p>
        <div className="grid gap-3 md:grid-cols-[1fr_2fr]">
          <label className="text-xs text-zinc-400">章节名称<input className="mt-1 block w-full rounded bg-[#171717] p-2 text-sm text-zinc-200" maxLength={160} value={draftSection} onChange={e=>setDraftSection(e.target.value)}/></label>
          <label className="text-xs text-zinc-400">章节重点<textarea className="mt-1 block w-full rounded bg-[#171717] p-2 text-sm text-zinc-200" rows={2} maxLength={2000} placeholder="可选：希望本节回答的问题或论证重点" value={draftFocus} onChange={e=>setDraftFocus(e.target.value)}/></label>
        </div>
        <div className="flex flex-wrap items-center gap-3"><Button disabled={!selected || !draftSection.trim() || generateChapter.isPending || busy} onClick={()=>generateChapter.mutate()}>{generateChapter.isPending ? <Loader2 className="animate-spin"/> : <FileText/>}{generateChapter.isPending ? '正在生成章节…' : '生成并保存章节初稿'}</Button><span className="text-xs text-zinc-500">调用 {model}，将消耗模型 token。</span></div>
        {chapterDrafts.data?.drafts?.length ? <label className="block text-xs text-zinc-400">已保存初稿<select className="mt-1 block w-full rounded bg-[#171717] p-2 text-sm text-zinc-200" value={activeDraft?.id || ''} onChange={e=>setActiveDraft(chapterDrafts.data?.drafts.find(d=>d.id===e.target.value) || null)}><option value="">选择已保存版本</option>{chapterDrafts.data.drafts.map(d=><option key={d.id} value={d.id}>{d.created_at?.replace('T',' ').slice(0,19)} · {d.section}</option>)}</select></label> : null}
        {activeDraft && <div className="space-y-2"><p className="text-xs text-zinc-500">草稿 {activeDraft.id} · {activeDraft.section}</p>{!!activeDraft.validation_errors?.length && <div role="alert" className="rounded border border-amber-400/30 p-3 text-xs text-amber-200"><p>引用格式检查发现待修订项：</p>{activeDraft.validation_errors.map((error,i)=><p key={i} className="mt-1">{error}</p>)}</div>}{!activeDraft.validation_errors?.length && <p className="text-xs text-emerald-300">引用编号与段落标记格式检查通过；仍需人工核实每条引用是否真正支持对应表述。</p>}<pre className="max-h-[32rem] overflow-auto whitespace-pre-wrap rounded bg-[#171717] p-4 text-sm leading-7 text-zinc-200">{activeDraft.markdown}</pre></div>}
      </div>}
      {selected && <ManuscriptOutline key={selected} reportId={selected} onChapter={draft=>{setActiveDraft(draft);chapterDrafts.refetch();setNotice('已打开提纲任务中的章节，可在下方逐段核验并修订')}}/>}
      {activeDraft?.parent_id && <details className="text-xs text-zinc-400"><summary>作者修订记录 · 父版本 {activeDraft.parent_id}</summary>{activeDraft.decisions?.map(d=><div key={d.paragraph_index} className="mt-2 rounded border border-white/10 p-3"><p>第 {d.paragraph_index+1} 段 · {({adopt:'采纳',modify:'修改',reject:'不采纳'} as Record<string,string>)[d.action]}</p><p>理由：{d.reason}</p><blockquote className="whitespace-pre-wrap">原文：{d.original}</blockquote>{d.replacement&&<blockquote className="whitespace-pre-wrap">修订：{d.replacement}</blockquote>}</div>)}</details>}
      {activeDraft && <ChapterVerification key={selected+activeDraft.id} reportId={selected} draftId={activeDraft.id} onSaved={draft=>{setActiveDraft(draft);chapterDrafts.refetch();setNotice('作者逐条处置已保存为独立修订版；原稿保留，新版本需重新核验')}}/>}
      {preflight.error && <p role="alert" className="text-amber-300">{preflight.error.message}</p>}
      {records.error && <p role="alert" className="text-amber-300">{records.error.message}</p>}
      <details className="rounded-lg border border-white/10 p-4 text-xs"><summary>原文级证据绑定与跨轮问题记录</summary><div className="mt-3 space-y-3">
        <p>绑定只核对PDF哈希、物理页和连续引文，不等于整项主张已经证实。</p>
        {records.data?.bindings?.bindings.map((b,i)=><details key={i}><summary>{b.claim_id} · {b.file} · 第{b.pdf_page}页</summary><blockquote className="whitespace-pre-wrap">{b.quote}</blockquote><p>核查范围：{b.scope}</p><p>限制：{b.limitations}</p></details>)}
        <label className="block">绑定数据（JSON数组）<textarea aria-label="原文绑定JSON" className="block w-full bg-[#171717] p-2" rows={5} value={bindingJson} onChange={e=>setBindingJson(e.target.value)}/></label>
        <p>每项字段：claim_id、file（相对于vault）、sha256、pdf_page、quote、version、locator、scope、limitations。版本未知时明确填“未核验”，不要推测。</p>
        <Button disabled={saveBindings.isPending || busy} onClick={()=>saveBindings.mutate()}>校验并保存原文绑定</Button>
        <h4>跨轮问题历史</h4>{records.data?.issue_history.map((x,i)=><p key={i}>{x.problem_key} · {x.category} · {x.state} · {x.report_id} · {x.reason}</p>)}
        <input aria-label="当前审核意见编号" className="bg-[#171717] p-2" placeholder="当前意见编号，如 R1-M1" value={issueId} onChange={e=>setIssueId(e.target.value)}/>
        <input aria-label="稳定问题编号" className="bg-[#171717] p-2" placeholder="跨轮稳定编号，如 metric-comparison" value={problemKey} onChange={e=>setProblemKey(e.target.value)}/>
        <select aria-label="问题分类" value={category} onChange={e=>setCategory(e.target.value)} className="bg-[#171717] p-2"><option value="fact">事实错误</option><option value="argument">论证缺口</option><option value="style">表达偏好</option></select>
        <select aria-label="问题状态" value={issueState} onChange={e=>setIssueState(e.target.value)} className="bg-[#171717] p-2"><option value="open">待处理</option><option value="resolved">已解决</option><option value="not_adopted">不采纳</option><option value="reopened">新证据重新打开</option></select>
        <textarea aria-label="问题处理理由" className="block w-full bg-[#171717] p-2" placeholder="处理理由" value={issueReason} onChange={e=>setIssueReason(e.target.value)}/>
        {issueState==='reopened' && <><textarea aria-label="重新打开的新证据" className="block w-full bg-[#171717] p-2" placeholder="当前冻结材料中的新证据连续引文" value={reopenQuote} onChange={e=>setReopenQuote(e.target.value)}/><input aria-label="新证据来源" className="w-full bg-[#171717] p-2" value={reopenSource} onChange={e=>setReopenSource(e.target.value)}/></>}
        <Button disabled={!cached || !issueId || !problemKey || !issueReason.trim() || saveIssue.isPending} onClick={()=>saveIssue.mutate()}>保存问题事件</Button>
      </div></details>
      {preflight.data && <details className="rounded-lg border border-white/10 p-4 text-xs text-zinc-300"><summary>证据与修订预检（不调用模型）</summary><div className="mt-3 space-y-3">
        <p>输入正文与证据 {preflight.data.packet_chars} 字符 / 审核包上限 {preflight.data.packet_limit}（另含封装文字）</p>
        <p>完整性：{preflight.data.integrity_errors.length ? preflight.data.integrity_errors.join('；') : '登记的交付文件哈希一致'}</p>
        <p>差异预检：{preflight.data.revision_plan.reason}。此结果不替代新版审核。</p>
        <p>变化主张：{preflight.data.revision_plan.changed_claim_ids.join('、') || '无／无父版本'}</p>
        <pre className="max-h-48 overflow-auto whitespace-pre-wrap">{preflight.data.revision_plan.changed_passages.join('\n')}</pre>
        <p>原文定位附件：{preflight.data.pdf_verification ? '已附局部PDF核查记录，具体事实仍须对照原文' : '未附核查记录，不能推定原文已核验'}</p>
        <details><summary>数值待核清单（非自动事实认证）· {preflight.data.numeric_checks.length} 行</summary>{preflight.data.numeric_checks.map(x=><p key={x.line} className="mt-2">第{x.line}行 · {x.values.join('、')} · 需核对：{x.checklist.join('、')}</p>)}</details>
        <details><summary>冻结证据分段定位</summary>{preflight.data.evidence_units.map(u=><details key={u.id} className="mt-2"><summary>{u.id} · {u.source_id} · {u.kind} · 摘录层级</summary>{u.segments.map(s=><p className="mt-2 whitespace-pre-wrap" key={s.id}>{s.id}：{s.text}</p>)}</details>)}</details>
      </div></details>}
      {report && <div role="status" className="rounded-lg border border-amber-400/30 p-4 text-sm text-amber-200"><p>{qualityLabels[report.quality.state] || report.quality.state} · 主张覆盖 {report.quality.checked_claim_count}/{report.quality.claim_count}</p><p className="mt-2 text-xs">已有审核只表示处理完成，不能替代证据核实或作者确认。</p>{report.quality.source_warnings.map((warning, index) => <p key={index} className="mt-2 text-xs">{warning}</p>)}</div>}
      {!!report?.quality.open_research_issues?.length && <p className="text-xs text-amber-200">尚未关闭的事实／论证问题：{report.quality.open_research_issues.join('、')}</p>}
      <div className="flex flex-wrap gap-3 items-center">
        <Button onClick={() => start.mutate()} disabled={!selected || start.isPending || busy || result.isFetching}>{busy || start.isPending ? <Loader2 className="animate-spin" /> : cached ? <CheckCircle2 /> : <ClipboardCheck />}{busy ? '审核进行中' : cached ? '复用已有审核' : report?.quality.state === 'source_attention' ? '诊断审核（仍需修正告警）' : '开始逐主张审核'}</Button>
        <Button variant="outline" disabled={!selected} onClick={() => open('report')}><FolderOpen />报告目录</Button>
        {displayed && <Button variant="outline" onClick={() => open('review')}><FolderOpen />审核目录</Button>}
        <span className={`text-xs ${cached ? 'text-emerald-300' : 'text-zinc-400'}`}>{cached ? '匹配到已有结果，本次无需调用模型' : '首次审核将调用模型并消耗 token；相同版本优先复用'}</span>
      </div>
      <div className="rounded-lg border border-white/10 p-4 text-xs space-y-2"><p>局部模型复审：仅检查指定主张、关联证据与相邻上下文；独立保存，不计入整篇确认。</p><input aria-label="局部复审主张" className="bg-[#171717] p-2" placeholder="C1,C2" value={localClaims} onChange={e=>setLocalClaims(e.target.value)}/><Button disabled={!selected || !localClaims.trim() || busy || startLocal.isPending} onClick={()=>startLocal.mutate()}>启动局部复审（消耗token）</Button></div>
      {current?.status==='completed' && 'local_review' in current && <details className="border border-white/10 p-3 text-xs"><summary>局部复审结果（不计入整篇确认）</summary><pre className="whitespace-pre-wrap">{JSON.stringify(current.local_review,null,2)}</pre></details>}
      {displayed?.legacy && <p className="text-sm text-amber-200">以下是历史审核意见，未满足新版逐主张审核要求，保留供修订参考。</p>}
      {report && <div className="space-y-3 border border-white/10 rounded-lg p-4"><Button variant="outline" disabled={busy || saveRevision.isPending} onClick={editRevision}>编辑并保存独立修订版</Button>
        {revision !== null && <><label className="block text-xs text-zinc-400">修订正文（Markdown）<textarea className="block mt-2 w-full rounded bg-[#171717] p-3 text-sm" rows={14} value={revision} onChange={e => setRevision(e.target.value)} /></label><label className="block text-xs text-zinc-400">修改说明与对应问题编号<textarea className="block mt-2 w-full rounded bg-[#171717] p-3 text-sm" rows={3} maxLength={12000} value={changeLog} onChange={e => setChangeLog(e.target.value)} /></label><Button disabled={saveRevision.isPending || !revision.trim() || !changeLog.trim()} onClick={() => saveRevision.mutate()}>保存新版本（需重新审核）</Button></>}
        <label className="flex gap-2 text-xs text-zinc-400"><input type="checkbox" checked={confirmed} disabled={!report.quality.confirmation_allowed || report.quality.author_confirmed} onChange={e => setConfirmed(e.target.checked)} />我已逐条检查当前报告、证据与审核，确认修订事项已处理。此确认不代表原始PDF已核验。</label><Button disabled={!confirmed || !report.quality.confirmation_allowed || confirmAuthor.isPending || report.quality.author_confirmed} onClick={() => confirmAuthor.mutate()}>记录作者确认</Button>
      </div>}
      <div aria-live="polite">{(notice || current?.message) && <p className="rounded-lg border border-cyan-400/20 bg-cyan-400/5 p-3 text-sm text-cyan-100">{notice || current?.message}</p>}</div>
      {(task.error || result.error) && <p className="text-amber-300 text-sm">{task.error?.message || result.error?.message}</p>}
      {current?.log && <details className="rounded-lg border border-white/10 p-3 text-xs text-zinc-400"><summary className="cursor-pointer">运行日志</summary><pre className="mt-3 max-h-52 overflow-auto whitespace-pre-wrap">{current.log}</pre></details>}
      {review && <div className="space-y-4 pt-4 border-t border-white/[0.08]">
        <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="flex gap-2 items-center text-sm font-medium"><BookOpen className="w-4 h-4 text-cyan-300" />审核结果</h3><span className="text-xs text-amber-200">{displayed?.legacy ? '历史审核 · 不计入新版验收' : report?.quality.author_confirmed ? '作者已确认当前版本' : '待修订／作者检查 · 不代表学术审核通过'}</span></div>
        <p className="text-sm leading-7 text-zinc-300">{review.summary}</p>
        <p className="text-xs text-zinc-400">调用记录：{displayed?.usage?.status === 'recorded' ? `${displayed.usage.requests ?? '?'} 次请求，服务商token数据已保存` : '历史结果或当前路径无可用token记录'}；费用以服务商账单为准。</p>
        {!!displayed?.duplicate_issue_groups?.length && <p className="text-xs text-amber-200">重复意见定位：{displayed.duplicate_issue_groups.map(g=>g.join(' / ')).join('；')}。处置仍须覆盖全部编号。</p>}
        <div className="grid grid-cols-3 gap-3">{[['主要问题', review.major_concerns.length], ['局部修改', review.minor_comments.length], ['无法核验', review.not_assessable.length]].map(([label, count]) => <div key={label} className="rounded-lg border border-white/[0.06] bg-[#171717] p-3"><p className="text-xs text-zinc-500">{label}</p><p className="text-xl mt-1 text-zinc-200">{count}</p></div>)}</div>
        {[...review.major_concerns, ...review.minor_comments].map(issue => <details key={issue.id} className="rounded-lg bg-[#171717] border border-white/[0.07] p-4"><summary className="cursor-pointer text-sm leading-6 text-zinc-200"><span className="text-cyan-300 mr-2">{issue.id}</span>{issue.concern}</summary><div className="mt-3 space-y-3 text-xs leading-6 text-zinc-400"><p className="border-l-2 border-cyan-300/30 pl-3 text-zinc-300">{issue.claim_quote}</p><p>文稿位置：{issue.claim_pointer}</p><p>证据位置：{issue.evidence_pointer}</p><p className="text-emerald-200">修订标准：{issue.resolution_test}</p></div></details>)}
        {([...review.major_concerns,...review.minor_comments].length>0) && <div className="space-y-3 rounded-lg border border-amber-400/20 p-4"><h4 className="text-sm text-zinc-200">逐条处置模型意见</h4>{[...review.major_concerns,...review.minor_comments].map(issue=><label key={issue.id} className="block text-xs text-zinc-400">{issue.id} · {issue.concern}<textarea className="mt-2 block w-full rounded bg-[#171717] p-2 text-sm" rows={2} placeholder="记录采纳或不采纳的理由，并注明修改位置" value={disposition[issue.id] || ''} onChange={e=>setDisposition(old=>({...old,[issue.id]:e.target.value}))}/></label>)}<Button disabled={recordDisposition.isPending || [...review.major_concerns,...review.minor_comments].some(x=>!(disposition[x.id]||'').trim())} onClick={()=>recordDisposition.mutate()}>保存逐条处置记录</Button><p className="text-xs text-zinc-500">此记录是辅助复核过程，不是作者确认。</p></div>}
        <div className="rounded-lg bg-[#171717] border border-white/[0.06] p-4"><h4 className="text-sm text-zinc-300 mb-2">建议修订顺序</h4><ol className="list-decimal pl-5 text-sm leading-7 text-zinc-400">{review.revision_order.map((text, i) => <li key={i}>{text}</li>)}</ol></div>
        <details className="text-xs text-zinc-400"><summary className="cursor-pointer flex gap-2 items-center"><CircleAlert className="w-4 h-4" />无法核验与审阅边界</summary><ul className="mt-2 list-disc pl-5 leading-7">{[...review.not_assessable, ...review.limitations].map((text, i) => <li key={i}>{text}</li>)}</ul></details>
        {review.claim_checks && <div className="space-y-2"><h4 className="text-sm text-zinc-300">逐主张核对（仅限当前摘录）</h4>{review.claim_checks.map(check => <details key={check.claim_id} className="rounded border border-white/10 p-3 text-xs text-zinc-400"><summary>{check.claim_id} · {check.verdict}</summary><p className="mt-2">{check.reason}</p><p className="mt-2 break-all">{check.evidence_source}</p><blockquote className="mt-2 whitespace-pre-wrap">{check.evidence_quote}</blockquote></details>)}</div>}
        <p className="text-xs text-zinc-500 break-all">保存位置：{displayed?.path}</p>
      </div>}
    </div>
  </section>
}
