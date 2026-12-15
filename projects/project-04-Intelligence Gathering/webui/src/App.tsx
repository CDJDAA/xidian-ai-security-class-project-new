import { useState } from 'react'
import {
  CheckCircle2,
  ChevronRight,
  Compass,
  FlaskConical,
  FolderKanban,
  Lightbulb,
  PenTool,
  Plus,
  Radar,
  Settings2,
  ShieldCheck,
  Sparkles,
} from 'lucide-react'
import { Toaster, toast } from 'sonner'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { unifiedApi, type ResearchPipeline, type UnifiedExperiment } from '@/lib/api'
import { DashboardWorkspace, type UnifiedView } from '@/components/unified/DashboardWorkspace'
import { DataCollectionHub } from '@/components/unified/DataCollectionHub'
import { SafeRagWorkspace } from '@/components/unified/SafeRagWorkspace'
import { IdeaStudioWorkspace } from '@/components/unified/IdeaStudioWorkspace'
import { ExperimentLabWorkspace, type HandedOffIdea } from '@/components/unified/ExperimentLabWorkspace'
import { PaperStudioWorkspace } from '@/components/unified/PaperStudioWorkspace'
import { SystemHub } from '@/components/unified/SystemHub'
import { EnvironmentCheck, isEnvChecked } from '@/components/env/EnvironmentCheck'
import { LicenseDisclaimer, isLicenseAccepted } from '@/components/license/LicenseDisclaimer'

const PIPELINE_NAV: {
  id: UnifiedView
  step: string
  label: string
  short: string
  icon: typeof Radar
  accent: string
  doneKey: keyof Pick<
    ResearchPipeline,
    'stage1_data' | 'stage2_safety' | 'stage3_idea' | 'stage4_experiment' | 'stage5_paper'
  >
}[] = [
  { id: 'collect', step: '01', label: '数据收集与分析', short: '数据收集', icon: Radar, accent: 'text-sky-300', doneKey: 'stage1_data' },
  { id: 'knowledge', step: '02', label: '安全知识库与 RAG', short: '安全净化', icon: ShieldCheck, accent: 'text-emerald-300', doneKey: 'stage2_safety' },
  { id: 'ideas', step: '03', label: '灵感构思 (Idea)', short: '想 Idea', icon: Lightbulb, accent: 'text-amber-300', doneKey: 'stage3_idea' },
  { id: 'experiments', step: '04', label: '自动实验实验室', short: '自动实验', icon: FlaskConical, accent: 'text-violet-300', doneKey: 'stage4_experiment' },
  { id: 'papers', step: '05', label: '论文撰写与审稿', short: '核验论文', icon: PenTool, accent: 'text-rose-300', doneKey: 'stage5_paper' },
]

function NavButton({
  icon: Icon,
  label,
  step,
  accent,
  active,
  done,
  onClick,
}: {
  icon: typeof Radar
  label: string
  step?: string
  accent?: string
  active: boolean
  done?: boolean
  onClick: () => void
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`group relative w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm transition-all ${
        active
          ? 'bg-gradient-to-r from-cyan-500/15 via-indigo-500/10 to-transparent text-white border border-cyan-400/25 shadow-sm'
          : 'text-slate-400 hover:bg-white/[0.04] hover:text-slate-100 border border-transparent'
      }`}
    >
      {active && (
        <span className="absolute left-0 top-2 bottom-2 w-0.5 rounded-r bg-gradient-to-b from-cyan-400 to-violet-400" />
      )}
      <Icon className={`w-4 h-4 shrink-0 ${active ? accent || 'text-cyan-300' : 'text-slate-500 group-hover:text-slate-300'}`} />
      <span className="truncate font-medium">{label}</span>
      {done ? (
        <CheckCircle2 className="ml-auto w-3.5 h-3.5 text-emerald-400 shrink-0" />
      ) : (
        step && (
          <span
            className={`ml-auto font-mono text-[10px] rounded-md px-1.5 py-0.5 ${
              active ? 'bg-white/10 text-cyan-200' : 'text-slate-600'
            }`}
          >
            {step}
          </span>
        )
      )}
    </button>
  )
}

function App() {
  const queryClient = useQueryClient()
  const [licenseAccepted, setLicenseAccepted] = useState(() => isLicenseAccepted())
  const [envChecked, setEnvChecked] = useState(() => isEnvChecked())
  const [view, setView] = useState<UnifiedView>('dashboard')
  const [showDisclaimer, setShowDisclaimer] = useState(false)

  // Cross-stage immediate handoff state (backed by persistent SQLite pipeline)
  const [handedOffIdea, setHandedOffIdea] = useState<HandedOffIdea | null>(null)
  const [handedOffExperiment, setHandedOffExperiment] = useState<UnifiedExperiment | null>(null)
  const [openExpId, setOpenExpId] = useState('')
  const [openPaperId, setOpenPaperId] = useState('')

  const dashboardQuery = useQuery({
    queryKey: ['unifiedDashboard'],
    queryFn: async () => (await unifiedApi.dashboard()).data,
    refetchInterval: 15000,
  })

  const pipelineQuery = useQuery({
    queryKey: ['activePipeline'],
    queryFn: async () => (await unifiedApi.currentPipeline()).data,
    refetchInterval: 10000,
  })

  const switchPipelineMutation = useMutation({
    mutationFn: (id: string) => unifiedApi.activatePipeline(id),
    onSuccess: (res) => {
      setHandedOffIdea(null)
      setHandedOffExperiment(null)
      setOpenExpId('')
      setOpenPaperId('')
      queryClient.setQueryData(['activePipeline'], res.data)
      toast.success(`已切换至课题：${res.data.active.name}`)
    },
  })

  const createPipelineMutation = useMutation({
    mutationFn: (name: string) => unifiedApi.createPipeline(name),
    onSuccess: (res) => {
      setHandedOffIdea(null)
      setHandedOffExperiment(null)
      setOpenExpId('')
      setOpenPaperId('')
      queryClient.setQueryData(['activePipeline'], res.data)
      toast.success(`已创建并切换至新课题：${res.data.active.name}`)
    },
  })

  const activePipeline = pipelineQuery.data?.active || null
  const allPipelines = pipelineQuery.data?.pipelines || []
  const readyModules = (dashboardQuery.data?.modules || []).filter((m) => m.ready).length
  const totalModules = (dashboardQuery.data?.modules || []).length || 4

  const handleSendIdeaToExperiment = (idea: HandedOffIdea) => {
    setHandedOffIdea(idea)
    setOpenExpId('')
    setView('experiments')
  }

  const handleSendExperimentToPaper = (exp: UnifiedExperiment) => {
    setHandedOffExperiment(exp)
    setOpenPaperId('')
    setView('papers')
  }

  const handleNewPipeline = () => {
    const name = window.prompt('请输入新研究课题名称：', 'AI 安全新课题')
    if (name && name.trim()) {
      createPipelineMutation.mutate(name.trim())
    }
  }

  return (
    <div className="h-screen overflow-hidden bg-[#070b14] text-slate-100 flex selection:bg-cyan-400/25 selection:text-cyan-100">
      {(!licenseAccepted || showDisclaimer) && (
        <LicenseDisclaimer
          onAccept={() => {
            setLicenseAccepted(true)
            setShowDisclaimer(false)
          }}
        />
      )}
      {licenseAccepted && !showDisclaimer && !envChecked && (
        <EnvironmentCheck onCheckComplete={() => setEnvChecked(true)} />
      )}

      {/* Left Sidebar Rail */}
      <aside className="w-[260px] shrink-0 bg-[#0b101d]/95 border-r border-white/[0.06] flex flex-col p-3.5 relative z-20">
        {/* Brand */}
        <button
          type="button"
          onClick={() => setView('dashboard')}
          className="flex items-center gap-3 px-2 py-2.5 mb-3 rounded-xl hover:bg-white/[0.03] transition-colors text-left"
        >
          <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-cyan-400 via-indigo-500 to-rose-400 p-[1px] shadow-lg shadow-cyan-500/20 shrink-0">
            <div className="w-full h-full rounded-[11px] bg-[#0b101d] flex items-center justify-center">
              <Sparkles className="w-4 h-4 text-cyan-300" />
            </div>
          </div>
          <div className="min-w-0">
            <p className="font-semibold text-sm text-white truncate">AI 安全科研平台</p>
            <p className="text-[11px] text-slate-400 truncate">Research OS · 统一课题总线</p>
          </div>
        </button>

        {/* Active Research Pipeline Switcher */}
        <div className="mb-4 rounded-xl border border-white/[0.07] bg-slate-950/65 p-2.5 space-y-2">
          <div className="flex items-center justify-between text-[10px] text-slate-400 px-0.5">
            <span className="inline-flex items-center gap-1 font-medium">
              <FolderKanban className="w-3 h-3 text-cyan-300" />
              当前研究课题
            </span>
            <button
              type="button"
              onClick={handleNewPipeline}
              className="inline-flex items-center gap-0.5 text-cyan-300 hover:text-cyan-200"
              title="新建独立研究课题"
            >
              <Plus className="w-3 h-3" />
              新建
            </button>
          </div>
          <select
            value={activePipeline?.id || ''}
            onChange={(e) => {
              if (e.target.value) switchPipelineMutation.mutate(e.target.value)
            }}
            className="w-full rounded-lg border border-white/10 bg-[#0b101d] px-2 py-1.5 text-xs text-slate-100 outline-none focus:border-cyan-400/50"
          >
            {allPipelines.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </div>

        <nav className="space-y-5 flex-1 overflow-y-auto pr-0.5">
          <div className="space-y-1">
            <p className="px-3 text-[10px] font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
              总览
            </p>
            <NavButton
              icon={Compass}
              label="科研驾驶舱"
              accent="text-cyan-300"
              active={view === 'dashboard'}
              onClick={() => setView('dashboard')}
            />
          </div>

          <div className="space-y-1">
            <p className="px-3 text-[10px] font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
              课题五阶段流水线
            </p>
            {PIPELINE_NAV.map((item) => (
              <NavButton
                key={item.id}
                icon={item.icon}
                label={item.label}
                step={item.step}
                accent={item.accent}
                active={view === item.id}
                done={Boolean(activePipeline?.[item.doneKey])}
                onClick={() => setView(item.id)}
              />
            ))}
          </div>

          <div className="space-y-1">
            <p className="px-3 text-[10px] font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
              系统管理
            </p>
            <NavButton
              icon={Settings2}
              label="运行日志与配置"
              accent="text-slate-200"
              active={view === 'system'}
              onClick={() => setView('system')}
            />
          </div>
        </nav>

        {/* Bottom Status Card */}
        <div className="mt-4 pt-3 border-t border-white/[0.06] space-y-2.5">
          <div className="rounded-xl border border-white/[0.07] bg-slate-950/60 p-3">
            <div className="flex items-center justify-between text-[11px]">
              <span className="text-slate-400">核心模块联动</span>
              <span className="inline-flex items-center gap-1.5 text-emerald-300 font-medium">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
                {readyModules}/{totalModules} 就绪
              </span>
            </div>
            <p className="mt-1.5 text-[10px] text-slate-500 truncate">
              P01核验 · P02实验 · P03防护 · P04采集
            </p>
          </div>
          <button
            type="button"
            onClick={() => setShowDisclaimer(true)}
            className="w-full text-left px-3 py-1.5 text-[11px] text-slate-500 hover:text-slate-300 transition-colors"
          >
            使用说明与开源许可
          </button>
        </div>
      </aside>

      {/* Main Content Stage */}
      <main className="flex-1 min-w-0 relative overflow-auto bg-[radial-gradient(ellipse_at_top,_rgba(56,189,248,0.08),transparent_50%),radial-gradient(ellipse_at_bottom_right,_rgba(139,92,246,0.07),transparent_45%)]">
        {/* Sticky Top Context Bar with Live 5-Stage Completion Stepper */}
        <header className="h-16 border-b border-white/[0.06] flex items-center justify-between px-6 sticky top-0 bg-[#070b14]/85 backdrop-blur-xl z-10 gap-4">
          <div className="hidden lg:flex items-center gap-1">
            {PIPELINE_NAV.map((step, index) => {
              const isCurrent = view === step.id
              const isDone = Boolean(activePipeline?.[step.doneKey])
              return (
                <div key={step.id} className="flex items-center">
                  <button
                    type="button"
                    onClick={() => setView(step.id)}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium transition-all ${
                      isCurrent
                        ? 'bg-white/[0.1] text-white border border-white/20'
                        : isDone
                        ? 'bg-emerald-500/10 text-emerald-200 border border-emerald-400/20 hover:bg-emerald-500/15'
                        : 'text-slate-400 hover:text-slate-200 hover:bg-white/[0.03] border border-transparent'
                    }`}
                  >
                    {isDone ? (
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                    ) : (
                      <span className={`font-mono text-[10px] ${isCurrent ? step.accent : 'text-slate-500'}`}>
                        {step.step}
                      </span>
                    )}
                    {step.short}
                  </button>
                  {index < PIPELINE_NAV.length - 1 && (
                    <ChevronRight className="w-3.5 h-3.5 text-slate-700 mx-0.5" />
                  )}
                </div>
              )
            })}
          </div>

          <div className="lg:hidden text-sm font-medium text-white">
            {view === 'dashboard'
              ? '科研驾驶舱'
              : view === 'system'
              ? '运行日志与配置'
              : PIPELINE_NAV.find((p) => p.id === view)?.label}
          </div>

          <div className="flex items-center gap-3 text-xs">
            <span className="inline-flex items-center gap-2 rounded-full border border-emerald-400/20 bg-emerald-500/10 px-3 py-1 text-emerald-200">
              <span className="w-2 h-2 rounded-full bg-emerald-400" />
              本地服务运行中
            </span>
          </div>
        </header>

        <div className="px-6 py-7">
          {view === 'dashboard' && (
            <DashboardWorkspace
              activePipeline={activePipeline}
              onNavigate={setView}
              onOpenExperiment={(expId) => setOpenExpId(expId)}
              onOpenPaper={(paperId) => setOpenPaperId(paperId)}
            />
          )}
          {view === 'collect' && (
            <DataCollectionHub
              activePipeline={activePipeline}
              onProceedToSafety={() => setView('knowledge')}
              onOpenSettings={() => setView('system')}
            />
          )}
          {view === 'knowledge' && (
            <SafeRagWorkspace
              activePipeline={activePipeline}
              onProceedToIdeas={() => setView('ideas')}
            />
          )}
          {view === 'ideas' && (
            <IdeaStudioWorkspace
              activePipeline={activePipeline}
              onSendToExperiment={handleSendIdeaToExperiment}
            />
          )}
          {view === 'experiments' && (
            <ExperimentLabWorkspace
              activePipeline={activePipeline}
              handedOffIdea={handedOffIdea}
              initialExpId={openExpId}
              onSendToPaper={handleSendExperimentToPaper}
              onOpenSettings={() => setView('system')}
            />
          )}
          {view === 'papers' && (
            <PaperStudioWorkspace
              activePipeline={activePipeline}
              handedOffExperiment={handedOffExperiment}
              initialPaperId={openPaperId}
            />
          )}
          {view === 'system' && <SystemHub />}
        </div>
      </main>

      <Toaster
        position="top-right"
        toastOptions={{
          style: {
            background: '#0f172a',
            color: '#f8fafc',
            border: '1px solid rgba(255,255,255,0.12)',
          },
        }}
      />
    </div>
  )
}

export default App
