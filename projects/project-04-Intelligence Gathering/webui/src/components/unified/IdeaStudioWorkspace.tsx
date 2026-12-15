import { useState } from 'react'
import {
  ArrowRight,
  ChevronDown,
  FlaskConical,
  Lightbulb,
  Loader2,
  ShieldCheck,
  Sparkles,
  Trash2,
} from 'lucide-react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import {
  scientistApi,
  unifiedApi,
  type GeneratedIdea,
  type GeneratedIdeasResult,
  type IdeaFile,
  type IdeaPreview,
  type ResearchPipeline,
} from '@/lib/api'
import type { HandedOffIdea } from './ExperimentLabWorkspace'

interface IdeaStudioWorkspaceProps {
  activePipeline?: ResearchPipeline | null
  onSendToExperiment: (idea: HandedOffIdea) => void
}

export function IdeaStudioWorkspace({ activePipeline, onSendToExperiment }: IdeaStudioWorkspaceProps) {
  const queryClient = useQueryClient()
  const [ideaCount, setIdeaCount] = useState(4)
  const [ideaTheme, setIdeaTheme] = useState('')
  const [ideaStrategy, setIdeaStrategy] = useState<'v2_reflection' | 'v2_novelty'>('v2_reflection')
  const [reflectionRounds, setReflectionRounds] = useState(2)
  const [allowRuleFallback, setAllowRuleFallback] = useState(true)
  const [generated, setGenerated] = useState<GeneratedIdeasResult | null>(null)
  const [expandedIdx, setExpandedIdx] = useState<number | null>(0)
  const [selectedFile, setSelectedFile] = useState('')

  const themesQuery = useQuery({
    queryKey: ['scientistIdeaThemes'],
    queryFn: async () => (await scientistApi.ideaThemes()).data.themes,
  })
  const strategiesQuery = useQuery({
    queryKey: ['scientistIdeaStrategies'],
    queryFn: async () => (await scientistApi.ideaStrategies()).data.strategies,
  })
  const basisQuery = useQuery({
    queryKey: ['scientistIdeaBasis', ideaTheme],
    queryFn: async () => (await scientistApi.ideaBasisPreview(ideaTheme)).data,
  })
  const ideasListQuery = useQuery({
    queryKey: ['scientistIdeas'],
    queryFn: async () => (await scientistApi.ideas()).data.files,
  })

  const generateMutation = useMutation({
    mutationFn: () =>
      scientistApi.generateIdeas({
        count: ideaCount,
        theme: ideaTheme,
        strategy: ideaStrategy,
        reflections: reflectionRounds,
        allow_rule_fallback: allowRuleFallback,
      }),
    onSuccess: (res) => {
      setGenerated(res.data)
      setSelectedFile(res.data.file)
      setExpandedIdx(0)
      toast.success(
        res.data.method === 'ai'
          ? `AI 已生成并复核 ${res.data.count} 个研究想法`
          : `已生成 ${res.data.count} 个研究想法（规则兜底模式）`
      )
      queryClient.invalidateQueries({ queryKey: ['scientistIdeas'] })
      queryClient.invalidateQueries({ queryKey: ['unifiedDashboard'] })
    },
    onError: (error: unknown) => {
      const detail = (error as { response?: { data?: { detail?: string } }; message?: string })
        ?.response?.data?.detail
      toast.error(`生成失败：${detail || '请检查模型配置或勾选规则兜底'}`)
    },
  })

  const deleteIdeaMutation = useMutation({
    mutationFn: (file: string) => scientistApi.deleteIdea(file),
    onSuccess: (_, file) => {
      if (selectedFile === file) setSelectedFile('')
      if (generated?.file === file) setGenerated(null)
      toast.success('已删除 Idea 方案文件')
      queryClient.invalidateQueries({ queryKey: ['scientistIdeas'] })
      queryClient.invalidateQueries({ queryKey: ['unifiedDashboard'] })
    },
  })

  const selectIdeaMutation = useMutation({
    mutationFn: (idea: HandedOffIdea) =>
      unifiedApi.selectStage3Idea({
        title: idea.title,
        hypothesis: idea.hypothesis || '',
        abstract: idea.abstract || '',
        experiments: idea.experiments || '',
        related_work: idea.related_work || '',
        risks: idea.risks || '',
        idea_file: idea.idea_file || '',
        idea_idx: idea.idea_idx || 0,
      }),
    onSuccess: (_, idea) => {
      queryClient.invalidateQueries({ queryKey: ['activePipeline'] })
      toast.success(`已将「${idea.title}」持久化绑定到当前课题，正在进入自动实验`)
      onSendToExperiment(idea)
    },
    onError: () => toast.error('绑定研究 Idea 失败'),
  })

  const files: IdeaFile[] = ideasListQuery.data || []

  const handoffGenerated = (idea: GeneratedIdea) => {
    selectIdeaMutation.mutate({
      title: idea.title,
      hypothesis: idea.hypothesis,
      abstract: idea.abstract,
      experiments: idea.experiments,
      related_work: idea.related_work,
      risks: idea.risks,
      idea_file: generated?.file || '',
      idea_idx: idea.index,
      raw: idea,
    })
  }

  const handoffSaved = (file: IdeaFile, item: IdeaPreview) => {
    selectIdeaMutation.mutate({
      title: item.title || item.name,
      hypothesis: item.hypothesis || '',
      abstract: item.abstract || '',
      experiments: item.experiments || '',
      related_work: item.related_work || '',
      risks: item.risks || '',
      idea_file: file.file,
      idea_idx: item.index,
    })
  }

  const s2 = activePipeline?.stage2_safety
  const s3 = activePipeline?.stage3_idea

  return (
    <div className="max-w-7xl mx-auto space-y-6 pb-12">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl bg-amber-500/15 border border-amber-400/25 flex items-center justify-center">
            <Lightbulb className="w-5 h-5 text-amber-300" />
          </div>
          <div>
            <h1 className="text-xl font-semibold text-white">灵感构思工作室 (Idea Studio)</h1>
            <p className="text-xs text-slate-400 mt-0.5">
              融合 MediaCrawler 热点证据、Project 03 协议标记净化与 AI-Scientist-v2 多轮反思/文献新颖性策略，一键产出可执行研究 Idea
            </p>
          </div>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-400/25 bg-emerald-500/10 px-3 py-1 text-[11px] text-emerald-300">
          <ShieldCheck className="w-3.5 h-3.5" />
          已启用 Project 03 上下文注入净化
        </span>
      </div>

      {/* Upstream Stage 02 -> Stage 03 Lineage Banner */}
      <section className="rounded-2xl border border-amber-400/25 bg-amber-500/[0.05] px-5 py-3.5 flex flex-wrap items-center justify-between gap-3">
        <div className="text-xs space-y-0.5">
          <p className="font-semibold text-white">
            上游数据衔接：{s2 ? `已接入 Stage 02 净化后的 ${s2.scanned_docs} 篇安全语料（隔离 ${s2.omitted_frames} 个伪造框）` : '生成时将自动对采集记录执行 Project 03 协议标记净化'}
          </p>
          {s3 && (
            <p className="text-amber-200">
              当前课题已选定 Idea：「{s3.title}」
            </p>
          )}
        </div>
        {s3 && (
          <button
            type="button"
            onClick={() =>
              onSendToExperiment({
                title: s3.title,
                hypothesis: s3.hypothesis,
                abstract: s3.abstract,
                experiments: s3.experiments,
                related_work: s3.related_work,
                risks: s3.risks,
                idea_file: s3.idea_file,
                idea_idx: s3.idea_idx,
              })
            }
            className="inline-flex items-center gap-1.5 rounded-xl bg-violet-500/20 border border-violet-400/35 px-3.5 py-1.5 text-xs font-medium text-violet-200 hover:bg-violet-500/30"
          >
            前往 04 自动实验验证当前 Idea
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        )}
      </section>

      {/* Controls Card */}
      <section className="rounded-2xl border border-white/[0.08] bg-[#0d1323]/80 backdrop-blur-md p-6 space-y-5">
        <div className="grid grid-cols-1 md:grid-cols-12 gap-3.5 items-end">
          <div className="md:col-span-3 space-y-1.5">
            <label className="text-xs font-medium text-slate-300">生成策略</label>
            <select
              value={ideaStrategy}
              onChange={(e) => setIdeaStrategy(e.target.value as 'v2_reflection' | 'v2_novelty')}
              className="w-full h-10 rounded-xl border border-white/10 bg-slate-950/75 px-3 text-sm text-white outline-none focus:border-amber-400/60"
            >
              {(strategiesQuery.data || []).map((s) => (
                <option key={s.value} value={s.value}>
                  {s.label}
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-3 space-y-1.5">
            <label className="text-xs font-medium text-slate-300">聚焦安全主题</label>
            <select
              value={ideaTheme}
              onChange={(e) => setIdeaTheme(e.target.value)}
              className="w-full h-10 rounded-xl border border-white/10 bg-slate-950/75 px-3 text-sm text-white outline-none focus:border-amber-400/60"
            >
              <option value="">全部 AI 安全主题</option>
              {(themesQuery.data || []).map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-2 space-y-1.5">
            <label className="text-xs font-medium text-slate-300">生成数量</label>
            <select
              value={ideaCount}
              onChange={(e) => setIdeaCount(Number(e.target.value))}
              className="w-full h-10 rounded-xl border border-white/10 bg-slate-950/75 px-3 text-sm text-white outline-none"
            >
              {[3, 4, 5, 8].map((n) => (
                <option key={n} value={n}>
                  {n} 个想法
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-2 space-y-1.5">
            <label className="text-xs font-medium text-slate-300">反思轮次</label>
            <select
              value={reflectionRounds}
              onChange={(e) => setReflectionRounds(Number(e.target.value))}
              disabled={ideaStrategy !== 'v2_reflection'}
              className="w-full h-10 rounded-xl border border-white/10 bg-slate-950/75 px-3 text-sm text-white outline-none disabled:opacity-40"
            >
              {[1, 2, 3, 4].map((n) => (
                <option key={n} value={n}>
                  {n} 轮反思
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-2">
            <button
              type="button"
              onClick={() => generateMutation.mutate()}
              disabled={generateMutation.isPending}
              className="w-full h-10 inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-amber-400 to-orange-500 px-4 text-sm font-semibold text-slate-950 shadow-lg shadow-amber-500/20 hover:opacity-95 disabled:opacity-50 transition-all"
            >
              {generateMutation.isPending ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Sparkles className="w-4 h-4" />
              )}
              生成 Idea
            </button>
          </div>
        </div>

        <label className="inline-flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
          <input
            type="checkbox"
            checked={allowRuleFallback}
            onChange={(e) => setAllowRuleFallback(e.target.checked)}
            className="accent-amber-400"
          />
          未配置在线大模型 API Key 或请求失败时，自动使用基于本地情报的规则模板兜底生成
        </label>

        {/* Fusion Basis Preview */}
        {basisQuery.data && (
          <div className="rounded-xl border border-cyan-400/20 bg-cyan-500/[0.04] p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-semibold text-cyan-200">
                当前融合依据 · {basisQuery.data.theme}
              </span>
              {basisQuery.data.fusion_scores && (
                <div className="flex flex-wrap gap-2 text-[11px]">
                  <span className="rounded-full bg-white/[0.06] px-2.5 py-0.5 text-slate-200">
                    学术基础分 {basisQuery.data.fusion_scores.ai_scientist_academic}
                  </span>
                  <span className="rounded-full bg-white/[0.06] px-2.5 py-0.5 text-amber-200">
                    热点证据分 {basisQuery.data.fusion_scores.mediacrawler_evidence}
                  </span>
                  <span className="rounded-full bg-cyan-400/15 px-2.5 py-0.5 text-cyan-200 font-medium">
                    综合融合分 {basisQuery.data.fusion_scores.combined}
                  </span>
                </div>
              )}
            </div>
            <p className="text-[11px] text-slate-400">{basisQuery.data.note}</p>
          </div>
        )}
      </section>

      {/* Generated Ideas Result Cards */}
      {generated && (
        <section className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-sm font-semibold text-white">
                本次生成方案（{generated.count} 个 · {generated.method === 'ai' ? 'AI 生成' : '规则兜底'}）
              </h2>
              {generated.basis.stage2_corpus && generated.basis.stage2_corpus.count > 0 && (
                <span className="inline-flex items-center gap-1 rounded-full border border-emerald-400/25 bg-emerald-500/10 px-2.5 py-0.5 text-[11px] text-emerald-300">
                  <ShieldCheck className="w-3 h-3" />
                  已注入 Stage 02 净化语料 {generated.basis.stage2_corpus.count} 篇
                </span>
              )}
            </div>
            {generated.basis.fallback_reason && (
              <span className="text-xs text-amber-300">{generated.basis.fallback_reason}</span>
            )}
          </div>
          <div className="space-y-3">
            {generated.ideas.map((idea) => {
              const isOpen = expandedIdx === idea.index
              return (
                <div
                  key={idea.index}
                  className="rounded-2xl border border-white/[0.08] bg-[#0d1323]/85 hover:border-amber-400/35 transition-colors overflow-hidden"
                >
                  <div className="p-5 flex flex-wrap items-start justify-between gap-4">
                    <button
                      type="button"
                      onClick={() => setExpandedIdx(isOpen ? null : idea.index)}
                      className="flex-1 min-w-0 text-left"
                    >
                      <div className="flex items-center gap-2">
                        <span className="rounded-md bg-amber-400/15 border border-amber-400/25 px-2 py-0.5 font-mono text-[11px] text-amber-300">
                          IDEA #{idea.index + 1}
                        </span>
                        <h3 className="text-base font-semibold text-white">{idea.title}</h3>
                      </div>
                      <p className="mt-2 text-xs leading-6 text-slate-300">{idea.hypothesis}</p>
                    </button>

                    <div className="flex items-center gap-2 shrink-0">
                      <button
                        type="button"
                        onClick={() => handoffGenerated(idea)}
                        className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-violet-500 to-indigo-500 px-3.5 py-2 text-xs font-semibold text-white shadow-md shadow-violet-500/20 hover:opacity-95 transition-all"
                      >
                        <FlaskConical className="w-3.5 h-3.5" />
                        发送到自动实验
                        <ArrowRight className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => setExpandedIdx(isOpen ? null : idea.index)}
                        className="rounded-lg border border-white/10 p-2 text-slate-400 hover:text-white"
                      >
                        <ChevronDown className={`w-4 h-4 transition-transform ${isOpen ? 'rotate-180' : ''}`} />
                      </button>
                    </div>
                  </div>

                  {isOpen && (
                    <div className="px-5 pb-5 pt-3 border-t border-white/[0.06] bg-slate-950/40 grid grid-cols-1 md:grid-cols-2 gap-4 text-xs leading-6">
                      <div>
                        <p className="font-semibold text-cyan-300 mb-1">摘要 Abstract</p>
                        <p className="text-slate-300">{idea.abstract}</p>
                      </div>
                      <div>
                        <p className="font-semibold text-violet-300 mb-1">实验设计 Experiments</p>
                        <p className="text-slate-300">{idea.experiments}</p>
                      </div>
                      <div>
                        <p className="font-semibold text-emerald-300 mb-1">相关工作 / 证据溯源</p>
                        <p className="text-slate-400">{idea.related_work}</p>
                      </div>
                      <div>
                        <p className="font-semibold text-rose-300 mb-1">风险与局限</p>
                        <p className="text-slate-400">{idea.risks}</p>
                      </div>
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        </section>
      )}

      {/* Existing Saved Idea Library */}
      <section className="rounded-2xl border border-white/[0.08] bg-[#0d1323]/80 p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-white">已保存的研究 Idea 方案库</h2>
          <span className="text-xs text-slate-500">共 {files.length} 份 JSON 文件</span>
        </div>
        {files.length ? (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {files.map((file) => (
              <div
                key={file.file}
                className="rounded-xl border border-white/[0.07] bg-slate-950/60 p-4 space-y-3"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="text-xs font-semibold text-white truncate">
                      {file.name.replace(/\.json$/, '')}
                    </p>
                    <p className="text-[11px] text-slate-500 mt-0.5">{file.count} 个候选想法</p>
                  </div>
                  <button
                    type="button"
                    onClick={() => deleteIdeaMutation.mutate(file.file)}
                    className="text-slate-500 hover:text-rose-300 p-1"
                    title="删除文件"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
                <div className="space-y-1.5">
                  {file.ideas.slice(0, 4).map((item) => (
                    <div
                      key={item.index}
                      className="flex items-center justify-between gap-2 rounded-lg bg-white/[0.03] px-2.5 py-1.5"
                    >
                      <span className="text-xs text-slate-300 truncate">
                        #{item.index + 1} {item.title || item.name}
                      </span>
                      <button
                        type="button"
                        onClick={() => handoffSaved(file, item)}
                        className="shrink-0 text-[11px] text-violet-300 hover:text-violet-200 font-medium"
                      >
                        选定并去实验 →
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-xs text-slate-500">
            点击上方「生成 Idea」按钮即可立即基于采集情报或安全主题生成结构化研究方案，并一键发送到自动实验。
          </p>
        )}
      </section>
    </div>
  )
}
