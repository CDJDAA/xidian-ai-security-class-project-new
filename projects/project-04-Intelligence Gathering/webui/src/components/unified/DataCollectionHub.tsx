import { useState } from 'react'
import { ArrowRight, BarChart3, CheckCircle2, Database, Loader2, Radar, Search } from 'lucide-react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { unifiedApi, type ResearchPipeline } from '@/lib/api'
import { CrawlerConfigPanel } from '@/components/config/CrawlerConfigPanel'
import { DataExplorer } from '@/components/data/DataExplorer'
import { AnalysisWorkspace } from '@/components/analysis/AnalysisWorkspace'

interface DataCollectionHubProps {
  activePipeline?: ResearchPipeline | null
  onProceedToSafety?: () => void
  onOpenSettings?: () => void
}

export function DataCollectionHub({ activePipeline, onProceedToSafety, onOpenSettings }: DataCollectionHubProps) {
  const queryClient = useQueryClient()
  const [tab, setTab] = useState<'crawl' | 'library' | 'analysis'>('crawl')

  const syncMutation = useMutation({
    mutationFn: () => unifiedApi.syncStage1(),
    onSuccess: (res) => {
      const s1 = res.data.active.stage1_data
      toast.success(
        `已同步课题数据：${s1?.raw_file_count || 0} 份采集文件 / ${s1?.record_count || 0} 条情报记录`
      )
      queryClient.invalidateQueries({ queryKey: ['activePipeline'] })
      queryClient.invalidateQueries({ queryKey: ['unifiedDashboard'] })
      onProceedToSafety?.()
    },
    onError: () => toast.error('同步阶段 01 数据失败'),
  })

  const s1 = activePipeline?.stage1_data

  return (
    <div className="max-w-7xl mx-auto space-y-6 pb-12">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl bg-sky-500/15 border border-sky-400/25 flex items-center justify-center">
            <Radar className="w-5 h-5 text-sky-300" />
          </div>
          <div>
            <h1 className="text-xl font-semibold text-white">01 · 多源数据收集与智能分析</h1>
            <p className="text-xs text-slate-400 mt-0.5">
              Project 04 采集社媒与学术数据并分析研究主题，完成后点击右侧按钮将数据流转至「02 安全知识库与净化」
            </p>
          </div>
        </div>

        <div className="inline-flex rounded-xl border border-white/[0.08] bg-slate-950/70 p-1">
          <button
            type="button"
            onClick={() => setTab('crawl')}
            className={`flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-medium transition-all ${
              tab === 'crawl'
                ? 'bg-sky-500/20 text-sky-200 border border-sky-400/30'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <Search className="w-3.5 h-3.5" />
            新建采集任务
          </button>
          <button
            type="button"
            onClick={() => setTab('library')}
            className={`flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-medium transition-all ${
              tab === 'library'
                ? 'bg-cyan-500/20 text-cyan-200 border border-cyan-400/30'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <Database className="w-3.5 h-3.5" />
            采集结果库
          </button>
          <button
            type="button"
            onClick={() => setTab('analysis')}
            className={`flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-medium transition-all ${
              tab === 'analysis'
                ? 'bg-indigo-500/20 text-indigo-200 border border-indigo-400/30'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <BarChart3 className="w-3.5 h-3.5" />
            智能内容分析
          </button>
        </div>
      </div>

      {/* Stage 01 -> Stage 02 Handoff Bar */}
      <section className="rounded-2xl border border-sky-400/25 bg-sky-500/[0.06] px-5 py-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-start gap-3 min-w-0">
          <CheckCircle2 className={`w-5 h-5 shrink-0 mt-0.5 ${s1 ? 'text-emerald-400' : 'text-sky-300'}`} />
          <div className="min-w-0">
            <p className="text-xs font-semibold text-white">
              当前课题数据衔接：{activePipeline?.name || '默认 AI 安全研究课题'}
            </p>
            <p className="text-xs text-slate-300 mt-0.5">
              {s1
                ? `已同步 ${s1.raw_file_count} 份原始采集文件、${s1.analysis_file_count} 份分析报告、${s1.record_count} 条情报记录与 ${s1.trend_count} 个热点趋势`
                : '尚未将本地采集与分析结果同步到当前课题流水线（即使暂无社媒爬虫数据，也会自动纳管课程内置安全文献库）'}
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => syncMutation.mutate()}
          disabled={syncMutation.isPending}
          className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-sky-500 to-emerald-500 px-4 py-2 text-xs font-semibold text-slate-950 shadow-md shadow-sky-500/20 hover:opacity-95 disabled:opacity-50"
        >
          {syncMutation.isPending ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : null}
          同步数据并流转至 02 安全净化
          <ArrowRight className="w-3.5 h-3.5" />
        </button>
      </section>

      {tab === 'crawl' && (
        <div className="rounded-2xl border border-white/[0.08] bg-[#0d1323]/80 backdrop-blur-md p-6">
          <CrawlerConfigPanel />
        </div>
      )}

      {tab === 'library' && (
        <div className="h-[calc(100vh-260px)] rounded-2xl border border-white/[0.08] bg-[#0d1323]/80 p-5 overflow-hidden">
          <DataExplorer />
        </div>
      )}

      {tab === 'analysis' && (
        <div className="rounded-2xl border border-white/[0.08] bg-[#0d1323]/80 p-6">
          <AnalysisWorkspace onOpenSettings={onOpenSettings} />
        </div>
      )}
    </div>
  )
}
