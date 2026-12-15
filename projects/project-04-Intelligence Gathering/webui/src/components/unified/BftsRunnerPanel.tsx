import { useEffect, useState } from 'react'
import {
  ArrowRight,
  Cpu,
  ExternalLink,
  Loader2,
  Play,
  RefreshCw,
  Terminal,
  Trash2,
  XCircle,
} from 'lucide-react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import {
  scientistApi,
  unifiedApi,
  type BaseProjectRecommendation,
  type IdeaFile,
  type ProductionTask,
  type ResearchPipeline,
  type UnifiedExperiment,
} from '@/lib/api'

interface BftsRunnerPanelProps {
  activePipeline?: ResearchPipeline | null
  onSendToPaper?: (exp: UnifiedExperiment) => void
}

export function BftsRunnerPanel({ activePipeline, onSendToPaper }: BftsRunnerPanelProps) {
  const queryClient = useQueryClient()
  const [ideaFile, setIdeaFile] = useState(activePipeline?.stage3_idea?.idea_file || '')
  const [ideaIdx, setIdeaIdx] = useState(activePipeline?.stage3_idea?.idea_idx || 0)
  const [mode, setMode] = useState<'experiment' | 'full'>('experiment')
  const [baseProject, setBaseProject] = useState<BaseProjectRecommendation | null>(null)
  const [selectedTask, setSelectedTask] = useState('')

  const preflightQuery = useQuery({
    queryKey: ['scientistPreflight'],
    queryFn: async () => (await scientistApi.preflight()).data,
    refetchInterval: 15000,
  })
  const ideasQuery = useQuery({
    queryKey: ['scientistIdeas'],
    queryFn: async () => (await scientistApi.ideas()).data,
  })
  const recsQuery = useQuery({
    queryKey: ['ideaRecommendations', ideaFile, ideaIdx],
    queryFn: async () => (await scientistApi.ideaRecommendations(ideaFile, ideaIdx)).data,
    enabled: false,
    retry: 1,
  })
  const tasksQuery = useQuery({
    queryKey: ['scientistTasks'],
    queryFn: async () => (await scientistApi.productionTasks()).data.tasks,
    refetchInterval: 4000,
  })
  const logQuery = useQuery({
    queryKey: ['scientistLog', selectedTask],
    queryFn: async () => (await scientistApi.productionLog(selectedTask)).data.log,
    enabled: Boolean(selectedTask),
    refetchInterval: 4000,
  })

  useEffect(() => {
    if (activePipeline?.stage3_idea?.idea_file && !ideaFile) {
      setIdeaFile(activePipeline.stage3_idea.idea_file)
      setIdeaIdx(activePipeline.stage3_idea.idea_idx || 0)
    }
  }, [activePipeline?.stage3_idea?.idea_file, activePipeline?.stage3_idea?.idea_idx, ideaFile])

  const launch = useMutation({
    mutationFn: () =>
      scientistApi.startProduction({
        idea_file: ideaFile,
        idea_idx: ideaIdx,
        mode,
        attempt_id: 1,
        base_project: baseProject?.url || '',
      }),
    onSuccess: (res) => {
      toast.success(`已启动 AI-Scientist-v2 BFTS 任务：${res.data.candidate_title}`)
      setSelectedTask(res.data.id)
      queryClient.invalidateQueries({ queryKey: ['scientistTasks'] })
    },
    onError: (err: unknown) => {
      const detail = (err as { response?: { data?: { detail?: string } }; message?: string })
        ?.response?.data?.detail
      toast.error(`启动失败：${detail || '请先检查上方 BFTS 工作区诊断并初始化'}`)
    },
  })

  const cancelTask = useMutation({
    mutationFn: (id: string) => scientistApi.cancelProductionTask(id),
    onSuccess: () => {
      toast.success('已请求取消 BFTS 任务')
      queryClient.invalidateQueries({ queryKey: ['scientistTasks'] })
    },
  })

  const deleteTask = useMutation({
    mutationFn: (id: string) => scientistApi.deleteProductionTask(id),
    onSuccess: (_, id) => {
      if (selectedTask === id) setSelectedTask('')
      toast.success('已删除任务记录')
      queryClient.invalidateQueries({ queryKey: ['scientistTasks'] })
    },
  })

  const importBftsMutation = useMutation({
    mutationFn: (taskId: string) => unifiedApi.importBftsTask(taskId),
    onSuccess: (res) => {
      const metricCount = Object.keys(res.data.evidence || {}).length
      toast.success(`已从 BFTS 回流 ${metricCount} 项实验指标至统一证据库，正在跳转论文中心`)
      queryClient.invalidateQueries({ queryKey: ['unifiedExperiments'] })
      queryClient.invalidateQueries({ queryKey: ['activePipeline'] })
      queryClient.invalidateQueries({ queryKey: ['unifiedDashboard'] })
      onSendToPaper?.(res.data)
    },
    onError: (err: unknown) => {
      const detail = (err as { response?: { data?: { detail?: string } }; message?: string })
        ?.response?.data?.detail
      toast.error(`导入 BFTS 产物失败：${detail || '请确认任务记录存在'}`)
    },
  })

  const files: IdeaFile[] = ideasQuery.data?.files || []
  const selectedIdeas = files.find((f) => f.file === ideaFile)?.ideas || []
  const tasks: ProductionTask[] = tasksQuery.data || []

  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
      {/* Left 5 cols: BFTS Launcher (clean, no duplicate Idea generator!) */}
      <section className="xl:col-span-5 rounded-2xl border border-white/[0.08] bg-[#0d1323]/80 p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <Cpu className="w-4 h-4 text-indigo-300" />
            AI-Scientist-v2 BFTS 任务启动器
          </h2>
          <span
            className={`rounded-full px-2.5 py-0.5 text-[11px] border ${
              preflightQuery.data?.ready
                ? 'border-emerald-400/30 bg-emerald-500/15 text-emerald-300'
                : 'border-amber-400/30 bg-amber-500/15 text-amber-200'
            }`}
          >
            {preflightQuery.data?.ready ? '预检通过' : '需先初始化上方工作区'}
          </span>
        </div>

        <p className="text-xs leading-5 text-slate-400">
          自动复用「03 灵感构思」生成的 Idea JSON 文件，并在启动子进程时透传「大模型 API 配置中心」的环境变量，调用{' '}
          <code className="text-indigo-200">project-02-ai-scientist-v2/launch_scientist_bfts.py</code>。
        </p>

        <div className="space-y-3">
          <div className="space-y-1.5">
            <label className="text-xs font-medium text-slate-300">选择 Idea JSON 文件（来自阶段 03）</label>
            <select
              value={ideaFile}
              onChange={(e) => {
                setIdeaFile(e.target.value)
                setIdeaIdx(0)
                setBaseProject(null)
              }}
              className="w-full h-10 rounded-xl border border-white/10 bg-slate-950/75 px-3 text-sm text-white outline-none focus:border-indigo-400/60"
            >
              <option value="">请选择已保存的 Idea 文件</option>
              {files.map((item) => (
                <option key={item.file} value={item.file}>
                  {item.name.replace(/\.json$/, '')} · {item.count} 个想法
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-medium text-slate-300">具体研究想法</label>
            <select
              value={ideaIdx}
              onChange={(e) => setIdeaIdx(Number(e.target.value))}
              disabled={!ideaFile}
              className="w-full h-10 rounded-xl border border-white/10 bg-slate-950/75 px-3 text-sm text-white outline-none disabled:opacity-40"
            >
              {selectedIdeas.map((idea) => (
                <option key={idea.index} value={idea.index}>
                  #{idea.index + 1} · {idea.title || idea.name}
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-medium text-slate-300">运行模式</label>
            <div className="grid grid-cols-2 gap-2">
              {[
                { id: 'experiment' as const, label: '仅运行实验搜索', desc: '跳过 PDF 写作' },
                { id: 'full' as const, label: '实验 + 写作 + 审稿', desc: '完整 BFTS 链路' },
              ].map((m) => (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => setMode(m.id)}
                  className={`rounded-xl border p-3 text-left transition-all ${
                    mode === m.id
                      ? 'border-indigo-400/50 bg-indigo-500/15 text-white'
                      : 'border-white/[0.07] bg-slate-950/60 text-slate-400'
                  }`}
                >
                  <p className="text-xs font-semibold">{m.label}</p>
                  <p className="text-[10px] text-slate-400 mt-0.5">{m.desc}</p>
                </button>
              ))}
            </div>
          </div>

          {/* Optional GitHub baseline recommendation */}
          <div className="rounded-xl border border-white/[0.07] bg-slate-950/50 p-3.5 space-y-2.5">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-medium text-slate-300">可选：GitHub 基础项目（Framework Mode）</span>
              <button
                type="button"
                onClick={() => recsQuery.refetch()}
                disabled={!ideaFile || recsQuery.isFetching}
                className="inline-flex items-center gap-1 text-[11px] text-cyan-300 hover:text-cyan-200 disabled:opacity-40"
              >
                <RefreshCw className={`w-3 h-3 ${recsQuery.isFetching ? 'animate-spin' : ''}`} />
                检索匹配仓库
              </button>
            </div>
            {baseProject && (
              <div className="flex items-center justify-between rounded-lg bg-indigo-500/15 border border-indigo-400/25 px-2.5 py-1.5 text-xs">
                <span className="text-indigo-200 truncate">{baseProject.full_name}</span>
                <button type="button" onClick={() => setBaseProject(null)} className="text-slate-400 hover:text-white text-[11px]">
                  清除
                </button>
              </div>
            )}
            {recsQuery.data?.repositories?.length ? (
              <div className="space-y-1.5 max-h-36 overflow-auto">
                {recsQuery.data.repositories.slice(0, 5).map((repo) => (
                  <div
                    key={repo.url}
                    className="flex items-center justify-between gap-2 rounded-lg bg-white/[0.03] px-2.5 py-1.5 text-xs"
                  >
                    <a
                      href={repo.url}
                      target="_blank"
                      rel="noreferrer"
                      className="text-cyan-200 hover:underline truncate flex items-center gap-1"
                    >
                      {repo.full_name}
                      <ExternalLink className="w-3 h-3 shrink-0" />
                    </a>
                    <button
                      type="button"
                      onClick={() => setBaseProject(repo)}
                      className="shrink-0 text-[11px] text-indigo-300 hover:text-indigo-200"
                    >
                      选用
                    </button>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-[11px] text-slate-500">
                {recsQuery.data?.warning || '选中 Idea 后可自动匹配公开 Python 仓库作为实验基线。'}
              </p>
            )}
          </div>

          <button
            type="button"
            onClick={() => launch.mutate()}
            disabled={!ideaFile || !preflightQuery.data?.ready || launch.isPending}
            className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-indigo-500 to-violet-500 py-3 text-sm font-semibold text-white shadow-lg shadow-indigo-500/20 hover:opacity-95 disabled:opacity-40"
          >
            {launch.isPending ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
            启动 AI-Scientist-v2 BFTS 实验
          </button>
        </div>
      </section>

      {/* Right 7 cols: BFTS Task Queue & Live Logs */}
      <section className="xl:col-span-7 rounded-2xl border border-white/[0.08] bg-[#0d1323]/80 p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-white">BFTS 生产任务与运行日志</h2>
          <span className="text-xs text-slate-500">共 {tasks.length} 条任务</span>
        </div>

        {tasks.length ? (
          <div className="space-y-2 max-h-60 overflow-auto">
            {tasks.map((task) => (
              <div
                key={task.id}
                className={`rounded-xl border p-3 flex items-center justify-between gap-3 ${
                  selectedTask === task.id
                    ? 'border-indigo-400/50 bg-indigo-500/15'
                    : 'border-white/[0.06] bg-slate-950/60'
                }`}
              >
                <button
                  type="button"
                  onClick={() => setSelectedTask(task.id)}
                  className="text-left min-w-0 flex-1"
                >
                  <p className="text-xs font-semibold text-white truncate">{task.candidate_title}</p>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    模式：{task.mode} · 状态：{task.status} · {task.created_at}
                  </p>
                </button>
                <div className="flex items-center gap-1.5 shrink-0">
                  {(task.status === 'queued' || task.status === 'running') ? (
                    <button
                      type="button"
                      onClick={() => cancelTask.mutate(task.id)}
                      className="rounded-lg border border-rose-400/30 px-2 py-1 text-[11px] text-rose-300 hover:bg-rose-500/15"
                    >
                      <XCircle className="w-3.5 h-3.5" />
                    </button>
                  ) : (
                    <>
                      <button
                        type="button"
                        onClick={() => importBftsMutation.mutate(task.id)}
                        disabled={importBftsMutation.isPending}
                        className="inline-flex items-center gap-1 rounded-lg bg-rose-500/20 border border-rose-400/35 px-2.5 py-1 text-[11px] font-medium text-rose-200 hover:bg-rose-500/30 disabled:opacity-50"
                        title="自动提取 BFTS 实验指标转为 result_evidence.json 并进入 05 论文核验"
                      >
                        导入 05 写论文
                        <ArrowRight className="w-3 h-3" />
                      </button>
                      <button
                        type="button"
                        onClick={() => deleteTask.mutate(task.id)}
                        className="rounded-lg border border-white/10 p-1.5 text-slate-400 hover:text-rose-300"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </>
                  )}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="rounded-xl border border-dashed border-white/10 p-6 text-center text-xs text-slate-500">
            暂无 BFTS 生产任务。若想在无外部数据集/LaTeX 的情况下快速跑通全流程，推荐使用左侧「本地自动实验沙箱」页签中的「课题全链路实测」。
          </div>
        )}

        <div className="space-y-1.5">
          <div className="flex items-center gap-1.5 text-xs text-slate-400">
            <Terminal className="w-3.5 h-3.5 text-indigo-300" />
            BFTS 子进程实时日志
          </div>
          <pre className="h-56 overflow-auto rounded-xl border border-white/[0.06] bg-[#05080f] p-3.5 font-mono text-[11px] leading-5 text-indigo-200/90 whitespace-pre-wrap">
            {selectedTask ? logQuery.data || '读取日志中...' : '请选择一条 BFTS 任务查看日志。'}
          </pre>
        </div>
      </section>
    </div>
  )
}
