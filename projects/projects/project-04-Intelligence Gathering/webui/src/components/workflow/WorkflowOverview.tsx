import WorkflowControls from './WorkflowControls'
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { ArrowRight, CheckCircle2, CircleAlert, Copy, FileText, RefreshCw, Route } from 'lucide-react'
import { Button } from '@/components/ui/button'

type Quality = { state: string; source_warnings: string[]; major_count: number; minor_count: number; claim_count: number; checked_claim_count: number; author_confirmed: boolean }
const qualityLabels: Record<string, string> = { source_attention: "来源告警待修正", pending_review: "待逐主张审核", incomplete_review: "审核尚未逐条覆盖主张", revision_required: "审核有待修订事项", pending_author_confirmation: "待作者确认", author_confirmed: "作者已确认" }
type Report = { quality: Quality; id: string; title: string; created_at: string; valid: boolean; current: boolean; reviewed: boolean; review_path: string | null; path: string }
type Snapshot = { checked_at: string; root: string; next_action: string; read_only: boolean; model_calls: number;
  counts: { papers: number; reading: number; ready: number; unmarked: number; pending_pdf: number; reports: number; reviewed_reports: number };
  reference: { status: string; selected_count: number; added: string[]; modified: string[]; removed: string[]; path: string };
  notes: { path: string; title: string; type: string; ready: boolean; status: string }[];
  pending_pdfs: { name: string; path: string }[]; reports: Report[]; warnings: string[]; commands: Record<string, string> }

const actions: Record<string, { title: string; description: string }> = {
  continue_reading: { title: '继续阅读审核', description: '在 Agent-IFC 扫描 PDF 收件箱，完成论文卡审核后，再纳入证据包。' },
  export_reference: { title: '更新 Reference 证据包', description: '已审核来源与现有证据包尚未同步。先导出，再生成文献综合。' },
  generate_synthesis: { title: '生成新的文献综合', description: '证据包已就绪，但尚无匹配当前证据包的最新报告。打开 AI-Researcher，选择 Obsidian Evidence-Grounded Ideation。' },
  review_report: { title: '审核最新报告', description: '已有当前证据包的文献综合，可进入 AI-Scientist-v2 审核页面。进入页面不会自动调用模型。' },
  view_review: { title: '查看已有审核', description: '当前报告已有关联审核，直接查看意见和保存目录，无需重复调用模型。' },
  resolve_quality: { title: '先修正报告质量问题', description: '来源告警、未覆盖的主张或审核意见尚未关闭。生成完成和已有审核均不代表内容通过。' },
  inspect_report: { title: '检查报告文件', description: '最新报告与保存的哈希不一致。请先确认是否有手工修改，暂不将它标为当前有效成果。' },
}

export default function WorkflowOverview({ onReview, onPapers, onResearch }: { onReview: (id: string) => void; onPapers: () => void; onResearch: () => void }) {
  const [copied, setCopied] = useState('')
  const query = useQuery({ queryKey: ['workflowOverview'], queryFn: async (): Promise<Snapshot> => {
    const response = await fetch('/api/workflow/overview'); const data = await response.json()
    if (!response.ok) throw new Error(data.detail || '读取流程状态失败')
    return data
  }, retry: false, refetchInterval: 30000 })
  const data = query.data
  const action = actions[data?.next_action || 'continue_reading']
  async function copy(text: string) { try { await navigator.clipboard.writeText(text); setCopied('指令已复制，请在 CMD 中运行') } catch { setCopied('复制失败，请手动选中下方指令') } }
  const refLabels: Record<string, string> = { current: '已同步', outdated: '需要更新', missing: '尚未导出', invalid: '完整性异常' }
  return <div className="max-w-5xl mx-auto px-6 py-10 space-y-6">
    <section className="rounded-xl border border-cyan-400/20 bg-cyan-400/5 p-5 flex flex-wrap items-center justify-between gap-4"><div><h2 className="font-medium">准备原创研究：先明确问题，再设计方案</h2><p className="text-sm text-zinc-400 mt-2">使用通过原文核验的主张比较候选问题，记录创新性检索，并形成可证伪的实验前方案。</p></div><Button variant="outline" onClick={onResearch}>研究问题与方案<ArrowRight /></Button></section>
    <div className="flex flex-wrap items-start justify-between gap-4"><div><h1 className="flex items-center gap-3 text-xl font-semibold"><Route className="w-6 h-6 text-cyan-300" />研究流程总览</h1><p className="mt-2 text-sm text-zinc-500">从论文导入到文献综合与审核，查看当前进度，找到下一步。</p></div><Button variant="outline" disabled={query.isFetching} onClick={() => query.refetch()}><RefreshCw className={query.isFetching ? 'animate-spin' : ''} />刷新状态</Button></div>
    {query.error && <div role="alert" className="rounded-xl border border-amber-400/20 bg-amber-400/5 p-5 text-amber-200">{query.error.message}</div>}
    {!data && query.isLoading && <p className="text-zinc-400">正在读取本地流程记录…</p>}
    {data && <>
      <section className="rounded-xl border border-cyan-400/20 bg-cyan-400/5 p-5"><div className="flex flex-wrap items-start justify-between gap-4"><div className="max-w-2xl"><p className="text-xs text-cyan-300">建议下一步</p><h2 className="mt-2 text-lg font-medium">{action.title}</h2><p className="mt-2 text-sm leading-6 text-zinc-400">{action.description}</p></div>
        {['view_review', 'review_report', 'resolve_quality'].includes(data.next_action) && data.reports[0] && <Button onClick={() => onReview(data.reports[0].id)}>{data.next_action === 'view_review' ? '查看审核意见' : '进入审核'}<ArrowRight /></Button>}
        {data.next_action === 'continue_reading' && <Button onClick={onPapers}>查看论文清单<ArrowRight /></Button>}
      </div>
      {data.commands[data.next_action] && <div className="mt-4 rounded-lg bg-[#171717] border border-white/10 p-4"><div className="flex items-center justify-between gap-3"><span className="text-xs text-zinc-500">CMD 指令 · 仅展示，不自动执行</span><Button size="sm" variant="ghost" onClick={() => copy(data.commands[data.next_action])}><Copy />复制</Button></div><pre className="mt-2 text-xs whitespace-pre-wrap break-all text-zinc-300">{data.commands[data.next_action]}</pre><p className="mt-2 text-xs text-emerald-300" aria-live="polite">{copied}</p></div>}
      <p className="mt-4 text-xs text-zinc-500">状态检查只读取文件；启动与证据包更新需点击下方按钮。多个环节可以同时有待办，下面各阶段分别列出。</p></section>
      <WorkflowControls />
      <section className="grid sm:grid-cols-2 lg:grid-cols-5 gap-3">
        {[
          ['PDF 导入', `${data.counts.pending_pdf} 份未关联论文卡`, '以 PDF 内容哈希与论文卡来源匹配'],
          ['阅读审核', `${data.counts.reading} 篇待完成`, `${data.counts.papers} 篇论文卡 · ${data.counts.unmarked} 份已审核笔记尚未启用下游使用`],
          ['Reference', refLabels[data.reference.status] || '未知', `${data.reference.selected_count} 份来源 · 当前可选 ${data.counts.ready} 份`],
          ['文献综合', `${data.counts.reports} 份报告`, data.reports[0]?.current ? '最新报告匹配当前证据包' : '需要检查最新证据与报告的对应关系'],
          ['写作审核', `${data.counts.reviewed_reports} 份报告已有审核`, '按报告、证据、模型与指令匹配'],
        ].map(([title, value, detail], i) => <div key={title} className="rounded-xl border border-white/[0.08] bg-[#202020] p-4"><span className="text-xs text-cyan-300">0{i + 1} · {title}</span><p className="mt-3 text-sm font-medium text-zinc-200">{value}</p><p className="mt-2 text-xs leading-5 text-zinc-500">{detail}</p></div>)}
      </section>
      {(data.reference.added.length + data.reference.modified.length + data.reference.removed.length > 0) && <section className="rounded-xl border border-white/[0.08] bg-[#202020] p-5"><h2 className="font-medium">证据包变化</h2>{[['新增', data.reference.added], ['修改', data.reference.modified], ['移除', data.reference.removed]].map(([label, paths]) => <div key={label as string} className="mt-3 text-sm"><span className="text-zinc-400">{label as string}：{(paths as string[]).length}</span><ul className="mt-1 text-xs text-zinc-500 break-all">{(paths as string[]).map(path => <li key={path} className="py-1">{path}</li>)}</ul></div>)}</section>}
      <section className="rounded-xl border border-white/[0.08] bg-[#202020] p-5"><h2 className="flex gap-2 items-center font-medium"><FileText className="w-4 h-4 text-cyan-300" />文献综合与审核记录</h2><p className="mt-2 text-xs text-zinc-500">旧报告保留可查看；已有审核不意味着报告已覆盖最新加入的论文。</p><div className="mt-4 divide-y divide-white/[0.06]">
        {!data.reports.length && <p className="text-sm text-zinc-500">尚无生成的报告。</p>}
        {data.reports.map(report => <div key={report.id} className="py-4 space-y-2"><div className="flex flex-wrap gap-3 justify-between items-start"><div className="min-w-0 flex-1"><p className="text-sm leading-6 text-zinc-200">{report.title.split('\n')[0]}</p><p className="mt-1 text-xs text-zinc-500 break-all">{report.created_at?.replace('T', ' ')} · {report.id}</p></div><Button size="sm" variant="outline" disabled={!report.valid} onClick={() => onReview(report.id)}>{report.reviewed ? '查看审核' : '进入审核'}<ArrowRight /></Button></div><div className="flex flex-wrap gap-2 text-xs"><span className={`rounded px-2 py-1 ${report.current ? 'text-emerald-300 bg-emerald-400/10' : 'text-amber-200 bg-amber-400/10'}`}>{!report.valid ? '文件哈希异常' : report.current ? '匹配当前证据包' : '历史版本／证据有变化'}</span><span className="rounded px-2 py-1 bg-white/5 text-zinc-400">{report.reviewed ? '已有审核记录' : '尚无匹配审核'}</span><span className="rounded px-2 py-1 bg-amber-400/10 text-amber-200">{qualityLabels[report.quality.state] || report.quality.state} · 来源告警 {report.quality.source_warnings.length} · 主要问题 {report.quality.major_count} · 局部问题 {report.quality.minor_count}</span></div></div>)}
      </div></section>
      <section className="rounded-xl border border-white/[0.08] bg-[#202020] p-5"><div className="flex flex-wrap items-center justify-between gap-3"><h2 className="font-medium">论文状态</h2><Button variant="ghost" size="sm" onClick={onPapers}>论文发现与导入<ArrowRight /></Button></div><div className="mt-3 divide-y divide-white/[0.06] max-h-80 overflow-auto">{data.notes.filter(n => n.type === 'paper').map(note => <div key={note.path} className="py-3 flex justify-between items-start gap-4"><p className="text-sm leading-6 text-zinc-300">{note.title}</p><span className={`shrink-0 text-xs mt-1 ${note.ready ? 'text-emerald-300' : 'text-zinc-500'}`}>{note.ready ? '已审核 · 可入证据包' : note.status === 'reviewed' ? '已审核 · 未启用导出' : '阅读审核待完成'}</span></div>)}</div>
        {data.pending_pdfs.length > 0 && <details className="mt-4 text-xs text-zinc-400"><summary className="cursor-pointer">未关联论文卡的 PDF（{data.pending_pdfs.length}）</summary><ul className="mt-2 space-y-2 break-all">{data.pending_pdfs.map(pdf => <li key={pdf.path}>{pdf.name}</li>)}</ul><p className="mt-3">请在 Agent-IFC 点击「扫描 PDF 收件箱…」。本页不会自动开始分析。</p></details>}
      </section>
      {data.warnings.length > 0 && <section className="rounded-xl border border-amber-300/20 bg-amber-300/5 p-5"><h2 className="flex gap-2 text-sm text-amber-200"><CircleAlert className="w-4 h-4" />状态检查提示</h2><ul className="mt-2 space-y-2 text-xs text-zinc-400 break-all">{data.warnings.map((warning, i) => <li key={i}>{warning}</li>)}</ul></section>}
      <p className="text-xs text-zinc-500 break-all flex gap-2 items-center"><CheckCircle2 className="w-3 h-3 shrink-0" />检查时间：{new Date(data.checked_at).toLocaleString('zh-CN')} · 每 30 秒刷新 · {data.root}</p>
    </>}
  </div>
}
