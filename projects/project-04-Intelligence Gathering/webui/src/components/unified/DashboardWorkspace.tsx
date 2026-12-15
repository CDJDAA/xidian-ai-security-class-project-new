import {
  ArrowRight,
  BookOpenCheck,
  CheckCircle2,
  Database,
  FlaskConical,
  Lightbulb,
  PenTool,
  Radar,
  ShieldCheck,
  Sparkles,
  TrendingUp,
} from 'lucide-react'
import { useQuery } from '@tanstack/react-query'
import { unifiedApi, type ResearchPipeline } from '@/lib/api'

export type UnifiedView =
  | 'dashboard'
  | 'collect'
  | 'knowledge'
  | 'ideas'
  | 'experiments'
  | 'papers'
  | 'system'

interface DashboardWorkspaceProps {
  activePipeline?: ResearchPipeline | null
  onNavigate: (view: UnifiedView) => void
  onOpenExperiment?: (expId: string) => void
  onOpenPaper?: (paperId: string) => void
}

export function DashboardWorkspace({
  activePipeline,
  onNavigate,
  onOpenExperiment,
  onOpenPaper,
}: DashboardWorkspaceProps) {
  const { data } = useQuery({
    queryKey: ['unifiedDashboard'],
    queryFn: async () => (await unifiedApi.dashboard()).data,
    refetchInterval: 10000,
  })

  const counts = data?.counts || {
    raw_files: 0,
    records: 0,
    trends: 0,
    ideas: 0,
    idea_files: 0,
    experiments: 0,
    completed_experiments: 0,
    papers: 0,
  }

  const pipelineSteps: {
    num: string
    view: UnifiedView
    title: string
    subtitle: string
    metric: string
    accent: string
    badge: string
    icon: typeof Database
  }[] = [
    {
      num: '01',
      view: 'collect',
      title: '多源数据收集',
      subtitle: '社媒舆情 + arXiv / OpenAlex / GitHub 采集与主题分析',
      metric: activePipeline?.stage1_data
        ? `✓ 已同步 ${activePipeline.stage1_data.raw_file_count} 文件 · ${activePipeline.stage1_data.record_count} 记录`
        : `${counts.raw_files} 份原始数据 · ${counts.records} 条记录`,
      accent: 'from-sky-500/20 to-cyan-500/5 border-sky-400/25 hover:border-sky-400/60',
      badge: 'text-sky-300 bg-sky-400/10 border-sky-400/25',
      icon: Radar,
    },
    {
      num: '02',
      view: 'knowledge',
      title: '安全知识库与 RAG',
      subtitle: 'DeepTutor 协议标记隔离防护 + 双知识库检索问答',
      metric: activePipeline?.stage2_safety
        ? `✓ 已净化 ${activePipeline.stage2_safety.scanned_docs} 篇（隔离 ${activePipeline.stage2_safety.omitted_frames} 框）`
        : `${counts.trends} 个安全热点 · 待执行语料净化`,
      accent: 'from-emerald-500/20 to-teal-500/5 border-emerald-400/25 hover:border-emerald-400/60',
      badge: 'text-emerald-300 bg-emerald-400/10 border-emerald-400/25',
      icon: ShieldCheck,
    },
    {
      num: '03',
      view: 'ideas',
      title: '灵感构思 (Idea)',
      subtitle: 'AI-Scientist-v2 多轮反思与文献新颖性校验生成方案',
      metric: activePipeline?.stage3_idea
        ? `✓ 已选定：${activePipeline.stage3_idea.title.slice(0, 14)}...`
        : `${counts.ideas} 个候选想法 · 待选定课题 Idea`,
      accent: 'from-amber-500/20 to-orange-500/5 border-amber-400/25 hover:border-amber-400/60',
      badge: 'text-amber-300 bg-amber-400/10 border-amber-400/25',
      icon: Lightbulb,
    },
    {
      num: '04',
      view: 'experiments',
      title: '自动实验执行',
      subtitle: '一键运行课题全链路实测 / 安全基准 / BFTS 树搜索',
      metric: activePipeline?.stage4_experiment
        ? `✓ 已产出 ${activePipeline.stage4_experiment.evidence_count} 项证据指标`
        : `${counts.completed_experiments}/${counts.experiments} 次实验产出证据`,
      accent: 'from-violet-500/20 to-indigo-500/5 border-violet-400/25 hover:border-violet-400/60',
      badge: 'text-violet-300 bg-violet-400/10 border-violet-400/25',
      icon: FlaskConical,
    },
    {
      num: '05',
      view: 'papers',
      title: '自动写论文与审稿',
      subtitle: 'AI-Researcher 数值来源逐项核验 + LaTeX 生成与模拟审稿',
      metric: activePipeline?.stage5_paper
        ? `✓ 评分 ${activePipeline.stage5_paper.overall_score}/10 · ${activePipeline.stage5_paper.decision}`
        : `${counts.papers} 篇可追溯论文草稿`,
      accent: 'from-rose-500/20 to-pink-500/5 border-rose-400/25 hover:border-rose-400/60',
      badge: 'text-rose-300 bg-rose-400/10 border-rose-400/25',
      icon: PenTool,
    },
  ]

  return (
    <div className="max-w-7xl mx-auto space-y-8 pb-12">
      {/* Hero Banner */}
      <section className="relative overflow-hidden rounded-2xl border border-white/[0.08] bg-gradient-to-br from-[#10182b] via-[#0c1324] to-[#131029] p-8 shadow-2xl shadow-black/40">
        <div className="pointer-events-none absolute -top-28 -right-24 h-72 w-72 rounded-full bg-cyan-500/15 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-28 -left-20 h-72 w-72 rounded-full bg-violet-500/15 blur-3xl" />
        <div className="relative flex flex-col lg:flex-row lg:items-center lg:justify-between gap-6">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-cyan-400/25 bg-cyan-400/10 px-3 py-1 text-xs font-medium text-cyan-200 mb-4">
              <Sparkles className="w-3.5 h-3.5" />
              西电 AI 安全课程四项目融合一体化平台
            </div>
            <h1 className="text-3xl sm:text-4xl font-semibold tracking-tight text-white leading-tight">
              从情报感知到可验证论文的
              <span className="bg-gradient-to-r from-cyan-300 via-violet-300 to-rose-300 bg-clip-text text-transparent">
                全链路科研自动化
              </span>
            </h1>
            <p className="mt-3 text-sm leading-6 text-slate-400">
              深度整合 Intelligence Gathering 多源采集、DeepTutor RAG 注入防护、AI-Scientist-v2 灵感与自动实验，以及 AI-Researcher 实验数值溯源核验，打造安全、可复现的端到端科研闭环。
            </p>
            <div className="mt-6 flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={() => onNavigate('experiments')}
                className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-indigo-500 px-5 py-2.5 text-sm font-medium text-white shadow-lg shadow-cyan-500/20 hover:from-cyan-400 hover:to-indigo-400 transition-all"
              >
                <FlaskConical className="w-4 h-4" />
                立即运行自动实验
                <ArrowRight className="w-4 h-4" />
              </button>
              <button
                type="button"
                onClick={() => onNavigate('ideas')}
                className="inline-flex items-center gap-2 rounded-xl border border-white/10 bg-white/[0.04] px-4 py-2.5 text-sm font-medium text-slate-200 hover:bg-white/[0.08] hover:border-white/20 transition-all"
              >
                <Lightbulb className="w-4 h-4 text-amber-300" />
                构思研究 Idea
              </button>
              <button
                type="button"
                onClick={() => onNavigate('papers')}
                className="inline-flex items-center gap-2 rounded-xl border border-white/10 bg-white/[0.04] px-4 py-2.5 text-sm font-medium text-slate-200 hover:bg-white/[0.08] hover:border-white/20 transition-all"
              >
                <BookOpenCheck className="w-4 h-4 text-rose-300" />
                论文核验中心
              </button>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 sm:w-80 shrink-0">
            {[
              { label: '已采集记录', value: counts.records, color: 'text-sky-300' },
              { label: '候选研究 Idea', value: counts.ideas, color: 'text-amber-300' },
              { label: '自动实验次数', value: counts.experiments, color: 'text-violet-300' },
              { label: '核验论文产出', value: counts.papers, color: 'text-rose-300' },
            ].map((kpi) => (
              <div
                key={kpi.label}
                className="rounded-xl border border-white/[0.08] bg-slate-950/60 backdrop-blur-md p-4"
              >
                <p className="text-[11px] text-slate-400">{kpi.label}</p>
                <p className={`mt-1.5 text-2xl font-semibold tabular-nums ${kpi.color}`}>
                  {kpi.value}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 5-Stage End-to-End Pipeline */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold text-white flex items-center gap-2">
              <TrendingUp className="w-4 h-4 text-cyan-300" />
              全流程科研流水线
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              点击任意阶段即可进入对应工作台，各环节数据与实验证据自动向下游流转
            </p>
          </div>
          <button
            type="button"
            onClick={() => onNavigate('system')}
            className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs transition-colors cursor-pointer ${
              data?.llm_configured
                ? 'border-emerald-400/30 bg-emerald-400/10 text-emerald-200 hover:bg-emerald-400/20'
                : 'border-amber-400/30 bg-amber-400/10 text-amber-200 hover:bg-amber-400/20'
            }`}
            title="点击前往统一大模型 API 配置中心"
          >
            <span
              className={`w-1.5 h-1.5 rounded-full ${
                data?.llm_configured ? 'bg-emerald-400' : 'bg-amber-400'
              }`}
            />
            {data?.llm_configured ? `在线模型：${data.llm_model} · 点击配置` : '本地离线模式 · 点击配置大模型 API'}
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-5 gap-3.5">
          {pipelineSteps.map((step) => (
            <button
              key={step.num}
              type="button"
              onClick={() => onNavigate(step.view)}
              className={`group text-left rounded-2xl border bg-gradient-to-b p-5 transition-all duration-200 hover:-translate-y-0.5 hover:shadow-xl hover:shadow-black/30 ${step.accent}`}
            >
              <div className="flex items-center justify-between mb-3">
                <span className={`inline-flex items-center gap-1.5 rounded-lg border px-2 py-1 text-[11px] font-mono ${step.badge}`}>
                  <step.icon className="w-3.5 h-3.5" />
                  {step.num}
                </span>
                <ArrowRight className="w-4 h-4 text-slate-500 group-hover:text-white group-hover:translate-x-0.5 transition-all" />
              </div>
              <h3 className="text-sm font-semibold text-white">{step.title}</h3>
              <p className="mt-1.5 text-xs leading-5 text-slate-400 line-clamp-2">{step.subtitle}</p>
              <div className="mt-4 pt-3 border-t border-white/[0.06] text-[11px] text-slate-300 font-medium">
                {step.metric}
              </div>
            </button>
          ))}
        </div>
      </section>

      {/* Four Integrated Sub-Projects Health */}
      <section className="space-y-4">
        <h2 className="text-base font-semibold text-white flex items-center gap-2">
          <Database className="w-4 h-4 text-violet-300" />
          四大子项目引擎联动状态
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
          {(data?.modules || []).map((mod) => (
            <div
              key={mod.id}
              className="rounded-2xl border border-white/[0.07] bg-[#0d1323]/80 backdrop-blur-md p-5 flex items-start justify-between gap-4"
            >
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <span className="rounded-md bg-white/[0.06] px-2 py-0.5 text-[11px] font-mono text-cyan-300">
                    {mod.id}
                  </span>
                  <h3 className="text-sm font-semibold text-white truncate">{mod.name}</h3>
                  <span className="text-[11px] text-slate-500">· {mod.stage}</span>
                </div>
                <p className="mt-2 text-xs leading-5 text-slate-400">{mod.capability}</p>
              </div>
              <span
                className={`shrink-0 inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-medium ${
                  mod.ready
                    ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-400/25'
                    : 'bg-rose-500/15 text-rose-300 border border-rose-400/25'
                }`}
              >
                <CheckCircle2 className="w-3.5 h-3.5" />
                {mod.ready ? '已集成' : '未就绪'}
              </span>
            </div>
          ))}
        </div>
      </section>

      {/* Recent Activity: Experiments + Papers */}
      <section className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="rounded-2xl border border-white/[0.07] bg-[#0d1323]/80 p-5">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-semibold text-white flex items-center gap-2">
              <FlaskConical className="w-4 h-4 text-violet-300" />
              最近自动实验记录
            </h3>
            <button
              type="button"
              onClick={() => onNavigate('experiments')}
              className="text-xs text-cyan-300 hover:text-cyan-200"
            >
              进入实验室 →
            </button>
          </div>
          {data?.recent_experiments?.length ? (
            <div className="space-y-2.5">
              {data.recent_experiments.map((exp) => (
                <button
                  key={exp.id}
                  type="button"
                  onClick={() => {
                    onOpenExperiment?.(exp.id)
                    onNavigate('experiments')
                  }}
                  className="w-full text-left rounded-xl border border-white/[0.06] bg-slate-950/50 hover:border-violet-400/40 p-3.5 transition-colors flex items-center justify-between gap-3"
                >
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-slate-100 truncate">{exp.title}</p>
                    <p className="text-[11px] text-slate-500 mt-0.5">
                      {exp.preset} · 已记录 {exp.metric_count} 项证据指标
                    </p>
                  </div>
                  <span
                    className={`shrink-0 rounded-full px-2.5 py-0.5 text-[11px] ${
                      exp.status === 'completed'
                        ? 'bg-emerald-500/15 text-emerald-300'
                        : exp.status === 'running'
                        ? 'bg-amber-500/15 text-amber-300'
                        : 'bg-rose-500/15 text-rose-300'
                    }`}
                  >
                    {exp.status === 'completed' ? '已完成' : exp.status === 'running' ? '运行中' : '失败'}
                  </span>
                </button>
              ))}
            </div>
          ) : (
            <div className="rounded-xl border border-dashed border-white/10 p-6 text-center text-xs text-slate-500">
              暂无实验记录。点击「立即运行自动实验」即可一键跑通基准或自定义 Idea 实验。
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-white/[0.07] bg-[#0d1323]/80 p-5">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-semibold text-white flex items-center gap-2">
              <PenTool className="w-4 h-4 text-rose-300" />
              最近生成的核验论文
            </h3>
            <button
              type="button"
              onClick={() => onNavigate('papers')}
              className="text-xs text-cyan-300 hover:text-cyan-200"
            >
              进入论文中心 →
            </button>
          </div>
          {data?.recent_papers?.length ? (
            <div className="space-y-2.5">
              {data.recent_papers.map((paper) => (
                <button
                  key={paper.id}
                  type="button"
                  onClick={() => {
                    onOpenPaper?.(paper.id)
                    onNavigate('papers')
                  }}
                  className="w-full text-left rounded-xl border border-white/[0.06] bg-slate-950/50 hover:border-rose-400/40 p-3.5 transition-colors flex items-center justify-between gap-3"
                >
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-slate-100 truncate">{paper.title}</p>
                    <p className="text-[11px] text-slate-500 mt-0.5">
                      核验通过 {paper.accepted_claims} 条 · 拦截 {paper.rejected_claims} 条幻觉
                    </p>
                  </div>
                  <div className="text-right shrink-0">
                    <span className="text-sm font-semibold text-emerald-300 tabular-nums">
                      {paper.overall_score}/10
                    </span>
                    <p className="text-[10px] text-slate-400">{paper.decision}</p>
                  </div>
                </button>
              ))}
            </div>
          ) : (
            <div className="rounded-xl border border-dashed border-white/10 p-6 text-center text-xs text-slate-500">
              暂无论文产出。完成自动实验后即可一键生成经过 Project 01 数值核验的学术论文。
            </div>
          )}
        </div>
      </section>
    </div>
  )
}
