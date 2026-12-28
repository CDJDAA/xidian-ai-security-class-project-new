import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BookOpen, CheckCircle2, ChevronRight, CircleAlert, ClipboardCheck, FolderOpen, Loader2, RefreshCw } from 'lucide-react'
import { Button } from '@/components/ui/button'

type Issue = { id: string; concern: string; claim_quote: string; claim_pointer: string; evidence_pointer: string; resolution_test: string; blocking: boolean }
type Review = { summary: string; strengths: string[]; major_concerns: Issue[]; minor_comments: Issue[]; revision_order: string[]; limitations: string[]; not_assessable: string[] }
type Result = { id: string; path: string; review: Review; markdown: string; created_at: string }
type Report = { id: string; title: string; created_at: string; report_path: string; evidence_path: string; cached_review: { id: string } | null }
type Task = { id?: string; report_id?: string; status: string; message: string; log?: string; reused?: boolean; result?: Result }

async function request<T>(path: string, body?: object): Promise<T> {
  const response = await fetch('/api/literature-reviews' + path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : undefined)
  const data = await response.json()
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : '请求失败，请检查本地服务')
  return data
}

const model = 'qwen3.7-flash'
const taskKey = 'literature-review-task'

export default function LiteratureReviewPanel() {
  const client = useQueryClient()
  const [selected, setSelected] = useState('')
  const [taskId, setTaskId] = useState(() => localStorage.getItem(taskKey) || '')
  const [notice, setNotice] = useState('')
  const [launched, setLaunched] = useState<Task | null>(null)
  const reports = useQuery({ queryKey: ['reviewReports'], queryFn: () => request<{ reports: Report[] }>('/reports'), retry: false })
  const list = reports.data?.reports || []
  const report = list.find(r => r.id === selected)
  useEffect(() => { if (!selected && list.length) setSelected(list[0].id) }, [list, selected])
  const result = useQuery({ queryKey: ['literatureResult', selected], queryFn: () => request<{ result: Result | null }>('/reports/' + encodeURIComponent(selected) + '/result'), enabled: !!selected, retry: false })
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
  const cached = result.data?.result
  const review = cached?.review
  const start = useMutation({ mutationFn: () => request<Task>('/start', { report_id: selected, model }),
    onSuccess: data => {
      setLaunched({ ...data, report_id: selected }); setNotice(data.message)
      if (data.id) { setTaskId(data.id); localStorage.setItem(taskKey, data.id) }
      client.invalidateQueries({ queryKey: ['literatureResult', selected] })
    }, onError: (error: Error) => setNotice(error.message) })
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
      <div className="flex flex-wrap gap-2 items-center text-xs text-zinc-400"><span>Obsidian 成果</span><ChevronRight className="w-3 h-3" /><span>选择报告</span><ChevronRight className="w-3 h-3" /><span>自动关联证据</span><ChevronRight className="w-3 h-3" /><span>审核与归档</span></div>
      {reports.error && <p role="alert" className="text-amber-300">{reports.error.message}</p>}
      <div className="grid md:grid-cols-[1.5fr_1fr] gap-4">
        <div><label htmlFor="review-report" className="block text-sm mb-2 text-zinc-300">待审报告</label>
          <select id="review-report" value={selected} disabled={busy || start.isPending} onChange={e => { setSelected(e.target.value); setNotice(''); setLaunched(null) }} className="w-full rounded-lg border border-white/10 bg-[#171717] p-3 text-sm text-zinc-200 focus:outline-none focus:border-cyan-400/50">
            {!list.length && <option value="">{reports.isLoading ? '正在读取报告…' : '暂无报告，请先在 AI-Researcher 生成文献综合'}</option>}
            {list.map(r => <option key={r.id} value={r.id}>{r.created_at?.replace('T', ' ').slice(0, 19)} · {r.title.split('\n')[0].slice(0, 46)}{r.cached_review ? ' · 已有审核' : ''}</option>)}
          </select></div>
        <div className="rounded-lg bg-[#171717] border border-white/[0.06] px-4 py-3"><div className="text-xs text-zinc-500">审核模型</div><div className="mt-1 text-sm text-zinc-200">{model}</div><p className="mt-1 text-xs text-zinc-500">只运行文献审核，不启动实验或 Docker。</p></div>
      </div>
      {report && <div className="rounded-lg border border-white/[0.06] bg-[#171717] p-4 space-y-3 text-xs">
        <div><span className="text-zinc-500">报告</span><p className="mt-1 text-zinc-300 break-all">{report.report_path}</p></div>
        <div><span className="text-zinc-500">已自动关联的证据摘录</span><p className="mt-1 text-zinc-300 break-all">{report.evidence_path}</p></div>
      </div>}
      <div className="flex flex-wrap gap-3 items-center">
        <Button onClick={() => start.mutate()} disabled={!selected || start.isPending || busy || result.isFetching}>{busy || start.isPending ? <Loader2 className="animate-spin" /> : cached ? <CheckCircle2 /> : <ClipboardCheck />}{busy ? '审核进行中' : cached ? '复用已有审核' : '开始审核'}</Button>
        <Button variant="outline" disabled={!selected} onClick={() => open('report')}><FolderOpen />报告目录</Button>
        {cached && <Button variant="outline" onClick={() => open('review')}><FolderOpen />审核目录</Button>}
        <span className={`text-xs ${cached ? 'text-emerald-300' : 'text-zinc-400'}`}>{cached ? '匹配到已有结果，本次无需调用模型' : '首次审核将调用模型并消耗 token；相同版本优先复用'}</span>
      </div>
      <div aria-live="polite">{(notice || current?.message) && <p className="rounded-lg border border-cyan-400/20 bg-cyan-400/5 p-3 text-sm text-cyan-100">{current?.message || notice}</p>}</div>
      {(task.error || result.error) && <p className="text-amber-300 text-sm">{task.error?.message || result.error?.message}</p>}
      {current?.log && <details className="rounded-lg border border-white/10 p-3 text-xs text-zinc-400"><summary className="cursor-pointer">运行日志</summary><pre className="mt-3 max-h-52 overflow-auto whitespace-pre-wrap">{current.log}</pre></details>}
      {review && <div className="space-y-4 pt-4 border-t border-white/[0.08]">
        <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="flex gap-2 items-center text-sm font-medium"><BookOpen className="w-4 h-4 text-cyan-300" />审核结果</h3><span className="text-xs text-amber-200">待作者确认 · 不代表学术审核通过</span></div>
        <p className="text-sm leading-7 text-zinc-300">{review.summary}</p>
        <div className="grid grid-cols-3 gap-3">{[['主要问题', review.major_concerns.length], ['局部修改', review.minor_comments.length], ['无法核验', review.not_assessable.length]].map(([label, count]) => <div key={label} className="rounded-lg border border-white/[0.06] bg-[#171717] p-3"><p className="text-xs text-zinc-500">{label}</p><p className="text-xl mt-1 text-zinc-200">{count}</p></div>)}</div>
        {[...review.major_concerns, ...review.minor_comments].map(issue => <details key={issue.id} className="rounded-lg bg-[#171717] border border-white/[0.07] p-4"><summary className="cursor-pointer text-sm leading-6 text-zinc-200"><span className="text-cyan-300 mr-2">{issue.id}</span>{issue.concern}</summary><div className="mt-3 space-y-3 text-xs leading-6 text-zinc-400"><p className="border-l-2 border-cyan-300/30 pl-3 text-zinc-300">{issue.claim_quote}</p><p>文稿位置：{issue.claim_pointer}</p><p>证据位置：{issue.evidence_pointer}</p><p className="text-emerald-200">修订标准：{issue.resolution_test}</p></div></details>)}
        <div className="rounded-lg bg-[#171717] border border-white/[0.06] p-4"><h4 className="text-sm text-zinc-300 mb-2">建议修订顺序</h4><ol className="list-decimal pl-5 text-sm leading-7 text-zinc-400">{review.revision_order.map((text, i) => <li key={i}>{text}</li>)}</ol></div>
        <details className="text-xs text-zinc-400"><summary className="cursor-pointer flex gap-2 items-center"><CircleAlert className="w-4 h-4" />无法核验与审阅边界</summary><ul className="mt-2 list-disc pl-5 leading-7">{[...review.not_assessable, ...review.limitations].map((text, i) => <li key={i}>{text}</li>)}</ul></details>
        <p className="text-xs text-zinc-500 break-all">保存位置：{cached?.path}</p>
      </div>}
    </div>
  </section>
}
