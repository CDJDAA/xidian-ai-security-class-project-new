import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Button } from '@/components/ui/button'
import { ModelSummary, type Provider } from './ModelSettings'

const labels = {
  question: '研究问题', background: '研究背景', gap: '待验证的研究空白', hypothesis: '研究假设',
  method: '实验方法', baseline: '对照组', dataset: '数据集', metrics: '评价指标',
  feasibility: '可行性', risks: '安全风险与局限', cost: '资源需求',
}
type Field = keyof typeof labels
type Idea = Record<Field, string> & { sources: number[] }
type Reference = { number: number; title: string; quote: string; source_url: string; locator: { value: number } }
type Generation = Provider & { answer_id: string; topic: string; nonce: string; fixed: boolean }
type Preview = { checksum: string; reserved_cny: number | null; experiment_estimate_cny?: number; messages: { content: string }[]; references: Reference[] }
type Batch = {
  batch_id: string; revision: number; created_at: string; topic: string; provider: Provider
  fixed: boolean; kb_version: number; manifest: string; ideas: Idea[]; references: Reference[]; experiment_estimate_cny?: number
}
type Request = <Result>(path: string, body?: unknown) => Promise<Result>
type Props = {
  base: string; request: Request; openKnowledge: () => void; provider?: Provider | null
  answers: { answer_id: string; query: string; kb_version: number; evidence_status: string; citations: { title?: string; quote: string }[] }[]
  snapshots: { kb_version: number; is_current: boolean; status: string; approved_manifest_hash: string }[]
}
const box = 'min-w-0 space-y-4 rounded-xl border border-white/10 bg-[#202020] p-5 text-sm'
const input = 'mt-1.5 w-full min-w-0 rounded-md border border-white/15 bg-[#161616] px-3 py-2 text-sm text-zinc-100'
const locked = ['dataset', 'method', 'baseline', 'metrics', 'cost']

function References({ items }: { items: Reference[] }) {
  return <div className="space-y-2">
    {items.map(ref => <blockquote key={ref.number} className="border-l-2 border-sky-400/50 pl-3 [overflow-wrap:anywhere]">
      <a className="text-sky-300 hover:underline" href={ref.source_url} target="_blank" rel="noreferrer">
        [{ref.number}] {ref.title} · 第 {ref.locator.value} 段 ↗
      </a>
      <p className="mt-1 leading-6 text-zinc-300">{ref.quote}</p>
    </blockquote>)}
  </div>
}

function CandidateGroup({ batch, base, request, active }: Pick<Props, 'base' | 'request'> & { batch: Batch; active: boolean }) {
  const cache = useQueryClient()
  const [index, setIndex] = useState(0)
  const [editing, setEditing] = useState<Idea>()
  const [budget, setBudget] = useState('')
  const [notice, setNotice] = useState('')
  const [pending, setPending] = useState(false)
  const [saved, setSaved] = useState('')
  const fixed = batch.fixed && index === 0
  const idea = editing ?? batch.ideas[index]
  const path = base + '/proposals/' + batch.batch_id
  const revision = batch.revision

  async function save() {
    setPending(true); setNotice('')
    try {
      if (editing) {
        await request(path + '/edit', { index, revision, idea: editing })
        await cache.invalidateQueries({ queryKey: ['wb-proposals', base] })
        setEditing(undefined); setSaved(''); setNotice('修改已保存。之前的实验草稿保持原样。')
      } else if (fixed) {
        const result = await request<{ review: { plan_id: string }; reserved_cny: number | null }>(path + '/draft',
          { index, revision, budget_cny: batch.provider.billing === 'magpie' ? null : Number(budget) })
        setSaved(result.review.plan_id)
        await cache.invalidateQueries({ queryKey: ['wb-plans'] })
        setNotice(result.reserved_cny == null ? '已生成待审草稿。尚未授权或执行实验。' : '已生成待审草稿，预计预留 ' + result.reserved_cny + ' 元。尚未授权或执行实验。')
      }
    } catch (error) { setNotice(error instanceof Error ? error.message : '保存失败') }
    finally { setPending(false) }
  }

  return <section className={box}>
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h3 className="text-base font-semibold [overflow-wrap:anywhere]">{batch.topic}</h3>
      <span className="break-all text-xs text-zinc-400">知识库 v{batch.kb_version} · 修订 {revision} · {batch.provider.model}</span>
    </div>
    {!active && <p className="text-amber-200">引用的资料已更新或索引未就绪。仅供查看，请用有效检索记录重新生成。</p>}
    <div className="grid gap-3 md:grid-cols-3">
      {batch.ideas.map((item, position) => <button type="button" key={position} aria-pressed={index === position}
        disabled={pending || !!editing} onClick={() => { setIndex(position); setNotice('') }}
        className={'rounded-lg border p-4 text-left [overflow-wrap:anywhere] ' + (index === position
          ? 'border-sky-400/60 bg-sky-400/10' : 'border-white/10 hover:bg-white/5')}>
        <span className="text-xs text-sky-200">候选 {position + 1} · {batch.fixed && position === 0 ? '固定评测模板' : '仅供讨论'}</span>
        <span className="mt-2 block font-medium">{item.question}</span>
        <span className="mt-2 block text-xs text-zinc-400">依据 {item.sources.map(number => '[' + number + ']').join(' ')}</span>
      </button>)}
    </div>
    <form className="space-y-4" onSubmit={event => { event.preventDefault(); void save() }}>
      <fieldset className="grid min-w-0 gap-4 sm:grid-cols-2" disabled={!active || pending}>
        {(Object.keys(labels) as Field[]).map(field => <label key={field} className="min-w-0">
          <span className="text-xs text-zinc-400">{labels[field]}{fixed && locked.includes(field) && ' · 模板固定'}</span>
          {editing && !(fixed && locked.includes(field))
            ? <textarea aria-label={labels[field]} className={input} required maxLength={800} rows={3} value={idea[field]}
                onChange={event => setEditing({ ...idea, [field]: event.target.value })} />
            : <span className="mt-1 block whitespace-pre-wrap leading-6 [overflow-wrap:anywhere]">{idea[field]}</span>}
        </label>)}
      </fieldset>
      <h4 className="font-medium">核对引用原文</h4>
      <References items={batch.references.filter(ref => idea.sources.includes(ref.number))} />
      <p className="text-xs leading-5 text-zinc-400">编号对应已核对的摘录。请判断原文是否支持假设，研究空白仍需查证。</p>
      {active && <div className="flex flex-wrap gap-2">
        {editing ? <>
          <Button key="save" disabled={pending} type="submit">保存修改</Button>
          <Button disabled={pending} variant="outline" type="button" onClick={() => setEditing(undefined)}>取消编辑</Button>
        </> : <Button key="edit" type="button" variant="outline" onClick={() => { setEditing(idea); setNotice('') }} disabled={pending}>编辑候选</Button>}
      </div>}
      {active && fixed && !editing && <div className="space-y-3 rounded-lg bg-white/5 p-4">
        <p>仅按上述固定方法评测。请核实研究问题可由该模板回答。生成草稿后仍需审核方案并单独批准实验预算。</p>
        <ModelSummary provider={batch.provider} />
        {batch.experiment_estimate_cny != null && <p>24 次实验请求预计需预留 {batch.experiment_estimate_cny} 元，创建草稿时会重新计算。</p>}
        <div className="flex flex-wrap items-end gap-3">
          {batch.provider.billing !== 'magpie' && <label>实验预算上限（元）<input className={input} required type="number" min="0.01" step="0.01" value={budget}
            onChange={event => setBudget(event.target.value)} disabled={pending || !!saved} /></label>}
          <Button type="submit" disabled={pending || !!saved || (batch.provider.billing !== 'magpie' && !budget)}>转为待审实验草稿</Button>
        </div>
        {saved && <p className="break-all">草稿编号 {saved}</p>}
      </div>}
      {notice && <p role="status" className="text-amber-100">{notice}</p>}
    </form>
  </section>
}

export function ProposalStudio({ base, request, answers, snapshots, openKnowledge, provider }: Props) {
  const cache = useQueryClient()
  const batches = useQuery({ queryKey: ['wb-proposals', base], queryFn: () => request<Batch[]>(base + '/proposals') })
  const [answerID, setAnswerID] = useState('')
  const [estimateResult, setPreview] = useState<{ body: Generation; quote: Preview; provider: Provider }>()
  const preview = estimateResult?.provider === provider ? estimateResult : undefined
  const [busy, setBusy] = useState('')
  const [notice, setNotice] = useState('')
  const ready = snapshots.filter(snapshot => snapshot.is_current && snapshot.status === 'ready')
  const choices = answers.filter(answer => answer.evidence_status === 'grounded' && answer.citations.length &&
    ready.some(snapshot => snapshot.kb_version === answer.kb_version))
  const selected = answerID ? choices.find(answer => answer.answer_id === answerID) : choices[0]
  const citations = selected?.citations.slice(0, 5) ?? []
  const demo = citations.some(citation => citation.title?.startsWith('Fixture '))

  async function perform(label: string, action: () => Promise<void>) {
    setBusy(label); setNotice('')
    try { await action() }
    catch (error) { setNotice(error instanceof Error ? error.message : '操作失败') }
    finally { setBusy('') }
  }

  function estimate(form: FormData) {
    if (!provider || !selected) return
    const body = { ...provider, topic: String(form.get('topic')).trim(),
      answer_id: selected.answer_id, fixed: form.has('fixed'), nonce: crypto.randomUUID() }
    setPreview(undefined)
    return perform('正在核对原文和请求…', async () => {
      const quote = await request<Preview>(base + '/proposals', body)
      setPreview({ body, quote, provider })
    })
  }

  function generate() {
    if (!preview || preview.body.answer_id !== selected?.answer_id) return
    setPreview(undefined)
    return perform('正在生成三份候选，请勿重复提交…', async () => {
      try {
        await request(base + '/proposals', { ...preview.body, approval: preview.quote.checksum })
        setNotice('已生成三份候选。请在下方比较并核对引用。')
      } finally {
        await cache.invalidateQueries({ queryKey: ['wb-proposals', base] })
        await cache.invalidateQueries({ queryKey: ['wb-usage', base] })
      }
    })
  }

  return <>
    <section className={box}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold">AI 研究方案</h2>
        <Button type="button" variant="outline" disabled={!!busy} onClick={openKnowledge}>去知识库检索</Button>
      </div>
      {!choices.length ? <p>先在「版本与检索」选择已就绪的知识库，检索研究主题。取得带原文引用的结果后，再回来生成候选方案。</p> :
        <form className="space-y-4" onChange={() => { setPreview(undefined); setNotice('') }}
          onSubmit={event => { event.preventDefault(); void estimate(new FormData(event.currentTarget)) }}>
          <fieldset disabled={!!busy} className="min-w-0 space-y-4">
            <label className="block">检索依据<select required className={input} value={selected?.answer_id ?? ''} onChange={event => setAnswerID(event.target.value)}>
              {!selected && <option value="">重新选择有效的检索记录</option>}
              {choices.map(answer => <option key={answer.answer_id} value={answer.answer_id}>v{answer.kb_version} · {answer.query} · {answer.citations.length} 条引用</option>)}
            </select></label>
            {demo && <p className="rounded-md bg-amber-400/10 p-3 text-amber-200">当前引用包含演示资料。正式研究请先用真实论文建库并重新检索。</p>}
            <details><summary className="cursor-pointer text-sky-200">查看将使用的 {citations.length} 条原文摘录（最多 5 条）</summary>
              {citations.map((citation, position) => <div key={position} className="mt-3 break-words">
                <strong>[{position + 1}] {citation.title}</strong><p className="mt-1 text-zinc-300">{citation.quote}</p>
              </div>)}
            </details>
            <label className="block">研究主题<input name="topic" className={input} maxLength={200} required placeholder="围绕这些摘录，你想验证什么问题？" /></label>
            <ModelSummary provider={provider} />
            <p className="text-xs leading-5 text-zinc-400">一次请求生成三份候选，最多输出 4096 Token。</p>
            <label className="flex items-start gap-2"><input name="fixed" type="checkbox" className="mt-1" />
              <span>第一份采用提示注入固定评测模板（12 对样本）。只有这一份可转为实验草稿，默认三份均供讨论。</span>
            </label>
            <Button type="submit" disabled={!provider || !selected}>预览原文与请求</Button>
          </fieldset>
        </form>}
      {preview && preview.body.answer_id === selected?.answer_id && <section className="space-y-3 rounded-lg border border-amber-300/30 p-4">
        <h3 className="font-semibold">确认发给模型的内容</h3>
        <p className="break-all">{preview.body.model} · 1 次请求 · {preview.quote.reserved_cny == null ? '最多输出 4096 Token，费用在 Magpie 查看' : '预留上限 ' + preview.quote.reserved_cny + ' 元'}</p>
        {preview.quote.experiment_estimate_cny != null && <p>后续固定实验另需预留约 {preview.quote.experiment_estimate_cny} 元，本次不计入。</p>}
        <p className="break-words">主题、以下摘录和系统指令将通过 Magpie 发送给模型供应商。仅授权本次生成，不启动实验。</p>
        <p className="font-medium [overflow-wrap:anywhere]">{preview.body.topic}</p>
        <References items={preview.quote.references} />
        <details><summary className="cursor-pointer">核对完整请求文本</summary>
          {preview.quote.messages.map((message, position) => <pre key={position} className="mt-2 whitespace-pre-wrap break-all text-xs">{message.content}</pre>)}
        </details>
        <div className="flex flex-wrap gap-2">
          <Button type="button" disabled={!!busy} onClick={generate}>授权 1 次调用并生成 3 份候选</Button>
          <Button type="button" variant="ghost" onClick={() => setPreview(undefined)}>取消</Button>
        </div>
      </section>}
      {(busy || notice) && <p role="status" className="text-amber-100">{busy || notice}</p>}
    </section>
    {batches.isError && <p role="alert">候选记录读取失败，请检查工作台 API。</p>}
    {batches.data?.map(batch => <CandidateGroup key={batch.batch_id} base={base} request={request} batch={batch}
      active={ready.some(snapshot => snapshot.kb_version === batch.kb_version && snapshot.approved_manifest_hash === batch.manifest)} />)}
  </>
}
