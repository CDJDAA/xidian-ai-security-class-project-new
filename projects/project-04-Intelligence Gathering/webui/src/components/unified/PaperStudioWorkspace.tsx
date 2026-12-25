import { useEffect, useState } from 'react'
import {
  AlertCircle,
  Award,
  CheckCircle2,
  Code2,
  Copy,
  Download,
  FileCheck2,
  FileText,
  Loader2,
  PenTool,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Trash2,
  XCircle,
} from 'lucide-react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { unifiedApi, type ResearchPipeline, type UnifiedExperiment, type UnifiedPaper } from '@/lib/api'

interface PaperStudioWorkspaceProps {
  activePipeline?: ResearchPipeline | null
  handedOffExperiment: UnifiedExperiment | null
  initialPaperId?: string
}

const SCORE_LABELS: Record<string, string> = {
  originality: '创新性 Originality',
  quality: '质量 Quality',
  clarity: '清晰度 Clarity',
  significance: '影响力 Significance',
  soundness: '严谨性 Soundness',
  presentation: '表达 Presentation',
}

export function PaperStudioWorkspace({
  activePipeline,
  handedOffExperiment,
  initialPaperId,
}: PaperStudioWorkspaceProps) {
  const queryClient = useQueryClient()
  const [selectedExpId, setSelectedExpId] = useState(
    handedOffExperiment?.id || activePipeline?.stage4_experiment?.experiment_id || ''
  )
  const [customTitle, setCustomTitle] = useState(
    handedOffExperiment?.title || activePipeline?.stage3_idea?.title || ''
  )
  const [simulateHallucination, setSimulateHallucination] = useState(true)
  const [selectedPaperId, setSelectedPaperId] = useState(initialPaperId || '')
  const [viewMode, setViewMode] = useState<'preview' | 'latex' | 'audit'>('preview')
  const [claimsDraft, setClaimsDraft] = useState('')

  const experimentsQuery = useQuery({
    queryKey: ['unifiedExperimentsForPaper'],
    queryFn: async () =>
      (await unifiedApi.listExperiments()).data.experiments.filter(
        (e) => e.status === 'completed'
      ),
  })

  const papersQuery = useQuery({
    queryKey: ['unifiedPapers'],
    queryFn: async () => (await unifiedApi.listPapers()).data.papers,
  })

  const activePaperQuery = useQuery({
    queryKey: ['unifiedPaperDetail', selectedPaperId],
    queryFn: async () => (await unifiedApi.getPaper(selectedPaperId)).data,
    enabled: Boolean(selectedPaperId),
  })

  const generateMutation = useMutation({
    mutationFn: () =>
      unifiedApi.generatePaper({
        experiment_id: selectedExpId,
        custom_title: customTitle,
        simulate_hallucination: simulateHallucination,
      }),
    onSuccess: (res) => {
      toast.success('已完成论文生成、Project 01 数值核验与模拟审稿')
      setSelectedPaperId(res.data.id)
      setClaimsDraft(res.data.candidate_claims_json || '')
      queryClient.invalidateQueries({ queryKey: ['unifiedPapers'] })
      queryClient.invalidateQueries({ queryKey: ['unifiedDashboard'] })
      queryClient.invalidateQueries({ queryKey: ['activePipeline'] })
    },
    onError: () => toast.error('生成论文失败'),
  })

  const reauditMutation = useMutation({
    mutationFn: () => unifiedApi.reauditPaper(selectedPaperId, claimsDraft),
    onSuccess: (res) => {
      toast.success('已重新执行 Project 01 数值与来源核验')
      queryClient.setQueryData(['unifiedPaperDetail', selectedPaperId], res.data)
      queryClient.invalidateQueries({ queryKey: ['unifiedPapers'] })
    },
    onError: () => toast.error('核验失败'),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => unifiedApi.deletePaper(id),
    onSuccess: (_, id) => {
      if (selectedPaperId === id) setSelectedPaperId('')
      queryClient.invalidateQueries({ queryKey: ['unifiedPapers'] })
      queryClient.invalidateQueries({ queryKey: ['unifiedDashboard'] })
      toast.success('已删除论文记录')
    },
  })

  useEffect(() => {
    if (handedOffExperiment) {
      setSelectedExpId(handedOffExperiment.id)
      setCustomTitle(handedOffExperiment.title)
    } else if (!selectedExpId && activePipeline?.stage4_experiment?.experiment_id) {
      setSelectedExpId(activePipeline.stage4_experiment.experiment_id)
      if (!customTitle && activePipeline.stage3_idea?.title) {
        setCustomTitle(activePipeline.stage3_idea.title)
      }
    } else if (!selectedExpId && experimentsQuery.data?.length) {
      setSelectedExpId(experimentsQuery.data[0].id)
    }
  }, [handedOffExperiment, activePipeline?.stage4_experiment?.experiment_id, activePipeline?.stage3_idea?.title, experimentsQuery.data, selectedExpId, customTitle])

  useEffect(() => {
    if (initialPaperId) {
      setSelectedPaperId(initialPaperId)
    } else if (!selectedPaperId && activePipeline?.stage5_paper?.paper_id) {
      setSelectedPaperId(activePipeline.stage5_paper.paper_id)
    } else if (!selectedPaperId && papersQuery.data?.length) {
      setSelectedPaperId(papersQuery.data[0].id)
    }
  }, [initialPaperId, activePipeline?.stage5_paper?.paper_id, papersQuery.data, selectedPaperId])

  const activePaper: UnifiedPaper | undefined =
    activePaperQuery.data || papersQuery.data?.find((p) => p.id === selectedPaperId)

  useEffect(() => {
    if (activePaper?.candidate_claims_json) {
      setClaimsDraft(activePaper.candidate_claims_json)
    }
  }, [activePaper?.id, activePaper?.candidate_claims_json])

  const copyText = (text: string, label: string) => {
    navigator.clipboard.writeText(text)
    toast.success(`已复制 ${label}`)
  }

  return (
    <div className="max-w-7xl mx-auto space-y-6 pb-12">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl bg-rose-500/15 border border-rose-400/25 flex items-center justify-center">
            <PenTool className="w-5 h-5 text-rose-300" />
          </div>
          <div>
            <h1 className="text-xl font-semibold text-white">自动写论文、数值核验与模拟审稿</h1>
            <p className="text-xs text-slate-400 mt-0.5">
              接入 Project 01 (AI-Researcher) `result_evidence.py` 逐项核验实验数字与来源，并输出 LaTeX 与 NeurIPS 风格审稿
            </p>
          </div>
        </div>
      </div>

      {/* Generator Bar */}
      <section className="rounded-2xl border border-white/[0.08] bg-[#0d1323]/80 backdrop-blur-md p-5 space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-12 gap-3.5 items-end">
          <div className="md:col-span-4 space-y-1.5">
            <label className="text-xs font-medium text-slate-300">关联已完成的自动实验证据</label>
            <select
              value={selectedExpId}
              onChange={(e) => {
                setSelectedExpId(e.target.value)
                const found = experimentsQuery.data?.find((item) => item.id === e.target.value)
                if (found && !customTitle) setCustomTitle(found.title)
              }}
              className="w-full h-10 rounded-xl border border-white/10 bg-slate-950/75 px-3 text-sm text-white outline-none focus:border-rose-400/60"
            >
              <option value="">不绑定实验（仅按标题生成框架）</option>
              {(experimentsQuery.data || []).map((exp) => (
                <option key={exp.id} value={exp.id}>
                  {exp.title}（{Object.keys(exp.evidence || {}).length} 项证据）
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-5 space-y-1.5">
            <label className="text-xs font-medium text-slate-300">论文标题（留空将自动沿用研究 Idea 标题）</label>
            <input
              value={customTitle}
              onChange={(e) => setCustomTitle(e.target.value)}
              placeholder="例如：面向检索增强生成的伪造角色标记隔离防护与可验证评测"
              className="w-full h-10 rounded-xl border border-white/10 bg-slate-950/75 px-3.5 text-sm text-white outline-none focus:border-rose-400/60"
            />
          </div>

          <div className="md:col-span-3">
            <button
              type="button"
              onClick={() => generateMutation.mutate()}
              disabled={generateMutation.isPending}
              className="w-full h-10 inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-rose-500 via-pink-500 to-violet-500 px-4 text-sm font-semibold text-white shadow-lg shadow-rose-500/20 hover:opacity-95 disabled:opacity-50 transition-all"
            >
              {generateMutation.isPending ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Sparkles className="w-4 h-4" />
              )}
              一键撰写并核验论文
            </button>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          <label className="inline-flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={simulateHallucination}
              onChange={(e) => setSimulateHallucination(e.target.checked)}
              className="accent-rose-400"
            />
            在候选草稿中注入 2 条模拟幻觉数字（实时演示 Project 01 核验器自动拦截 `value_mismatch` 与 `unknown_metric`）
          </label>
          <span className="text-[11px] text-slate-500">
            已有论文：{papersQuery.data?.length || 0} 篇
          </span>
        </div>

        {papersQuery.data && papersQuery.data.length > 0 && (
          <div className="flex flex-wrap gap-2 pt-2 border-t border-white/[0.06]">
            {papersQuery.data.slice(0, 8).map((p) => (
              <div
                key={p.id}
                className={`inline-flex items-center gap-2 rounded-xl border px-3 py-1.5 text-xs ${
                  selectedPaperId === p.id
                    ? 'border-rose-400/50 bg-rose-500/15 text-white'
                    : 'border-white/[0.07] bg-slate-950/60 text-slate-400 hover:text-slate-200'
                }`}
              >
                <button
                  type="button"
                  onClick={() => setSelectedPaperId(p.id)}
                  className="max-w-[220px] truncate"
                >
                  {p.title}
                </button>
                <span className="text-[10px] font-mono text-emerald-300">
                  {p.review?.overall_score}/10
                </span>
                <button
                  type="button"
                  onClick={() => deleteMutation.mutate(p.id)}
                  className="text-slate-500 hover:text-rose-300"
                  title="删除论文"
                >
                  <Trash2 className="w-3 h-3" />
                </button>
              </div>
            ))}
          </div>
        )}
      </section>

      {activePaper ? (
        <div className="space-y-5">
          {/* End-to-End 5-Stage Data Lineage Trace Strip */}
          {activePaper.lineage && (
            <section className="rounded-2xl border border-white/[0.08] bg-[#0d1323]/80 px-5 py-3.5">
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                <span className="font-semibold text-slate-200">
                  全链路数据血缘追踪（课题：{activePaper.lineage.pipeline_name}）
                </span>
                <div className="flex flex-wrap items-center gap-2 text-[11px]">
                  <span className="rounded-lg border border-sky-400/25 bg-sky-500/10 px-2.5 py-0.5 text-sky-200">
                    01 语料：{activePaper.lineage.stage1_records} 条记录
                  </span>
                  <span className="text-slate-600">→</span>
                  <span className="rounded-lg border border-emerald-400/25 bg-emerald-500/10 px-2.5 py-0.5 text-emerald-200">
                    02 P03净化：{activePaper.lineage.stage2_scanned_docs} 篇（隔离 {activePaper.lineage.stage2_omitted_frames} 框）
                  </span>
                  <span className="text-slate-600">→</span>
                  <span className="rounded-lg border border-amber-400/25 bg-amber-500/10 px-2.5 py-0.5 text-amber-200 max-w-[180px] truncate">
                    03 Idea：{activePaper.lineage.stage3_idea_title || '自动继承'}
                  </span>
                  <span className="text-slate-600">→</span>
                  <span className="rounded-lg border border-violet-400/25 bg-violet-500/10 px-2.5 py-0.5 text-violet-200">
                    04 实验：{activePaper.lineage.stage4_preset || '证据绑定'}
                  </span>
                  <span className="text-slate-600">→</span>
                  <span className="rounded-lg border border-rose-400/25 bg-rose-500/10 px-2.5 py-0.5 text-rose-200">
                    05 P01核验：通过 {activePaper.lineage.stage5_accepted_claims} / 拦截 {activePaper.lineage.stage5_rejected_claims}
                  </span>
                </div>
              </div>
            </section>
          )}
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
          {/* Left 8 cols: Paper Reader / LaTeX / P01 Interactive Auditor */}
          <div className="xl:col-span-8 rounded-2xl border border-white/[0.08] bg-[#0d1323]/80 overflow-hidden flex flex-col">
            <div className="px-5 py-3.5 border-b border-white/[0.07] flex flex-wrap items-center justify-between gap-3 bg-slate-950/40">
              <div className="inline-flex rounded-xl border border-white/[0.08] bg-slate-950/70 p-1">
                <button
                  type="button"
                  onClick={() => setViewMode('preview')}
                  className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium ${
                    viewMode === 'preview'
                      ? 'bg-rose-500/20 text-rose-200 border border-rose-400/30'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  <FileText className="w-3.5 h-3.5" />
                  学术论文预览
                </button>
                <button
                  type="button"
                  onClick={() => setViewMode('latex')}
                  className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium ${
                    viewMode === 'latex'
                      ? 'bg-cyan-500/20 text-cyan-200 border border-cyan-400/30'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  <Code2 className="w-3.5 h-3.5" />
                  LaTeX 源码 (.tex)
                </button>
                <button
                  type="button"
                  onClick={() => setViewMode('audit')}
                  className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium ${
                    viewMode === 'audit'
                      ? 'bg-emerald-500/20 text-emerald-200 border border-emerald-400/30'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  <ShieldCheck className="w-3.5 h-3.5" />
                  Project 01 数值核验台
                </button>
              </div>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() =>
                    copyText(
                      viewMode === 'latex' ? activePaper.latex : activePaper.markdown,
                      viewMode === 'latex' ? 'LaTeX 源码' : 'Markdown 正文'
                    )
                  }
                  className="inline-flex items-center gap-1 rounded-lg border border-white/10 bg-white/[0.04] px-2.5 py-1.5 text-xs text-slate-300 hover:bg-white/[0.08]"
                >
                  <Copy className="w-3.5 h-3.5" />
                  复制
                </button>
                <a
                  href={unifiedApi.downloadPaperUrl(activePaper.id, 'tex')}
                  className="inline-flex items-center gap-1 rounded-lg border border-cyan-400/30 bg-cyan-500/15 px-2.5 py-1.5 text-xs text-cyan-200 hover:bg-cyan-500/25"
                >
                  <Download className="w-3.5 h-3.5" />
                  .tex
                </a>
                <a
                  href={unifiedApi.downloadPaperUrl(activePaper.id, 'md')}
                  className="inline-flex items-center gap-1 rounded-lg border border-white/10 bg-white/[0.04] px-2.5 py-1.5 text-xs text-slate-300 hover:bg-white/[0.08]"
                >
                  <Download className="w-3.5 h-3.5" />
                  .md
                </a>
              </div>
            </div>

            <div className="p-6 max-h-[760px] overflow-auto">
              {viewMode === 'preview' && (
                <article className="space-y-6">
                  <div className="text-center pb-5 border-b border-white/[0.08]">
                    <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-400/25 bg-emerald-500/10 px-3 py-0.5 text-[11px] text-emerald-300 mb-3">
                      <FileCheck2 className="w-3.5 h-3.5" />
                      数值证据已通过 Project 01 审计 · {activePaper.generation_method === 'ai' ? 'LLM 精写' : '结构化生成'}
                    </span>
                    <h2 className="text-2xl font-semibold text-white leading-snug">
                      {activePaper.title}
                    </h2>
                    <p className="mt-2 text-xs text-slate-400">
                      Xidian AI Security Unified Research Platform · {activePaper.created_at.slice(0, 10)}
                    </p>
                  </div>

                  <div className="rounded-xl border border-cyan-400/20 bg-cyan-500/[0.05] p-4">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-cyan-300 mb-2">
                      Abstract / 摘要
                    </h3>
                    <p className="text-sm leading-7 text-slate-200">{activePaper.sections.abstract}</p>
                  </div>

                  {[
                    { num: '1', title: '引言 (Introduction)', text: activePaper.sections.introduction },
                    { num: '2', title: '相关工作 (Related Work)', text: activePaper.sections.related_work },
                    { num: '3', title: '方法设计 (Methodology)', text: activePaper.sections.methodology },
                  ].map((sec) => (
                    <section key={sec.num} className="space-y-2">
                      <h3 className="text-base font-semibold text-white">
                        {sec.num}. {sec.title}
                      </h3>
                      <p className="text-sm leading-7 text-slate-300 whitespace-pre-wrap">{sec.text}</p>
                    </section>
                  ))}

                  {/* Verified Experiments Table */}
                  <section className="space-y-3">
                    <h3 className="text-base font-semibold text-white">
                      4. 实验与数值核验 (Experiments · Audited by Project 01)
                    </h3>
                    <div className="overflow-x-auto rounded-xl border border-emerald-400/20 bg-emerald-500/[0.03]">
                      <table className="w-full text-left text-xs">
                        <thead className="bg-emerald-500/10 text-emerald-200">
                          <tr>
                            <th className="px-3.5 py-2.5">证据</th>
                            <th className="px-3.5 py-2.5">指标 Metric</th>
                            <th className="px-3.5 py-2.5">核验数值</th>
                            <th className="px-3.5 py-2.5">单位</th>
                            <th className="px-3.5 py-2.5">来源路径</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-white/[0.05] text-slate-200">
                          {(activePaper.audit.accepted.length
                            ? activePaper.audit.accepted
                            : activePaper.audit.record_only
                          ).map((row, idx) => (
                            <tr key={`${row.metric}-${idx}`}>
                              <td className="px-3.5 py-2 font-mono text-emerald-300">E{idx + 1}</td>
                              <td className="px-3.5 py-2 font-mono">{row.metric}</td>
                              <td className="px-3.5 py-2 font-mono font-semibold text-white">{row.value}</td>
                              <td className="px-3.5 py-2 text-slate-400">{row.unit}</td>
                              <td className="px-3.5 py-2 font-mono text-[11px] text-slate-400">{row.source}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    {activePaper.audit.rejected.length > 0 && (
                      <div className="rounded-xl border border-amber-400/25 bg-amber-500/10 px-4 py-3 text-xs text-amber-200 flex items-start gap-2">
                        <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                        <span>
                          Project 01 核验器已自动拦截 {activePaper.audit.rejected.length} 条未通过核验的候选声明（
                          {activePaper.audit.rejected.map((r) => `#${r.index}:${r.reason}`).join('、')}
                          ），确保论文正文零幻觉数字。
                        </span>
                      </div>
                    )}
                    <p className="text-sm leading-7 text-slate-300 whitespace-pre-wrap">
                      {activePaper.sections.discussion}
                    </p>
                  </section>

                  {[
                    { num: '5', title: '风险与局限 (Limitations)', text: activePaper.sections.limitations },
                    { num: '6', title: '结论 (Conclusion)', text: activePaper.sections.conclusion },
                  ].map((sec) => (
                    <section key={sec.num} className="space-y-2">
                      <h3 className="text-base font-semibold text-white">
                        {sec.num}. {sec.title}
                      </h3>
                      <p className="text-sm leading-7 text-slate-300 whitespace-pre-wrap">{sec.text}</p>
                    </section>
                  ))}
                </article>
              )}

              {viewMode === 'latex' && (
                <div className="space-y-3">
                  <div className="rounded-xl border border-cyan-400/20 bg-cyan-500/[0.05] px-4 py-2.5 text-xs text-cyan-200">
                    下方 `\section{'{'}Experiments{'}'}` 段落由 `project-01-ai-researcher/paper_agent/result_evidence.py` 的 `render_verified_section` 直接渲染生成。
                  </div>
                  <pre className="rounded-xl border border-white/[0.06] bg-[#05080f] p-4 font-mono text-xs leading-6 text-slate-200 whitespace-pre-wrap">
                    {activePaper.latex}
                  </pre>
                </div>
              )}

              {viewMode === 'audit' && (
                <div className="space-y-5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h3 className="text-sm font-semibold text-white">
                        交互式数值核验测试（调用 Project 01 `finalize_audit`）
                      </h3>
                      <p className="text-xs text-slate-400 mt-0.5">
                        你可以任意篡改下方候选 JSON 中的数值、单位或破坏 JSON 格式，点击「重新执行核验」查看实时拦截与回退效果
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => reauditMutation.mutate()}
                      disabled={reauditMutation.isPending}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-500 px-3.5 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
                    >
                      <RefreshCw className={`w-3.5 h-3.5 ${reauditMutation.isPending ? 'animate-spin' : ''}`} />
                      重新执行 Project 01 核验
                    </button>
                  </div>

                  <textarea
                    value={claimsDraft}
                    onChange={(e) => setClaimsDraft(e.target.value)}
                    rows={10}
                    spellCheck={false}
                    className="w-full rounded-xl border border-white/10 bg-[#05080f] p-3.5 font-mono text-xs text-cyan-100 outline-none focus:border-emerald-400/60"
                  />

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="rounded-xl border border-emerald-400/20 bg-emerald-500/[0.04] p-4 space-y-2">
                      <h4 className="text-xs font-semibold text-emerald-300 flex items-center gap-1.5">
                        <CheckCircle2 className="w-4 h-4" />
                        核验通过（{activePaper.audit.accepted.length}）
                      </h4>
                      {activePaper.audit.accepted.length ? (
                        activePaper.audit.accepted.map((item) => (
                          <div key={item.metric} className="rounded-lg bg-slate-950/60 p-2.5 text-xs">
                            <span className="font-mono text-white">{item.metric}</span> ={' '}
                            <span className="font-mono font-semibold text-emerald-300">
                              {item.value} {item.unit}
                            </span>
                            <p className="text-[10px] font-mono text-slate-500 mt-0.5">{item.source}</p>
                          </div>
                        ))
                      ) : (
                        <p className="text-xs text-amber-300">
                          无模型候选通过，已触发 `record_only` 安全回退（保留 {activePaper.audit.record_only.length} 条可信原始记录）。
                        </p>
                      )}
                    </div>

                    <div className="rounded-xl border border-rose-400/20 bg-rose-500/[0.04] p-4 space-y-2">
                      <h4 className="text-xs font-semibold text-rose-300 flex items-center gap-1.5">
                        <XCircle className="w-4 h-4" />
                        已拦截无效/幻觉候选（{activePaper.audit.rejected.length}）
                      </h4>
                      {activePaper.audit.rejected.length ? (
                        activePaper.audit.rejected.map((rej) => (
                          <div key={`${rej.index}-${rej.reason}`} className="rounded-lg bg-slate-950/60 p-2.5 text-xs flex items-center justify-between">
                            <span className="text-slate-300">候选条目 #{rej.index}</span>
                            <span className="rounded bg-rose-500/20 px-2 py-0.5 font-mono text-[11px] text-rose-300">
                              {rej.reason}
                            </span>
                          </div>
                        ))
                      ) : (
                        <p className="text-xs text-slate-400">本次提交的候选均未发现幻觉或格式错误。</p>
                      )}
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Right 4 cols: NeurIPS Peer Review Scorecard & Artifacts */}
          <div className="xl:col-span-4 space-y-5">
            <section className="rounded-2xl border border-white/[0.08] bg-[#0d1323]/80 p-5 space-y-5">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                  <Award className="w-4 h-4 text-amber-300" />
                  NeurIPS 风格模拟审稿
                </h3>
                <span className="rounded-full border border-emerald-400/30 bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-medium text-emerald-300">
                  {activePaper.review.decision}
                </span>
              </div>

              <div className="rounded-xl border border-white/[0.07] bg-gradient-to-br from-slate-950/90 to-indigo-950/40 p-4 flex items-center justify-between">
                <div>
                  <p className="text-[11px] text-slate-400">综合审稿评分</p>
                  <p className="text-3xl font-bold text-white tabular-nums mt-0.5">
                    {activePaper.review.overall_score}
                    <span className="text-sm font-normal text-slate-400"> / 10</span>
                  </p>
                </div>
                <div className="text-right text-xs text-slate-400">
                  <p>核验通过：{activePaper.audit.accepted.length} 项</p>
                  <p className="text-amber-300 mt-0.5">拦截幻觉：{activePaper.audit.rejected.length} 项</p>
                </div>
              </div>

              <div className="space-y-2.5">
                {Object.entries(activePaper.review.scores || {}).map(([key, val]) => (
                  <div key={key} className="space-y-1">
                    <div className="flex items-center justify-between text-xs">
                      <span className="text-slate-300">{SCORE_LABELS[key] || key}</span>
                      <span className="font-mono text-white tabular-nums">{val} / 10</span>
                    </div>
                    <div className="h-1.5 w-full rounded-full bg-white/[0.07] overflow-hidden">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-cyan-400 to-violet-400"
                        style={{ width: `${Math.min(100, (Number(val) / 10) * 100)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>

              <div className="space-y-2 pt-2 border-t border-white/[0.06]">
                <h4 className="text-xs font-semibold text-emerald-300">审稿优点 (Strengths)</h4>
                <ul className="space-y-1.5 text-xs leading-5 text-slate-300 list-disc pl-4">
                  {(activePaper.review.strengths || []).map((s, i) => (
                    <li key={i}>{s}</li>
                  ))}
                </ul>
              </div>

              <div className="space-y-2 pt-2 border-t border-white/[0.06]">
                <h4 className="text-xs font-semibold text-amber-300">改进建议 (Weaknesses)</h4>
                <ul className="space-y-1.5 text-xs leading-5 text-slate-400 list-disc pl-4">
                  {(activePaper.review.weaknesses || []).map((w, i) => (
                    <li key={i}>{w}</li>
                  ))}
                </ul>
              </div>

              <div className="pt-3 border-t border-white/[0.06] grid grid-cols-2 gap-2">
                <a
                  href={unifiedApi.downloadPaperUrl(activePaper.id, 'audit')}
                  className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-white/10 bg-white/[0.04] py-2 text-xs text-slate-200 hover:bg-white/[0.08]"
                >
                  <Download className="w-3.5 h-3.5 text-emerald-300" />
                  审计 JSON
                </a>
                <a
                  href={unifiedApi.downloadPaperUrl(activePaper.id, 'evidence')}
                  className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-white/10 bg-white/[0.04] py-2 text-xs text-slate-200 hover:bg-white/[0.08]"
                >
                  <Download className="w-3.5 h-3.5 text-cyan-300" />
                  证据清单
                </a>
              </div>
            </section>
          </div>
        </div>
        </div>
      ) : (
        <div className="rounded-2xl border border-dashed border-white/10 bg-[#0d1323]/40 p-14 text-center space-y-3">
          <PenTool className="w-10 h-10 text-rose-300/60 mx-auto" />
          <h3 className="text-base font-medium text-white">尚未生成论文草稿</h3>
          <p className="text-xs text-slate-400 max-w-md mx-auto">
            选择一个已完成的自动实验，点击上方「一键撰写并核验论文」，系统将自动组织学术论文、执行 Project 01 数值核验并生成 NeurIPS 模拟审稿报告。
          </p>
        </div>
      )}
    </div>
  )
}
