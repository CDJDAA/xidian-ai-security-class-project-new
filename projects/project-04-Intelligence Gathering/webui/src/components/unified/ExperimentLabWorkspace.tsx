import { useEffect, useState } from 'react'
import {
  AlertTriangle,
  ArrowRight,
  BarChart3,
  CheckCircle2,
  ChevronDown,
  Code2,
  Cpu,
  FlaskConical,
  Loader2,
  Play,
  RefreshCw,
  Settings2,
  Sparkles,
  Terminal,
  Trash2,
  Wrench,
  XCircle,
} from 'lucide-react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import {
  scientistApi,
  unifiedApi,
  type ExperimentPreset,
  type GeneratedIdea,
  type ResearchPipeline,
  type UnifiedExperiment,
} from '@/lib/api'
import { BftsRunnerPanel } from '@/components/unified/BftsRunnerPanel'

export interface HandedOffIdea {
  title: string
  hypothesis?: string
  abstract?: string
  experiments?: string
  related_work?: string
  risks?: string
  idea_file?: string
  idea_idx?: number
  raw?: GeneratedIdea | Record<string, unknown>
}

interface ExperimentLabWorkspaceProps {
  activePipeline?: ResearchPipeline | null
  handedOffIdea: HandedOffIdea | null
  initialExpId?: string
  onSendToPaper: (exp: UnifiedExperiment) => void
  onOpenSettings?: () => void
}

export function ExperimentLabWorkspace({
  activePipeline,
  handedOffIdea,
  initialExpId,
  onSendToPaper,
  onOpenSettings,
}: ExperimentLabWorkspaceProps) {
  const queryClient = useQueryClient()
  const persistedIdea = activePipeline?.stage3_idea
  const effectiveIdea: HandedOffIdea | null =
    handedOffIdea ||
    (persistedIdea
      ? {
          title: persistedIdea.title,
          hypothesis: persistedIdea.hypothesis,
          abstract: persistedIdea.abstract,
          experiments: persistedIdea.experiments,
          related_work: persistedIdea.related_work,
          risks: persistedIdea.risks,
          idea_file: persistedIdea.idea_file,
          idea_idx: persistedIdea.idea_idx,
        }
      : null)

  const [mode, setMode] = useState<'sandbox' | 'bfts'>('sandbox')
  const [showEnvPanel, setShowEnvPanel] = useState(false)
  const [preset, setPreset] = useState<ExperimentPreset['id']>('pipeline_end2end_eval')
  const [title, setTitle] = useState(
    effectiveIdea?.title || '课题全链路实测 · 融合 P04 语料 + P03 防护 + P01 核验'
  )
  const [useAiCodegen, setUseAiCodegen] = useState(false)
  const [script, setScript] = useState('')
  const [scriptMethod, setScriptMethod] = useState('')
  const [selectedExpId, setSelectedExpId] = useState(initialExpId || '')

  const presetsQuery = useQuery({
    queryKey: ['unifiedExperimentPresets'],
    queryFn: async () => (await unifiedApi.experimentPresets()).data.presets,
  })

  const envStatusQuery = useQuery({
    queryKey: ['experimentEnvStatus'],
    queryFn: async () => (await unifiedApi.experimentEnvStatus()).data,
    refetchInterval: 20000,
  })

  const initBftsMutation = useMutation({
    mutationFn: () => unifiedApi.initBftsWorkspace(),
    onSuccess: (res) => {
      const dirs = res.data.created_dirs.length
      toast.success(
        dirs > 0 || res.data.created_resources
          ? `已初始化 BFTS 工作区（新建 ${dirs} 个目录${res.data.created_resources ? '与 resources.json' : ''}）`
          : 'BFTS 基础工作区目录已完备'
      )
      queryClient.invalidateQueries({ queryKey: ['experimentEnvStatus'] })
      queryClient.invalidateQueries({ queryKey: ['scientistPreflight'] })
      queryClient.invalidateQueries({ queryKey: ['scientistOverview'] })
    },
    onError: () => toast.error('初始化 BFTS 工作区失败'),
  })

  const experimentsQuery = useQuery({
    queryKey: ['unifiedExperiments'],
    queryFn: async () => (await unifiedApi.listExperiments()).data.experiments,
    refetchInterval: 3000,
  })

  const detailQuery = useQuery({
    queryKey: ['unifiedExperimentDetail', selectedExpId],
    queryFn: async () => (await unifiedApi.getExperiment(selectedExpId)).data,
    enabled: Boolean(selectedExpId),
    refetchInterval: (query) => {
      const st = query.state.data?.status
      return st === 'queued' || st === 'running' ? 1500 : false
    },
  })

  const ideasQuery = useQuery({
    queryKey: ['scientistIdeasForExp'],
    queryFn: async () => (await scientistApi.ideas()).data.files,
  })

  const previewMutation = useMutation({
    mutationFn: (opts?: { nextPreset?: ExperimentPreset['id']; nextTitle?: string }) => {
      const targetPreset = opts?.nextPreset || preset
      return unifiedApi.previewScript({
        preset: targetPreset,
        idea_title: opts?.nextTitle || title,
        hypothesis: effectiveIdea?.hypothesis || '',
        experiments_plan: effectiveIdea?.experiments || '',
        use_ai_codegen: useAiCodegen,
      })
    },
    onSuccess: (res) => {
      setScript(res.data.script)
      setScriptMethod(res.data.method)
    },
    onError: () => toast.error('生成实验脚本失败'),
  })

  const runMutation = useMutation({
    mutationFn: () =>
      unifiedApi.runExperiment({
        title,
        preset,
        script,
        idea_file: effectiveIdea?.idea_file || '',
        idea_idx: effectiveIdea?.idea_idx || 0,
        idea_snapshot: effectiveIdea
          ? {
              Title: effectiveIdea.title,
              'Short Hypothesis': effectiveIdea.hypothesis || '',
              Abstract: effectiveIdea.abstract || '',
              Experiments: effectiveIdea.experiments || '',
              'Related Work': effectiveIdea.related_work || '',
              'Risk Factors and Limitations': effectiveIdea.risks || '',
            }
          : { Title: title },
      }),
    onSuccess: (res) => {
      toast.success(`已启动自动实验并关联至当前课题：${res.data.title}`)
      setSelectedExpId(res.data.id)
      queryClient.invalidateQueries({ queryKey: ['unifiedExperiments'] })
      queryClient.invalidateQueries({ queryKey: ['unifiedDashboard'] })
      queryClient.invalidateQueries({ queryKey: ['activePipeline'] })
    },
    onError: () => toast.error('启动实验失败'),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => unifiedApi.deleteExperiment(id),
    onSuccess: (_, id) => {
      if (selectedExpId === id) setSelectedExpId('')
      queryClient.invalidateQueries({ queryKey: ['unifiedExperiments'] })
      queryClient.invalidateQueries({ queryKey: ['unifiedDashboard'] })
      toast.success('已删除实验记录')
    },
  })

  useEffect(() => {
    if (effectiveIdea?.title) {
      setTitle(effectiveIdea.title)
      previewMutation.mutate({ nextPreset: preset, nextTitle: effectiveIdea.title })
    } else if (!script) {
      previewMutation.mutate({ nextPreset: preset, nextTitle: title })
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [effectiveIdea?.title])

  useEffect(() => {
    if (initialExpId) {
      setSelectedExpId(initialExpId)
    } else if (!selectedExpId && activePipeline?.stage4_experiment?.experiment_id) {
      setSelectedExpId(activePipeline.stage4_experiment.experiment_id)
    } else if (!selectedExpId && experimentsQuery.data?.length) {
      setSelectedExpId(experimentsQuery.data[0].id)
    }
  }, [initialExpId, activePipeline?.stage4_experiment?.experiment_id, experimentsQuery.data, selectedExpId])

  useEffect(() => {
    if (detailQuery.data?.status === 'completed') {
      queryClient.invalidateQueries({ queryKey: ['activePipeline'] })
    }
  }, [detailQuery.data?.status, queryClient])

  const activeExp = detailQuery.data || experimentsQuery.data?.find((e) => e.id === selectedExpId)
  const evidenceEntries = Object.entries(activeExp?.evidence || {})
  const maxChartVal = Math.max(
    100,
    ...(activeExp?.chart || []).map((pt) => Number(pt.value) || 0)
  )

  return (
    <div className="max-w-7xl mx-auto space-y-6 pb-12">
      {/* Header + Mode Switch */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl bg-violet-500/15 border border-violet-400/25 flex items-center justify-center">
            <FlaskConical className="w-5 h-5 text-violet-300" />
          </div>
          <div>
            <h1 className="text-xl font-semibold text-white">自动实验实验室</h1>
            <p className="text-xs text-slate-400 mt-0.5">
              支持一键执行本地可复现安全实验沙箱（自动产出 Project 01 证据清单）及 Project 02 AI-Scientist-v2 BFTS 树搜索
            </p>
          </div>
        </div>

        <div className="inline-flex rounded-xl border border-white/[0.08] bg-slate-950/70 p-1">
          <button
            type="button"
            onClick={() => setMode('sandbox')}
            className={`flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-medium transition-all ${
              mode === 'sandbox'
                ? 'bg-violet-500/20 text-violet-200 border border-violet-400/30'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <Play className="w-3.5 h-3.5" />
            本地自动实验沙箱
          </button>
          <button
            type="button"
            onClick={() => setMode('bfts')}
            className={`flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-medium transition-all ${
              mode === 'bfts'
                ? 'bg-indigo-500/20 text-indigo-200 border border-indigo-400/30'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <Cpu className="w-3.5 h-3.5" />
            AI-Scientist-v2 BFTS 引擎
          </button>
        </div>
      </div>

      {/* External Conditions & Mode Readiness Panel */}
      {envStatusQuery.data && (
        <section className="rounded-2xl border border-white/[0.08] bg-[#0d1323]/80 backdrop-blur-md overflow-hidden">
          <div className="px-5 py-3.5 flex flex-wrap items-center justify-between gap-3 border-b border-white/[0.06]">
            <button
              type="button"
              onClick={() => setShowEnvPanel((v) => !v)}
              className="flex items-center gap-2 text-left"
            >
              <Wrench className="w-4 h-4 text-cyan-300" />
              <span className="text-sm font-semibold text-white">实验运行条件与外部依赖诊断</span>
              <span className="rounded-full bg-emerald-500/15 border border-emerald-400/25 px-2 py-0.5 text-[10px] text-emerald-300">
                本地沙箱：{envStatusQuery.data.sandbox.ready ? '即开即用' : '待修复'}
              </span>
              <span
                className={`rounded-full px-2 py-0.5 text-[10px] border ${
                  envStatusQuery.data.bfts.ready
                    ? 'bg-emerald-500/15 border-emerald-400/25 text-emerald-300'
                    : 'bg-amber-500/15 border-amber-400/25 text-amber-200'
                }`}
              >
                BFTS 引擎：{envStatusQuery.data.bfts.ready ? '基础目录就绪' : '需初始化工作区'}
              </span>
              <ChevronDown className={`w-4 h-4 text-slate-400 transition-transform ${showEnvPanel ? 'rotate-180' : ''}`} />
            </button>

            <div className="flex flex-wrap items-center gap-2">
              {envStatusQuery.data.bfts.can_auto_init && (
                <button
                  type="button"
                  onClick={() => initBftsMutation.mutate()}
                  disabled={initBftsMutation.isPending}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-500/20 border border-indigo-400/35 px-3 py-1.5 text-xs font-medium text-indigo-200 hover:bg-indigo-500/30 disabled:opacity-50"
                >
                  {initBftsMutation.isPending ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Wrench className="w-3.5 h-3.5" />}
                  一键初始化 BFTS 工作区
                </button>
              )}
              {onOpenSettings && (
                <button
                  type="button"
                  onClick={onOpenSettings}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-cyan-400/30 bg-cyan-500/10 px-3 py-1.5 text-xs text-cyan-200 hover:bg-cyan-500/20"
                >
                  <Settings2 className="w-3.5 h-3.5" />
                  配置大模型 API
                </button>
              )}
            </div>
          </div>

          {showEnvPanel && (
            <div className="p-5 grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div className="rounded-xl border border-emerald-400/15 bg-slate-950/55 p-4 space-y-2.5">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-semibold text-emerald-300">模式 A · 本地自动实验沙箱（零外部硬件依赖）</h3>
                  <span className="text-[10px] text-slate-400">推荐本机直接体验</span>
                </div>
                <div className="space-y-2">
                  {envStatusQuery.data.sandbox.checks.map((c) => (
                    <div key={c.name} className="flex items-start gap-2 text-xs">
                      {c.ok ? (
                        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0 mt-0.5" />
                      ) : (
                        <AlertTriangle className="w-3.5 h-3.5 text-amber-300 shrink-0 mt-0.5" />
                      )}
                      <div className="min-w-0">
                        <span className="font-medium text-slate-200">{c.label}：</span>
                        <span className="text-slate-400">{c.message}</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="rounded-xl border border-indigo-400/15 bg-slate-950/55 p-4 space-y-2.5">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-semibold text-indigo-300">模式 B · AI-Scientist-v2 BFTS 完整引擎（外部条件）</h3>
                  <span className="text-[10px] text-slate-400">适合 GPU 深度科研</span>
                </div>
                <div className="space-y-2">
                  {envStatusQuery.data.bfts.checks.map((c) => (
                    <div key={c.name} className="flex items-start gap-2 text-xs">
                      {c.ok ? (
                        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0 mt-0.5" />
                      ) : c.severity === 'error' ? (
                        <XCircle className="w-3.5 h-3.5 text-rose-400 shrink-0 mt-0.5" />
                      ) : (
                        <AlertTriangle className="w-3.5 h-3.5 text-amber-300 shrink-0 mt-0.5" />
                      )}
                      <div className="min-w-0">
                        <span className="font-medium text-slate-200">{c.label}：</span>
                        <span className="text-slate-400">{c.message}</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </section>
      )}

      {effectiveIdea && mode === 'sandbox' && (
        <div className="rounded-2xl border border-amber-400/30 bg-amber-500/[0.06] px-5 py-3.5 flex flex-wrap items-center justify-between gap-3">
          <div className="min-w-0">
            <span className="text-[11px] font-medium text-amber-300">
              当前课题已持久化绑定研究 Idea（来自阶段 03 · 刷新不丢失）
            </span>
            <p className="text-sm font-semibold text-white truncate mt-0.5">{effectiveIdea.title}</p>
            {effectiveIdea.hypothesis && (
              <p className="text-xs text-slate-400 line-clamp-1 mt-0.5">{effectiveIdea.hypothesis}</p>
            )}
          </div>
          <span className="rounded-full bg-amber-400/15 border border-amber-400/30 px-2.5 py-1 text-[11px] text-amber-200">
            {activePipeline?.stage2_safety
              ? `已关联 Stage 02 语料 (${activePipeline.stage2_safety.scanned_docs} 篇)`
              : '实验证据自动流转至 05 论文中心'}
          </span>
        </div>
      )}

      {mode === 'bfts' ? (
        <BftsRunnerPanel activePipeline={activePipeline} onSendToPaper={onSendToPaper} />
      ) : (
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
          {/* Left 5 cols: Experiment Config & Code Editor */}
          <div className="xl:col-span-5 space-y-5">
            <section className="rounded-2xl border border-white/[0.08] bg-[#0d1323]/80 backdrop-blur-md p-5 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-white flex items-center gap-2">
                  <Sparkles className="w-4 h-4 text-violet-300" />
                  1. 选择实验基准或研究想法
                </h2>
                {ideasQuery.data && ideasQuery.data.length > 0 && (
                  <select
                    onChange={(e) => {
                      const val = e.target.value
                      if (!val) return
                      setPreset('custom_idea')
                      setTitle(val)
                      previewMutation.mutate({ nextPreset: 'custom_idea', nextTitle: val })
                    }}
                    defaultValue=""
                    className="max-w-[180px] rounded-lg border border-white/10 bg-slate-950/80 px-2 py-1 text-[11px] text-slate-200 outline-none"
                  >
                    <option value="">从已生成 Idea 载入...</option>
                    {ideasQuery.data.flatMap((file) =>
                      file.ideas.map((idea) => (
                        <option key={`${file.file}-${idea.index}`} value={idea.title || idea.name}>
                          {idea.title || idea.name}
                        </option>
                      ))
                    )}
                  </select>
                )}
              </div>

              <div className="space-y-2">
                {(presetsQuery.data || []).map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => {
                      setPreset(item.id)
                      const nextTitle =
                        item.id === 'custom_idea'
                          ? handedOffIdea?.title || 'AI 安全自定义对照实验'
                          : item.label
                      setTitle(nextTitle)
                      previewMutation.mutate({ nextPreset: item.id, nextTitle })
                    }}
                    className={`w-full text-left rounded-xl border p-3.5 transition-all ${
                      preset === item.id
                        ? 'border-violet-400/50 bg-violet-500/10 shadow-md shadow-violet-950/30'
                        : 'border-white/[0.07] bg-slate-950/50 hover:border-white/15'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-white">{item.label}</span>
                      <span className="rounded bg-white/[0.06] px-1.5 py-0.5 text-[10px] font-mono text-slate-400">
                        {item.project}
                      </span>
                    </div>
                    <p className="mt-1 text-[11px] leading-4 text-slate-400">{item.description}</p>
                  </button>
                ))}
              </div>

              <div className="space-y-2 pt-1">
                <label className="text-xs font-medium text-slate-300">实验名称</label>
                <input
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="w-full rounded-xl border border-white/10 bg-slate-950/70 px-3.5 py-2 text-sm text-white outline-none focus:border-violet-400/60"
                  placeholder="输入实验标题..."
                />
              </div>

              {preset === 'custom_idea' && (
                <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={useAiCodegen}
                    onChange={(e) => setUseAiCodegen(e.target.checked)}
                    className="accent-violet-400"
                  />
                  若已配置 AI API Key，调用大模型自动生成实验代码
                </label>
              )}

              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-slate-300 flex items-center gap-1.5">
                    <Code2 className="w-3.5 h-3.5 text-cyan-300" />
                    2. 可复现实验脚本（Python）
                    {scriptMethod && (
                      <span className="rounded bg-white/[0.06] px-1.5 py-0.5 text-[10px] font-mono text-slate-400">
                        {scriptMethod}
                      </span>
                    )}
                  </span>
                  <button
                    type="button"
                    onClick={() => previewMutation.mutate({})}
                    disabled={previewMutation.isPending}
                    className="inline-flex items-center gap-1 text-[11px] text-cyan-300 hover:text-cyan-200"
                  >
                    <RefreshCw className={`w-3 h-3 ${previewMutation.isPending ? 'animate-spin' : ''}`} />
                    重新生成脚本
                  </button>
                </div>
                <textarea
                  value={script}
                  onChange={(e) => setScript(e.target.value)}
                  rows={12}
                  spellCheck={false}
                  className="w-full rounded-xl border border-white/10 bg-[#060911] p-3 font-mono text-[11px] leading-5 text-cyan-100 outline-none focus:border-violet-400/60"
                />
              </div>

              <button
                type="button"
                onClick={() => runMutation.mutate()}
                disabled={!script.trim() || !title.trim() || runMutation.isPending}
                className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-violet-500 via-indigo-500 to-cyan-500 py-3 text-sm font-semibold text-white shadow-lg shadow-violet-500/20 hover:opacity-95 disabled:opacity-50 transition-all"
              >
                {runMutation.isPending ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <Play className="w-4 h-4" />
                )}
                一键执行自动实验并采集证据
              </button>
            </section>
          </div>

          {/* Right 7 cols: Live Results, Bar Chart, Evidence Table, Terminal Log */}
          <div className="xl:col-span-7 space-y-5">
            {/* History Strip */}
            <section className="rounded-2xl border border-white/[0.08] bg-[#0d1323]/80 p-4">
              <div className="flex items-center justify-between mb-3">
                <h2 className="text-xs font-semibold text-slate-300">历史实验运行（点击切换查看）</h2>
                <span className="text-[11px] text-slate-500">
                  共 {experimentsQuery.data?.length || 0} 条记录
                </span>
              </div>
              {experimentsQuery.data?.length ? (
                <div className="flex flex-wrap gap-2">
                  {experimentsQuery.data.slice(0, 8).map((item) => (
                    <div
                      key={item.id}
                      className={`inline-flex items-center gap-2 rounded-xl border px-3 py-1.5 text-xs transition-all ${
                        selectedExpId === item.id
                          ? 'border-violet-400/50 bg-violet-500/15 text-white'
                          : 'border-white/[0.07] bg-slate-950/60 text-slate-400 hover:text-slate-200'
                      }`}
                    >
                      <button
                        type="button"
                        onClick={() => setSelectedExpId(item.id)}
                        className="flex items-center gap-1.5 max-w-[200px]"
                      >
                        <span
                          className={`w-2 h-2 rounded-full shrink-0 ${
                            item.status === 'completed'
                              ? 'bg-emerald-400'
                              : item.status === 'running' || item.status === 'queued'
                              ? 'bg-amber-400 animate-pulse'
                              : 'bg-rose-400'
                          }`}
                        />
                        <span className="truncate">{item.title}</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => deleteMutation.mutate(item.id)}
                        className="text-slate-500 hover:text-rose-300"
                        title="删除记录"
                      >
                        <Trash2 className="w-3 h-3" />
                      </button>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-500">
                  点击左侧「一键执行自动实验并采集证据」后，实时运行日志、对比图表与结构化证据将展示在这里。
                </p>
              )}
            </section>

            {activeExp && (
              <div className="space-y-5">
                {/* Summary + Handoff Banner */}
                <section className="rounded-2xl border border-white/[0.08] bg-[#0d1323]/80 p-5 space-y-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2">
                        {activeExp.status === 'completed' ? (
                          <CheckCircle2 className="w-5 h-5 text-emerald-400" />
                        ) : activeExp.status === 'failed' ? (
                          <XCircle className="w-5 h-5 text-rose-400" />
                        ) : (
                          <Loader2 className="w-5 h-5 text-amber-400 animate-spin" />
                        )}
                        <h3 className="text-base font-semibold text-white">{activeExp.title}</h3>
                      </div>
                      <p className="text-[11px] font-mono text-slate-500 mt-1">
                        ID: {activeExp.id} · 引擎: {activeExp.preset} · 创建于 {activeExp.created_at}
                      </p>
                    </div>

                    {activeExp.status === 'completed' && evidenceEntries.length > 0 && (
                      <button
                        type="button"
                        onClick={() => onSendToPaper(activeExp)}
                        className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-rose-500 to-pink-500 px-4 py-2 text-xs font-semibold text-white shadow-lg shadow-rose-500/20 hover:opacity-95 transition-all"
                      >
                        基于实验证据自动写论文
                        <ArrowRight className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </div>

                  {activeExp.summary && (
                    <div className="rounded-xl border border-emerald-400/20 bg-emerald-500/[0.06] px-4 py-3 text-xs leading-6 text-emerald-100">
                      {activeExp.summary}
                    </div>
                  )}
                  {activeExp.error && (
                    <div className="rounded-xl border border-rose-400/25 bg-rose-500/10 px-4 py-3 text-xs text-rose-200">
                      错误：{activeExp.error}
                    </div>
                  )}

                  {/* Visual Metric Bar Chart */}
                  {activeExp.chart && activeExp.chart.length > 0 && (
                    <div className="rounded-xl border border-white/[0.06] bg-slate-950/60 p-4 space-y-3">
                      <div className="flex items-center gap-2 text-xs font-medium text-slate-200">
                        <BarChart3 className="w-4 h-4 text-cyan-300" />
                        定量对比指标可视化
                      </div>
                      <div className="space-y-3">
                        {activeExp.chart.map((pt) => {
                          const pct = Math.min(100, Math.max(2, (Number(pt.value) / maxChartVal) * 100))
                          const barColor =
                            pt.group === 'baseline'
                              ? 'from-slate-500 to-slate-400'
                              : pt.group === 'ablation'
                              ? 'from-amber-500 to-orange-400'
                              : 'from-cyan-400 to-violet-400'
                          return (
                            <div key={pt.label} className="space-y-1">
                              <div className="flex items-center justify-between text-xs">
                                <span className="text-slate-300">{pt.label}</span>
                                <span className="font-mono font-semibold text-white tabular-nums">
                                  {pt.value} {pt.unit}
                                </span>
                              </div>
                              <div className="h-2.5 w-full rounded-full bg-white/[0.06] overflow-hidden">
                                <div
                                  className={`h-full rounded-full bg-gradient-to-r transition-all duration-700 ${barColor}`}
                                  style={{ width: `${pct}%` }}
                                />
                              </div>
                            </div>
                          )
                        })}
                      </div>
                    </div>
                  )}

                  {/* Structured Evidence Table (Project 01 Schema) */}
                  {evidenceEntries.length > 0 && (
                    <div className="space-y-2">
                      <h4 className="text-xs font-medium text-slate-300">
                        可追溯实验证据清单（`result_evidence.json` · 供 Project 01 论文核验直接消费）
                      </h4>
                      <div className="overflow-x-auto rounded-xl border border-white/[0.07]">
                        <table className="w-full text-left text-xs">
                          <thead className="bg-white/[0.03] text-slate-400">
                            <tr>
                              <th className="px-3.5 py-2.5 font-medium">指标 ID</th>
                              <th className="px-3.5 py-2.5 font-medium">测量值</th>
                              <th className="px-3.5 py-2.5 font-medium">单位</th>
                              <th className="px-3.5 py-2.5 font-medium">溯源路径 (Source)</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-white/[0.05] text-slate-200">
                            {evidenceEntries.map(([metric, rec]) => (
                              <tr key={metric} className="hover:bg-white/[0.02]">
                                <td className="px-3.5 py-2 font-mono text-cyan-200">{metric}</td>
                                <td className="px-3.5 py-2 font-mono font-semibold text-emerald-300 tabular-nums">
                                  {rec.value}
                                </td>
                                <td className="px-3.5 py-2 text-slate-400">{rec.unit}</td>
                                <td className="px-3.5 py-2 font-mono text-[11px] text-slate-400">{rec.source}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  )}

                  {/* Live Terminal Log */}
                  <div className="space-y-1.5">
                    <div className="flex items-center gap-1.5 text-xs text-slate-400">
                      <Terminal className="w-3.5 h-3.5 text-emerald-400" />
                      实时运行终端日志（`run.log`）
                    </div>
                    <pre className="max-h-52 overflow-auto rounded-xl border border-white/[0.06] bg-[#05080f] p-3.5 font-mono text-[11px] leading-5 text-emerald-300/90 whitespace-pre-wrap">
                      {activeExp.log || '等待日志输出...'}
                    </pre>
                  </div>
                </section>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
