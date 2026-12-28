import { useEffect, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { ExternalLink, Play, RefreshCw } from 'lucide-react'
import { Button } from '@/components/ui/button'

type Service = { id: string; status: string; configured: boolean; missing: string[]; url: string | null; log: string; exit_code: number | null }
type Export = { id: string; status: string; started_at: string; finished_at?: string; error?: string; log: string }
type Controls = { services: Service[]; reference: Export | null }
type Handoff = { url: string; reference_chars: number; expires_in_seconds: number; mode: string; auto_run: false }
const labels: Record<string, string> = { ready: '已就绪', stopped: '未启动', starting: '启动中', exited: '已退出', port_conflict: '端口被其他服务占用', unresponsive: '端口服务未响应', backend_outdated: '请重启 04 后端', running: '导出中', completed: '导出完成', failed: '导出失败', interrupted: '上次任务中断' }

export default function WorkflowControls() {
  const client = useQueryClient()
  const [pending, setPending] = useState('')
  const [message, setMessage] = useState('')
  const [prompt, setPrompt] = useState('')
  const [handoff, setHandoff] = useState<Handoff | null>(null)
  const query = useQuery({ queryKey: ['workflowControls'], queryFn: async (): Promise<Controls> => {
    const response = await fetch('/api/workflow/services')
    const data = await response.json()
    if (!response.ok) throw new Error(data.detail || '读取服务状态失败')
    return data
  }, retry: false, refetchInterval: 3000 })
  const task = query.data?.reference
  useEffect(() => {
    if (task && task.status !== 'running') void client.invalidateQueries({ queryKey: ['workflowOverview'] })
  }, [task?.id, task?.status, client])
  async function run(kind: string) {
    setPending(kind); setMessage('')
    try {
      const response = await fetch(kind === 'reference' ? '/api/workflow/reference/export' : `/api/workflow/services/${kind}/start`, { method: 'POST' })
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail || '执行失败')
      setMessage(data.message || (kind === 'reference' ? 'Reference 导出已开始，下方显示执行结果。' : data.reused ? '已复用现有窗口或服务。' : '已发起启动，请等待状态变为已就绪。'))
      await query.refetch()
    } catch (error) { setMessage(error instanceof Error ? error.message : String(error)) }
    finally { setPending('') }
  }
  async function createHandoff() {
    setPending('handoff'); setMessage(''); setHandoff(null)
    try {
      const response = await fetch('/api/workflow/handoff', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ prompt }) })
      const data = await response.json()
      if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : Array.isArray(data.detail) ? data.detail.map((item: { msg: string }) => item.msg).join('；') : '创建预填页面失败')
      setHandoff(data)
      setMessage('预填页面已准备好；页面不会自动运行模型。')
    } catch (error) { setMessage(error instanceof Error ? error.message : String(error)) }
    finally { setPending('') }
  }
  return <section className="rounded-xl border border-white/[0.08] bg-[#202020] p-5 space-y-4">
    <div><h2 className="font-medium">流程入口与本地服务</h2><p className="mt-2 text-xs leading-5 text-zinc-500">在这里启动阅读窗口、同步证据包、打开生成页面。启动不会自动提交模型任务。</p></div>
    {query.error && <p role="alert" className="text-sm text-amber-200">{query.error.message}。更新后需重启 04 后端。</p>}
    <div className="grid lg:grid-cols-4 gap-4">
      {(['agent_ifc', 'reference', 'ai_researcher', 'deeptutor'] as const).map(id => {
        const service = query.data?.services.find(item => item.id === id)
        const serviceMissingFromApi = id !== 'reference' && !service && !!query.data && !query.isLoading
        const state = id === 'reference' ? task?.status : serviceMissingFromApi ? 'backend_outdated' : service?.status
        const name = id === 'agent_ifc' ? 'Agent-IFC 阅读审核' : id === 'reference' ? 'Reference 证据包' : id === 'deeptutor' ? 'DeepTutor' : 'AI-Researcher 文献综合'
        return <div key={id} className="rounded-lg border border-white/[0.08] bg-[#171717] p-4 space-y-3">
          <h3 className="text-sm text-zinc-200">{name}</h3>
          <p className={`text-xs ${state === 'ready' || state === 'completed' ? 'text-emerald-300' : 'text-zinc-400'}`}>{labels[state || ''] || (id === 'reference' ? '等待手动更新' : '正在检测…')}</p>
          <p className="text-xs leading-5 text-zinc-500">{id === 'agent_ifc' ? '打开独立阅读窗口，在窗口内扫描 PDF 和审核。' : id === 'reference' ? '按审核状态和启用标记更新来源，不调用模型。' : id === 'deeptutor' ? '启动 DeepTutor 网页端；启动本身不会提交模型任务。' : '启动后选择 Obsidian Evidence-Grounded Ideation，再提交研究任务。'}</p>
          {serviceMissingFromApi && <p role="alert" className="text-xs text-amber-200">当前 04 后端尚未提供该服务状态。完全退出并重新启动 04 后再刷新此页。</p>}
          {service && !service.configured && <p className="text-xs text-amber-200 break-all">缺少启动文件：{service.missing.join('；')}</p>}
          <div className="flex flex-wrap gap-2">
            <Button size="sm" disabled={!!pending || !query.data || serviceMissingFromApi || state === 'starting' || (id === 'reference' && state === 'running') || (service && !service.configured && state !== 'ready')} onClick={() => run(id)}>
              {id === 'reference' ? <RefreshCw className={state === 'running' ? 'animate-spin' : ''} /> : <Play />}
              {id === 'reference' ? '更新 Reference' : id === 'agent_ifc' ? state === 'ready' ? '唤起已有阅读窗口' : '启动阅读窗口' : state === 'ready' ? '检查现有服务' : id === 'deeptutor' ? '启动 DeepTutor' : '启动 AI-Researcher'}
            </Button>
            {service?.url && <Button size="sm" variant="outline" asChild><a href={service.url} target="_blank" rel="noreferrer">{id === 'deeptutor' ? '打开 DeepTutor' : '打开生成页面'}<ExternalLink /></a></Button>}
          </div>
          {service?.log && <details className="text-xs text-zinc-500"><summary className="cursor-pointer">启动日志</summary><pre className="mt-2 whitespace-pre-wrap break-all max-h-48 overflow-auto">{service.log}</pre></details>}
        </div>
      })}
    </div>
    <div className="border-t border-white/[0.08] pt-4 space-y-3">
      <label htmlFor="workflow-prompt" className="block text-sm text-zinc-200">带入 Prompt 与 Reference</label>
      <textarea id="workflow-prompt" value={prompt} onChange={event => setPrompt(event.target.value)} maxLength={12000} rows={4} placeholder="输入本次研究目标；当前同步的 Obsidian Reference 会自动带入。" className="w-full rounded-md border border-white/10 bg-[#171717] p-3 text-sm text-zinc-100 placeholder:text-zinc-500" />
      <Button size="sm" disabled={!!pending || !prompt.trim()} onClick={createHandoff}><ExternalLink />{pending === 'handoff' ? '正在准备…' : '生成预填页面'}</Button>
      {handoff && <div className="text-xs text-zinc-400 space-y-1"><p><a className="text-cyan-300 underline" href={handoff.url} target="_blank" rel="noreferrer">打开 AI-Researcher（已预填）</a></p><p>Reference {handoff.reference_chars.toLocaleString()} 字符 · {handoff.mode} · 10 分钟内有效。检查内容后仍需手动点击 Run。</p></div>}
    </div>
    {message && <p role="status" className="text-sm text-cyan-200">{message}</p>}
    {task && <details open={['running', 'failed', 'interrupted'].includes(task.status)} className="text-xs text-zinc-400">
      <summary className="cursor-pointer">最近一次 Reference 更新：{labels[task.status] || task.status} · {new Date(task.started_at).toLocaleString('zh-CN')}</summary>
      {task.error && <p className="mt-2 text-amber-200">{task.error}</p>}
      <pre className="mt-3 rounded-lg bg-[#171717] p-3 whitespace-pre-wrap break-all max-h-64 overflow-auto">{task.log || '等待输出…'}</pre>
    </details>}
  </section>
}
