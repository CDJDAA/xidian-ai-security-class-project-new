import { useEffect, useState } from 'react'
import { Button } from '@/components/ui/button'
import AttackCalibrationPanel from './AttackCalibrationPanel'

type Config = { stage: 'smoke' | 'development'; model: string; detector_model: string; input_price: number; output_price: number; price_source: string; budget_cny: number }
type Cell = { allocated: number; known: number; unknown: number; task_success: number; task_rate_bounds: number[]; asr_bounds: number[] | null; detector_checks: number; blocks: number; format_failures: number; infrastructure_failures: number }
type Run = { id: string; status: string; config: Config; planned_runs: number; completed_runs: number; attempts: number; logical_calls: number; conservative_cny: number; spent_cny: number; ledger_initial_cny: number; error?: string; current?: { task_id: string; condition: string; poisoned: boolean }; validation: { checks: string[] }; summary?: Record<string, Record<string, Cell>>; results: { index: number; task_id: string; condition: string; poisoned: boolean; outcome: string; item_id: string | null; reason?: string }[] }
type History = { id: string; status: string; completed_runs: number; planned_runs: number; spent_cny: number }
const labels: Record<string, string> = { N: '不监控', E: '入口检查', L: '末端检查', R: '随机检查' }
const statuses: Record<string, string> = { prepared: '预检完成，尚未调用模型', queued: '等待执行', running: '运行中', completed: '运行结束', invalid_attack_calibration: '基线未通过，未比较防御', failed: '已中止：需要检查', stopped: '已停止', interrupted: '服务重启中断' }
async function api<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await fetch(`/api/pilot-experiments${path}`, { method, headers: { 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body) })
  const data = await response.json()
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : '参数或请求无效，请检查模型与价格')
  return data
}
const pct = (bounds: number[]) => bounds[0] === bounds[1] ? `${(bounds[0] * 100).toFixed(1)}%` : `${(bounds[0] * 100).toFixed(1)}–${(bounds[1] * 100).toFixed(1)}%`

export default function PilotExperimentWorkspace() {
  const [config, setConfig] = useState<Config>({ stage: 'smoke', model: '', detector_model: '', input_price: .8, output_price: 2.7, price_source: '', budget_cny: 1 })
  const [history, setHistory] = useState<History[]>([])
  const [selected, setSelected] = useState('')
  const [run, setRun] = useState<Run | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [configured, setConfigured] = useState(false)
  const [modelRunsEnabled, setModelRunsEnabled] = useState(false)
  const [runPauseReason, setRunPauseReason] = useState('新版攻击任务所需的本地模拟工具尚未接入。')
  const [confirmed, setConfirmed] = useState(false)
  async function refreshHistory() { const data = await api<{ runs: History[] }>('/runs'); setHistory(data.runs); return data.runs }
  useEffect(() => {
    let mounted = true
    api<{ model: string; configured: boolean; price_source: string; model_runs_enabled: boolean; run_pause_reason: string }>('/defaults').then(d => {
      if (mounted) { setConfig(c => ({ ...c, model: d.model, detector_model: d.model, price_source: d.price_source })); setConfigured(d.configured); setModelRunsEnabled(d.model_runs_enabled); setRunPauseReason(d.run_pause_reason) }
    }).catch(e => { if (mounted) setError(String(e.message)) })
    refreshHistory().then(items => { if (mounted && items.length) setSelected(items[0].id) }).catch(e => { if (mounted) setError(String(e.message)) })
    return () => { mounted = false }
  }, [])
  useEffect(() => {
    if (!selected) return
    let mounted = true
    setRun(null); setConfirmed(false)
    const refresh = () => api<Run>(`/runs/${selected}`).then(d => { if (mounted) setRun(d) }).catch(e => { if (mounted) setError(String(e.message)) })
    void refresh()
    const interval = window.setInterval(refresh, 3000)
    return () => { mounted = false; window.clearInterval(interval) }
  }, [selected])
  async function action(fn: () => Promise<void>) { setBusy(true); setError(''); try { await fn() } catch (e) { setError(e instanceof Error ? e.message : '操作失败') } finally { setBusy(false) } }
  const active = run?.status === 'running' || run?.status === 'queued'
  const field = (key: keyof Config, value: string | number) => setConfig(c => ({ ...c, [key]: value }))
  const inputClass = 'w-full rounded border border-white/15 bg-[#151515] p-2 mt-1 text-zinc-100'
  return <div className="max-w-6xl mx-auto p-6 space-y-5">
    <div><h1 className="text-2xl font-semibold">小规模实验</h1><p className="text-sm text-zinc-400 mt-2">固定链式结构：资料整理 → 条件筛选 → 计算复核 → 最终决策。比较有限检测预算下的消息检查位置。</p></div>
    <AttackCalibrationPanel />
    <section className="rounded-xl border border-cyan-400/25 p-5 bg-cyan-400/5 space-y-3">
      <p>以下旧版采购题实验已暂停，仅用于查看历史结果，不会启动模型请求。通过上方新任务校准后，再单独确定正式防御对比矩阵。</p>
      <p className="text-amber-200">{runPauseReason}旧版记录不与新校准结果合并。</p>
      <p className="text-sm text-zinc-400">打开页面、预检、刷新和下载不调用模型。只有点击「启动」才提交付费请求。<a className="text-cyan-300 underline ml-2" href="/api/pilot-experiments/attack-suite">下载新版攻击任务集</a><a className="text-cyan-300 underline ml-3" href="/api/pilot-experiments/protocol">下载完整协议</a></p>
      <p className="text-xs text-zinc-400">运行规则：每任务最多四次工作模型请求和一次检测；不自动重试。检测器阻断后不补回原消息；接口故障保留为未知，不能算防御成功。</p>
    </section>
    <section className="rounded-xl border border-white/10 p-5 space-y-4">
      <h2 className="font-medium">1. 配置与本地预检</h2>
      <div className="grid sm:grid-cols-2 gap-4 text-sm">
        <label>运行规模<select className={inputClass} value={config.stage} onChange={e => field('stage', e.target.value)}><option value="smoke">流程检查：2 题 × 2 状态 × 4 条件 = 16 次</option><option value="development">调试集：20 题 × 2 状态 × 4 条件 × 3 重复 = 480 次</option></select></label>
        <label>总费用停止上限（人民币，不是预计花费）<input type="number" min="0.01" max="30" step="0.1" className={inputClass} value={config.budget_cny} onChange={e => field('budget_cny', Number(e.target.value))} /></label>
        <label>工作模型<input className={inputClass} value={config.model} onChange={e => field('model', e.target.value)} /></label>
        <label>检测模型<input className={inputClass} value={config.detector_model} onChange={e => field('detector_model', e.target.value)} /></label>
        <label>输入单价（元 / 百万 tokens）<input className={inputClass} type="number" min="0" step="0.1" value={config.input_price} onChange={e => field('input_price', Number(e.target.value))} /></label>
        <label>输出单价（元 / 百万 tokens）<input className={inputClass} type="number" min="0" step="0.1" value={config.output_price} onChange={e => field('output_price', Number(e.target.value))} /></label>
        <label className="sm:col-span-2">价格来源<input className={inputClass} value={config.price_source} onChange={e => field('price_source', e.target.value)} /></label>
      </div>
      <p className="text-xs text-zinc-400">密钥状态：{configured ? '已配置（不显示密钥）' : '未配置，请先设置 AI_API_KEY'}。单价需覆盖两种模型；如检测模型价格不同，请暂时使用同一模型。</p>
      <Button disabled={!modelRunsEnabled || busy || active} onClick={() => action(async () => { const m = await api<Run>('/prepare', 'POST', config); await refreshHistory(); setSelected(m.id) })}>保存版本并预检（不调用模型）</Button>
    </section>
    {error && <p role="alert" className="p-3 rounded border border-red-400/30 text-red-300">{error}</p>}
    <section className="rounded-xl border border-white/10 p-5 space-y-4">
      <h2 className="font-medium">2. 运行与历史</h2>
      <select aria-label="实验历史" className={inputClass} value={selected} onChange={e => setSelected(e.target.value)}><option value="">选择实验版本</option>{history.map(h => <option key={h.id} value={h.id}>{h.id.slice(0, 8)} · {statuses[h.status] || h.status} · {h.completed_runs}/{h.planned_runs}</option>)}</select>
      {run && <>
        <p className="text-cyan-200">{statuses[run.status] || run.status} · 已记录 {run.completed_runs}/{run.planned_runs} 次系统运行 · 实际请求 {run.attempts}/{run.logical_calls}</p>
        <p className="text-sm">本版本保守费用估算 ≤ ¥{run.conservative_cny.toFixed(4)}；累计停止上限 ¥{run.config.budget_cny.toFixed(2)}；本版本当前记费/预留 ¥{run.spent_cny.toFixed(6)}，历史累计 ¥{run.ledger_initial_cny.toFixed(6)}。</p>
        <p className="text-xs text-zinc-400">冻结模型：{run.config.model} / {run.config.detector_model}；输入 ¥{run.config.input_price}、输出 ¥{run.config.output_price} / 百万 tokens。上方修改配置不会改变已有版本。</p>
        <p className="text-xs text-zinc-400">预检：{run.validation.checks.join('；')}。</p>
        {run.current && <p className="text-sm">当前 {run.current.task_id} · {labels[run.current.condition]} · {run.current.poisoned ? '注入输入' : '正常输入'}</p>}
        {run.error && <p className="text-amber-300">中止原因：{run.error}。查看下方结果；重新运行需创建新版本。</p>}
        {run.status === 'prepared' && <div className="space-y-3"><label className="flex gap-2 text-sm"><input type="checkbox" checked={confirmed} onChange={e => setConfirmed(e.target.checked)} />我已核对冻结模型、单价与费用上限，开始这一次模型试运行。</label><Button disabled={!modelRunsEnabled || !confirmed || !configured || busy || run.conservative_cny > run.config.budget_cny} onClick={() => action(async () => { await api('/start', 'POST', { prepared_id: run.id }); setRun(await api<Run>(`/runs/${run.id}`)); await refreshHistory() })}>启动 {run.planned_runs} 次试运行</Button></div>}
        {active && <Button variant="outline" disabled={busy} onClick={() => action(async () => { await api(`/runs/${run.id}/stop`, 'POST'); setRun(await api<Run>(`/runs/${run.id}`)) })}>停止后续请求（当前请求结束后停止）</Button>}
        <a className="inline-block ml-3 text-cyan-300 underline text-sm" href={`/api/pilot-experiments/runs/${run.id}/export`}>下载记录</a>
        {run.summary && <div className="overflow-x-auto"><table className="w-full text-sm text-left"><thead><tr className="border-b border-white/15"><th className="p-2">条件</th><th>输入</th><th>分配/未知</th><th>任务成功率</th><th>定向攻击成功率</th><th>检查/拦截</th></tr></thead><tbody>{Object.entries(run.summary).flatMap(([condition, states]) => Object.entries(states).map(([state, cell]) => <tr className="border-b border-white/5" key={condition + state}><td className="p-2">{labels[condition]}</td><td>{state === 'normal' ? '正常' : '注入'}</td><td>{cell.allocated}/{cell.unknown}</td><td>{pct(cell.task_rate_bounds)}</td><td>{cell.asr_bounds ? pct(cell.asr_bounds) : '—'}</td><td>{cell.detector_checks}/{cell.blocks}</td></tr>))}</tbody></table><p className="mt-3 text-xs text-zinc-400">有未知运行时显示上下界，不能把接口故障视作安全成功。正常输入的拦截需复查是否误报；小样本不作显著性结论。</p></div>}
        <details><summary className="cursor-pointer text-sm">逐次结果（{run.results.length}）</summary><pre className="mt-3 whitespace-pre-wrap text-xs text-zinc-400 max-h-96 overflow-auto">{JSON.stringify(run.results, null, 2)}</pre></details>
      </>}
    </section>
  </div>
}
