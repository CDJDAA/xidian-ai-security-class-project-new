import { useEffect, useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { FlaskConical, RefreshCw } from 'lucide-react'
import { Button } from '@/components/ui/button'

type Claim = { claim_id: string; claim: string; conditions: string; evidence_ids: string[]; reviewer: string }
type Source = { report_id: string; source_count: number; claim_count: number; claims: Claim[]; evidence: { id: string; source_id: string; pdf_page: number; pdf_path: string; excerpt: string }[] }
type Candidate = { question: string; evidence_claim_ids: string[]; local_gap: string; hypothesis: string; proposed_contribution: string; feasibility: string; refutation_condition: string; search_queries: string[]; comparisons: { claim_id: string; proposed_difference: string }[]; novelty_status: 'pending_external_search' }
type Metric = { name: string; definition: string; direction: 'higher' | 'lower' | 'descriptive'; unit: string; scoring_validation: string }
type Cell = { stage: 'pilot' | 'main' | 'ablation' | 'robustness'; conditions: string; comparator: string; metric_names: string[]; sample_unit: string; repetitions: number }
type Plan = { objective: string; hypothesis: string; proposed_method: string; baselines: string[]; independent_variables: string[]; controlled_variables: string[]; data_and_access: string[]; split_and_leakage: string; metrics: Metric[]; experiment_matrix: Cell[]; support_criterion: string; refute_criterion: string; pilot: string; full_evaluation: string; failure_handling: string; budget: { estimated_model_calls: number | null; estimated_cost_usd: number | null; estimated_hours: number | null; estimate_basis: string }; risks: string[]; limitations: string[]; unresolved: string[] }
type Run = { id: string; report_id: string; kind: 'questions' | 'plan'; status: string; created_at: string; stale: boolean; topic: string; resources: string; model: string | null; parent_id?: string; revision_reason?: string; planning_warnings?: string[]; path: string; message?: string; error?: string; data?: { candidates: Candidate[] } | Plan; markdown?: string }
type Hit = { arxiv_id: string; title: string; url: string; summary: string; published: string }
type Search = { id: string; candidate_id: string; query: string; searched_at: string; status: string; results: Hit[]; error?: string }
type Assessment = { id: string; candidate_id: string; comparison: string; related_ids: string[]; created_at: string }

const input = 'block w-full rounded-lg border border-white/10 bg-[#171717] p-3 text-sm text-zinc-200 focus:border-cyan-400/60 outline-none disabled:opacity-50'
const panel = 'rounded-xl border border-white/[0.08] bg-[#202020] p-5 space-y-4'
const status: Record<string, string> = { queued: '排队中', running: '生成中', completed: '草稿已保存', failed: '生成失败' }

async function request<T>(path: string, body?: object): Promise<T> {
  const r = await fetch('/api/research-planning/' + path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : undefined)
  const data = await r.json()
  if (!r.ok) throw new Error(typeof data.detail === 'string' ? data.detail : '请求未通过校验，请检查输入')
  return data
}

function ErrorText({ error }: { error: Error | null }) {
  return error ? <p role="alert" className="text-sm text-amber-300 whitespace-pre-wrap">{error.message}</p> : null
}

function NoveltySearch({ runId, candidate, candidateId, disabled }: { runId: string; candidate: Candidate; candidateId: string; disabled: boolean }) {
  const [query, setQuery] = useState(candidate.search_queries[0])
  const [selected, setSelected] = useState('')
  const [related, setRelated] = useState<string[]>([])
  const [comparison, setComparison] = useState('')
  const history = useQuery({ queryKey: ['proposalSearches', runId], queryFn: () => request<{ searches: Search[]; assessments: Assessment[] }>(`runs/${runId}/searches`) })
  const search = useMutation({ mutationFn: () => request<Search>(`runs/${runId}/searches`, { candidate_id: candidateId, query }), onSuccess: r => { setSelected(r.id); setRelated([]); history.refetch() } })
  const assess = useMutation({ mutationFn: () => request(`runs/${runId}/assessments`, { candidate_id: candidateId, search_id: selected, related_ids: related, comparison }), onSuccess: () => { setComparison(''); history.refetch() } })
  const records = history.data?.searches.filter(s => s.candidate_id === candidateId) || []
  const record = records.find(s => s.id === selected)
  return <details className="rounded-lg border border-white/10 p-4"><summary className="cursor-pointer">补充检索与创新性核查记录</summary><div className="mt-4 space-y-3">
    <p className="text-xs text-zinc-400 leading-6">先比较已有工作，再提出拟议差异。下方仅检索 arXiv 元数据，每次最多10篇；未检出不等于没有相关研究。相关论文仍需阅读全文，并补充其他来源检索。</p>
    <div className="flex flex-wrap gap-2">{candidate.search_queries.map(q => <button type="button" key={q} onClick={() => setQuery(q)} className="text-xs text-cyan-300 rounded border border-cyan-400/20 p-2">{q}</button>)}</div>
    <label className="block text-xs text-zinc-400">检索式<input aria-label="创新性核查检索式" className={input + ' mt-2'} value={query} maxLength={200} onChange={e => setQuery(e.target.value)} /></label>
    <Button variant="outline" disabled={disabled || search.isPending || query.trim().length < 2} onClick={() => search.mutate()}>{search.isPending ? '检索中…' : '检索 arXiv 并保存记录'}</Button>
    <ErrorText error={search.error || history.error || assess.error} />
    {records.length > 0 && <select aria-label="创新性检索历史" className={input} value={selected} onChange={e => { setSelected(e.target.value); setRelated([]) }}><option value="">选择检索记录</option>{records.map(s => <option key={s.id} value={s.id}>{new Date(s.searched_at).toLocaleString()} · {s.query} · {s.status === 'completed' ? `${s.results.length}篇` : '失败'}</option>)}</select>}
    {record && <div className="space-y-3">{record.error && <p className="text-amber-300 text-sm">{record.error}</p>}{record.results.map(hit => <label key={hit.arxiv_id} className="flex gap-3 rounded bg-black/10 p-3"><input type="checkbox" checked={related.includes(hit.arxiv_id)} onChange={e => setRelated(old => e.target.checked ? [...old, hit.arxiv_id] : old.filter(id => id !== hit.arxiv_id))} /><span className="min-w-0"><a href={hit.url} target="_blank" rel="noreferrer" className="text-cyan-200 text-sm">{hit.title}</a><span className="block text-xs text-zinc-500 mt-1">{hit.arxiv_id} · {hit.published}</span><span className="block text-xs text-zinc-400 mt-2">{hit.summary}</span></span></label>)}
      {record.status === 'completed' && <><label className="block text-xs text-zinc-400">相关工作比较：重合点、拟议差异与仍需核查的内容<textarea className={input + ' mt-2'} rows={4} value={comparison} maxLength={2400} onChange={e => setComparison(e.target.value)} placeholder="勾选相关论文，记录比较理由；零结果时也应说明检索范围局限。" /></label><Button disabled={disabled || assess.isPending || !comparison.trim()} onClick={() => assess.mutate()}>保存核查记录</Button></>}
    </div>}
    {history.data?.assessments.filter(a => a.candidate_id === candidateId).map(a => <div key={a.id} className="text-xs text-zinc-400 border-l border-cyan-300/30 pl-3 whitespace-pre-wrap">{a.comparison}<p className="mt-1">相关条目：{a.related_ids.join(', ') || '未选择'} · 全文与更广泛检索待完成</p></div>)}
  </div></details>
}

const textFields: [keyof Plan, string][] = [['objective', '研究目标'], ['hypothesis', '待验证假设'], ['proposed_method', '拟议方法'], ['split_and_leakage', '数据划分与泄漏控制'], ['support_criterion', '什么结果支持假设'], ['refute_criterion', '什么结果否定假设'], ['pilot', '最小试验与基线复现'], ['full_evaluation', '正式评估安排'], ['failure_handling', '失败与负面结果处理']]
const listFields: [keyof Plan, string][] = [['baselines', '基线与公平比较'], ['independent_variables', '自变量'], ['controlled_variables', '控制变量'], ['data_and_access', '数据、访问条件与权限'], ['risks', '风险'], ['limitations', '适用边界'], ['unresolved', '待解决事项']]

function QuestionEditor({ run, onSaved }: { run: Run; onSaved: (r: Run) => void }) {
  const [questions, setQuestions] = useState((run.data as { candidates: Candidate[] }).candidates)
  const [reason, setReason] = useState('')
  const save = useMutation({ mutationFn: () => request<Run>(`runs/${run.id}/question-revisions`, { questions: { candidates: questions }, reason }), onSuccess: onSaved })
  function update(i: number, changes: Partial<Candidate>) { setQuestions(old => old.map((q, j) => i === j ? { ...q, ...changes } : q)) }
  return <details className={panel}><summary className="cursor-pointer text-cyan-200">修订候选问题与已有工作比较（另存版本，不调用模型）</summary><p className="text-xs text-zinc-400">修改问题后，原有检索只保留在父版本作历史参考；请为新问题重新核查相关工作。</p>{questions.map((q, i) => <section key={i} className="space-y-3 border-t border-white/10 pt-4"><h3>Q{i + 1}</h3>{([['question', '具体问题'], ['local_gap', '本证据集合的缺口'], ['hypothesis', '待验证假设'], ['proposed_contribution', '拟议贡献'], ['feasibility', '可行性与前置条件'], ['refutation_condition', '否定条件']] as const).map(([key, label]) => <label key={key} className="block text-sm text-zinc-400">{label}<textarea className={input + ' mt-1'} rows={3} maxLength={2400} disabled={save.isPending} value={q[key]} onChange={e => update(i, { [key]: e.target.value })} /></label>)}<label className="block text-sm text-zinc-400">依据主张编号（逗号分隔）<input className={input + ' mt-1'} disabled={save.isPending} value={q.evidence_claim_ids.join(',')} onChange={e => update(i, { evidence_claim_ids: e.target.value.split(',').map(s => s.trim()) })} /></label><label className="block text-sm text-zinc-400">检索式（每行一条，每条最多200字符）<textarea className={input + ' mt-1'} rows={3} disabled={save.isPending} value={q.search_queries.join('\n')} onChange={e => update(i, { search_queries: e.target.value.split('\n') })} /></label>{q.comparisons.map((c, j) => <div className="grid md:grid-cols-[100px_1fr] gap-3" key={j}><label className="text-xs text-zinc-400">对比主张<input className={input + ' mt-1'} value={c.claim_id} disabled={save.isPending} onChange={e => update(i, { comparisons: q.comparisons.map((d, k) => j === k ? { ...d, claim_id: e.target.value } : d) })} /></label><label className="text-xs text-zinc-400">拟议差异（不要改写原文结论）<textarea className={input + ' mt-1'} rows={3} value={c.proposed_difference} disabled={save.isPending} onChange={e => update(i, { comparisons: q.comparisons.map((d, k) => j === k ? { ...d, proposed_difference: e.target.value } : d) })} /></label></div>)}</section>)}<label className="block text-sm text-zinc-400">修订理由<textarea className={input + ' mt-1'} rows={2} maxLength={2400} disabled={save.isPending} value={reason} onChange={e => setReason(e.target.value)} /></label><Button disabled={run.stale || save.isPending || !reason.trim()} onClick={() => save.mutate()}>另存候选问题修订版</Button><ErrorText error={save.error} /></details>
}

function PlanView({ run, onSaved }: { run: Run; onSaved: (r: Run) => void }) {
  const [plan, setPlan] = useState(run.data as Plan)
  const [editing, setEditing] = useState(false)
  const [reason, setReason] = useState('')
  const save = useMutation({ mutationFn: () => request<Run>(`runs/${run.id}/revisions`, { plan, reason }), onSuccess: onSaved })
  function changeMetric(index: number, key: keyof Metric, value: string) { setPlan(p => ({ ...p, metrics: p.metrics.map((m, i) => i === index ? { ...m, [key]: value } : m) })) }
  function changeCell(index: number, key: keyof Cell, value: string | string[] | number) { setPlan(p => ({ ...p, experiment_matrix: p.experiment_matrix.map((c, i) => i === index ? { ...c, [key]: value } : c) })) }
  const locked = !editing || save.isPending
  return <div className="space-y-5">
    <div className="flex gap-3 items-center"><h2 className="text-xl font-medium">第二步 · 研究方案</h2><Button variant="outline" disabled={run.stale || save.isPending} onClick={() => { setEditing(!editing); setPlan(run.data as Plan) }}>{editing ? '取消修订' : '修订方案'}</Button></div>
    {textFields.map(([key, label]) => <label className="block text-sm text-zinc-400" key={key}>{label}<textarea className={input + ' mt-2'} rows={3} maxLength={2400} readOnly={locked} value={plan[key] as string} onChange={e => setPlan(p => ({ ...p, [key]: e.target.value }))} /></label>)}
    <div className="grid lg:grid-cols-2 gap-4">{listFields.map(([key, label]) => <label className="block text-sm text-zinc-400" key={key}>{label}（每行一项）<textarea className={input + ' mt-2'} rows={4} readOnly={locked} value={(plan[key] as string[]).join('\n')} onChange={e => setPlan(p => ({ ...p, [key]: e.target.value.split('\n') }))} /></label>)}</div>
    <section className={panel}><h3>评价指标与评分器校验</h3>{plan.metrics.map((m, i) => <div key={i} className="grid md:grid-cols-2 gap-3 border-t border-white/10 pt-3">{([['name', '指标名称'], ['definition', '定义、分母与失败计数'], ['unit', '单位'], ['scoring_validation', '评分器校验']] as const).map(([key, label]) => <label key={key} className="text-xs text-zinc-400">{label}<textarea className={input + ' mt-1'} rows={2} maxLength={2400} readOnly={locked} value={m[key]} onChange={e => changeMetric(i, key, e.target.value)} /></label>)}<label className="text-xs text-zinc-400">指标方向<select className={input + ' mt-1'} disabled={locked} value={m.direction} onChange={e => changeMetric(i, 'direction', e.target.value)}><option value="higher">越高越好</option><option value="lower">越低越好</option><option value="descriptive">描述性指标</option></select></label></div>)}</section>
    <section className={panel}><h3>实验矩阵（计划）</h3>{plan.experiment_matrix.map((c, i) => <div key={i} className="grid md:grid-cols-2 gap-3 border-t border-white/10 pt-3"><label className="text-xs text-zinc-400">阶段<select className={input + ' mt-1'} disabled={locked} value={c.stage} onChange={e => changeCell(i, 'stage', e.target.value)}><option value="pilot">先导试验</option><option value="main">正式评估</option><option value="ablation">消融</option><option value="robustness">稳健性</option></select></label><label className="text-xs text-zinc-400">拟重复次数<input type="number" min={1} max={10000} className={input + ' mt-1'} readOnly={locked} value={c.repetitions} onChange={e => changeCell(i, 'repetitions', Number(e.target.value))} /></label>{([['conditions', '实验条件'], ['comparator', '对照条件'], ['sample_unit', '实验单位']] as const).map(([key, label]) => <label key={key} className="text-xs text-zinc-400">{label}<textarea className={input + ' mt-1'} rows={2} maxLength={2400} readOnly={locked} value={c[key]} onChange={e => changeCell(i, key, e.target.value)} /></label>)}<label className="text-xs text-zinc-400">指标名称（每行一项，与上方一致）<textarea className={input + ' mt-1'} rows={2} readOnly={locked} value={c.metric_names.join('\n')} onChange={e => changeCell(i, 'metric_names', e.target.value.split('\n'))} /></label></div>)}</section>
    <section className={panel}><h3>预算估计（不是实测成本）</h3><div className="grid md:grid-cols-3 gap-3">{([['estimated_model_calls', '模型调用次数'], ['estimated_cost_usd', '美元'], ['estimated_hours', '小时']] as const).map(([key, label]) => <label key={key} className="text-xs text-zinc-400">{label}<input className={input + ' mt-1'} type="number" min={0} step={key === 'estimated_model_calls' ? 1 : 'any'} readOnly={locked} placeholder="待确认" value={plan.budget[key] ?? ''} onChange={e => setPlan(p => ({ ...p, budget: { ...p.budget, [key]: e.target.value === '' ? null : Number(e.target.value) } }))} /></label>)}</div><label className="block text-xs text-zinc-400">估算依据与未知项<textarea className={input + ' mt-1'} rows={3} readOnly={locked} value={plan.budget.estimate_basis} onChange={e => setPlan(p => ({ ...p, budget: { ...p.budget, estimate_basis: e.target.value } }))} /></label></section>
    {editing && <section className={panel}><label className="text-sm">修订理由<textarea className={input + ' mt-2'} value={reason} maxLength={2400} onChange={e => setReason(e.target.value)} /></label><Button disabled={save.isPending || !reason.trim()} onClick={() => save.mutate()}>{save.isPending ? '保存中…' : '另存修订版本'}</Button><ErrorText error={save.error} /></section>}
  </div>
}

export function ResearchPlanningWorkspace() {
  const [reportId, setReportId] = useState('')
  const [claimIds, setClaimIds] = useState<string[] | null>(null)
  const [topic, setTopic] = useState('多智能体系统中的提示注入防御：通信拓扑变化下的安全性与正常任务效用权衡')
  const [resources, setResources] = useState('模型、硬件、费用和时间上限待确认；优先考虑可在本地编排、小规模API调用下验证的问题。')
  const [model, setModel] = useState('qwen3.7-flash')
  const [selectedRun, setSelectedRun] = useState('')
  const [candidateId, setCandidateId] = useState('Q1')
  const [selectionReason, setSelectionReason] = useState('')
  const sources = useQuery({ queryKey: ['researchPlanSources'], queryFn: () => request<{ sources: Source[]; unavailable_count: number }>('sources'), retry: false })
  useEffect(() => { if (!reportId && sources.data?.sources.length) setReportId(sources.data.sources[0].report_id) }, [reportId, sources.data])
  const source = sources.data?.sources.find(s => s.report_id === reportId)
  const ids = claimIds ?? source?.claims.map(c => c.claim_id) ?? []
  const runs = useQuery({ queryKey: ['researchPlans', reportId], queryFn: () => request<{ runs: Run[] }>('runs?report_id=' + encodeURIComponent(reportId)), enabled: !!reportId, refetchInterval: q => q.state.data?.runs.some(r => ['queued', 'running'].includes(r.status)) ? 2500 : false })
  const runId = selectedRun || runs.data?.runs[0]?.id || ''
  const detail = useQuery({ queryKey: ['researchPlan', runId], queryFn: () => request<Run>('runs/' + runId), enabled: !!runId, refetchInterval: q => ['queued', 'running'].includes(q.state.data?.status || '') ? 2000 : false })
  const run = detail.data
  useEffect(() => { if (run?.status === 'completed' || run?.status === 'failed') { void runs.refetch() } }, [run?.id, run?.status]) // refresh history once a job finishes
  const busy = !!runs.data?.runs.some(r => ['queued', 'running'].includes(r.status)) || ['queued', 'running'].includes(run?.status || '')
  function onCreated(r: Run) { setSelectedRun(r.id); void runs.refetch() }
  const questions = useMutation({ mutationFn: () => request<Run>('questions', { report_id: reportId, claim_ids: ids, topic, resources, model }), onSuccess: onCreated })
  const plan = useMutation({ mutationFn: () => request<Run>(`runs/${runId}/plans`, { candidate_id: candidateId, resources, selection_reason: selectionReason, model }), onSuccess: onCreated })
  const candidates = run?.kind === 'questions' && run.data ? (run.data as { candidates: Candidate[] }).candidates : []
  const locked = busy || questions.isPending || plan.isPending
  return <div className="max-w-6xl mx-auto px-6 py-10 space-y-6">
    <header><h1 className="text-2xl font-semibold flex items-center gap-3"><FlaskConical className="text-cyan-300" />研究问题与方案</h1><p className="mt-3 text-sm text-zinc-400 leading-7">从已核验文献中明确研究问题，再形成可证伪的实验前方案。此处完成研究准备；实际实验与结果分析在后续阶段进行。</p></header>
    <section className={panel}><div className="flex justify-between gap-3 items-center"><h2 className="font-medium">已有证据与资源约束</h2><Button variant="ghost" disabled={locked || sources.isFetching} onClick={() => sources.refetch()}><RefreshCw className="w-4 h-4" />刷新证据</Button></div>
      <label className="block text-sm text-zinc-400">已通过原文证据准入的版本<select aria-label="研究方案证据版本" className={input + ' mt-2'} value={reportId} disabled={locked} onChange={e => { setReportId(e.target.value); setClaimIds(null); setSelectedRun(''); setSelectionReason('') }}><option value="">选择证据版本</option>{sources.data?.sources.map(s => <option key={s.report_id} value={s.report_id}>{s.report_id} · {s.source_count}篇 · {s.claim_count}条主张</option>)}</select></label>
      <ErrorText error={sources.error} />
      {sources.data && !sources.data.sources.length && <p className="text-sm text-amber-200">尚无可用的原文核验版本。请先完成证据绑定与准入；普通整稿输出不会自动成为已核验研究依据。</p>}
      {source && <details><summary className="cursor-pointer text-sm text-cyan-200">已选 {ids.length}/{source.claim_count} 条主张 · 查看范围与来源</summary><div className="mt-3 max-h-80 overflow-auto space-y-3">{source.claims.map(c => <label key={c.claim_id} className="flex gap-3 rounded bg-black/10 p-3 text-sm"><input type="checkbox" disabled={locked} checked={ids.includes(c.claim_id)} onChange={e => setClaimIds(e.target.checked ? [...ids, c.claim_id] : ids.filter(id => id !== c.claim_id))} /><span><strong className="text-cyan-200">{c.claim_id}</strong> {c.claim}<span className="block mt-1 text-xs text-zinc-400">范围：{c.conditions} · {c.evidence_ids.join(', ')} · 核验记录：{c.reviewer}</span></span></label>)}</div></details>}
      {source && <details><summary className="cursor-pointer text-sm text-cyan-200">查看原文证据摘录与 PDF 页码</summary><div className="mt-3 space-y-3">{source.evidence.map(u => <details key={u.id} className="rounded border border-white/10 p-3 text-sm"><summary className="cursor-pointer">{u.id} · {u.source_id} · PDF 第 {u.pdf_page} 页</summary><p className="text-xs text-zinc-500 mt-2 break-all">{u.pdf_path}</p><blockquote className="whitespace-pre-wrap text-xs text-zinc-400 leading-6 mt-3 max-h-72 overflow-auto">{u.excerpt}</blockquote></details>)}</div></details>}
      <label className="block text-sm text-zinc-400">研究方向<textarea aria-label="研究方向" className={input + ' mt-2'} rows={2} maxLength={1000} value={topic} disabled={locked} onChange={e => setTopic(e.target.value)} /></label>
      <label className="block text-sm text-zinc-400">可用资源：模型、硬件、调用费用、时间及限制<textarea aria-label="研究资源约束" className={input + ' mt-2'} rows={3} maxLength={2400} value={resources} disabled={locked} onChange={e => setResources(e.target.value)} /></label>
      <label className="block text-xs text-zinc-400">方案生成模型<input className={input + ' mt-2'} value={model} maxLength={100} disabled={locked} onChange={e => setModel(e.target.value)} /></label>
      <Button disabled={locked || !source || !ids.length || topic.trim().length < 4 || !model.trim()} onClick={() => questions.mutate()}>第一步：生成并比较候选问题（调用模型）</Button>
      <p className="text-xs text-zinc-500">每次生成调用模型一次；打开页面、刷新和回看版本不会调用模型。创新性需要补充检索与全文核查。</p><ErrorText error={questions.error || plan.error} />
    </section>
    <section className={panel}><h2>问题与方案历史</h2><select aria-label="研究问题与方案历史" className={input} value={runId} onChange={e => { setSelectedRun(e.target.value); setCandidateId('Q1'); setSelectionReason('') }}><option value="">尚未生成</option>{runId && !runs.data?.runs.some(r => r.id === runId) && <option value={runId}>当前版本 · 正在更新历史列表</option>}{runs.data?.runs.map(r => <option key={r.id} value={r.id}>{new Date(r.created_at).toLocaleString()} · {r.kind === 'questions' ? '候选问题' : '研究方案'} · {status[r.status] || r.status}{r.stale ? ' · 来源已变化' : ''}</option>)}</select><ErrorText error={runs.error || detail.error} />
      {run && <><p role="status" className="text-sm text-cyan-200">{status[run.status]}{run.message ? ' · ' + run.message : ''}</p>{run.error && <p role="alert" className="text-amber-300 text-sm">{run.error}</p>}{run.stale && <p className="text-amber-200 text-sm">来源已变化，此版本仅供历史参考。请用当前证据重新生成候选问题。</p>}{run.status === 'completed' && <div className="flex flex-wrap items-center gap-4"><a className="text-sm text-cyan-300 underline" href={`/api/research-planning/runs/${run.id}/export`}>下载 Markdown</a>{run.parent_id && <button className="text-sm text-cyan-300 underline" onClick={() => setSelectedRun(run.parent_id!)}>查看父版本</button>}<span className="text-xs text-zinc-500 break-all">{run.path}</span></div>}{run.revision_reason && <p className="text-sm text-zinc-400">修订理由：{run.revision_reason}</p>}<details className="text-sm text-zinc-400"><summary className="cursor-pointer">本次方向与资源约束</summary><p className="whitespace-pre-wrap mt-2">{run.topic}</p><p className="whitespace-pre-wrap mt-2">{run.resources || '待确认'}</p></details></>}
    </section>
    {!!candidates.length && <section className={panel}><h2 className="text-xl font-medium">第一步 · 明确研究问题与拟议贡献</h2><p className="text-xs text-zinc-400">以下缺口只针对选定文献，所有候选问题均待补充检索。拟议方法尚未得到实验验证。</p>{candidates.map((c, i) => <article className="rounded-lg border border-white/10 p-4 space-y-3" key={i}><label className="flex items-start gap-3 font-medium"><input type="radio" name="research-question" disabled={locked || run?.stale} checked={candidateId === `Q${i + 1}`} onChange={() => setCandidateId(`Q${i + 1}`)} /><span>Q{i + 1} · {c.question}</span></label><p className="text-sm text-zinc-400">依据：{c.evidence_claim_ids.join(', ')}</p>{([['local_gap', '局部证据缺口'], ['hypothesis', '待验证假设'], ['proposed_contribution', '拟议贡献'], ['feasibility', '可行性与代价'], ['refutation_condition', '否定条件']] as const).map(([key, label]) => <p key={key} className="text-sm text-zinc-300 leading-7"><span className="text-zinc-500">{label}：</span>{c[key]}</p>)}<ul className="space-y-2 text-sm text-zinc-400">{c.comparisons.map(d => <li key={d.claim_id}>[{d.claim_id}] 与已有工作的拟议差异：{d.proposed_difference}</li>)}</ul><NoveltySearch key={`${runId}-Q${i + 1}`} runId={runId} candidate={c} candidateId={`Q${i + 1}`} disabled={!!run?.stale || locked} /></article>)}
      <label className="block text-sm text-zinc-400">为什么选择这个问题？<textarea aria-label="研究问题选择理由" className={input + ' mt-2'} rows={3} maxLength={2400} value={selectionReason} onChange={e => setSelectionReason(e.target.value)} placeholder="结合拟议差异、可用资源和可证伪性填写。" /></label><Button disabled={locked || run?.stale || !selectionReason.trim()} onClick={() => plan.mutate()}>第二步：为 {candidateId} 生成研究方案（调用模型）</Button><ErrorText error={plan.error} />
    </section>}
    {run?.kind === 'questions' && run.status === 'completed' && run.data && <QuestionEditor key={run.id} run={run} onSaved={onCreated} />}
    {!!run?.planning_warnings?.length && <section className="rounded-xl border border-amber-300/30 p-5 text-sm text-amber-200 space-y-3"><h2>方案检查待处理</h2>{run.planning_warnings.map(w => <p key={w}>{w}</p>)}<p>请修订后另存版本；没有提示也不代表科学有效性已经通过。</p></section>}
    {run?.kind === 'plan' && run.status === 'completed' && run.data && <PlanView key={run.id} run={run} onSaved={onCreated} />}
  </div>
}
