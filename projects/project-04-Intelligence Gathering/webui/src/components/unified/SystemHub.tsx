import { useState } from 'react'
import { BrainCircuit, KeyRound, LayoutDashboard, Settings2 } from 'lucide-react'
import { MainContent } from '@/components/layout/MainContent'
import { AccountSettings } from '@/components/config/AccountSettings'
import { LlmConfigPanel } from '@/components/unified/LlmConfigPanel'

export function SystemHub() {
  const [tab, setTab] = useState<'llm' | 'accounts' | 'logs'>('llm')

  return (
    <div className="max-w-7xl mx-auto space-y-6 pb-12">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl bg-cyan-500/15 border border-cyan-400/25 flex items-center justify-center">
            <Settings2 className="w-5 h-5 text-cyan-300" />
          </div>
          <div>
            <h1 className="text-xl font-semibold text-white">运行日志与平台配置</h1>
            <p className="text-xs text-slate-400 mt-0.5">
              统一配置全流程大模型 API、分阶段独立模型覆盖、爬虫平台账号及实时采集日志
            </p>
          </div>
        </div>

        <div className="inline-flex rounded-xl border border-white/[0.08] bg-slate-950/70 p-1">
          <button
            type="button"
            onClick={() => setTab('llm')}
            className={`flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-medium transition-all ${
              tab === 'llm'
                ? 'bg-cyan-500/20 text-cyan-200 border border-cyan-400/30'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <BrainCircuit className="w-3.5 h-3.5" />
            大模型 API 配置
          </button>
          <button
            type="button"
            onClick={() => setTab('accounts')}
            className={`flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-medium transition-all ${
              tab === 'accounts'
                ? 'bg-indigo-500/20 text-indigo-200 border border-indigo-400/30'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <KeyRound className="w-3.5 h-3.5" />
            爬虫平台账号
          </button>
          <button
            type="button"
            onClick={() => setTab('logs')}
            className={`flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-medium transition-all ${
              tab === 'logs'
                ? 'bg-violet-500/20 text-violet-200 border border-violet-400/30'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <LayoutDashboard className="w-3.5 h-3.5" />
            实时运行日志
          </button>
        </div>
      </div>

      {tab === 'llm' && <LlmConfigPanel />}

      {tab === 'accounts' && (
        <div className="rounded-2xl border border-white/[0.08] bg-[#0d1323]/80 p-6">
          <AccountSettings />
        </div>
      )}

      {tab === 'logs' && (
        <div className="h-[calc(100vh-200px)] rounded-2xl border border-white/[0.08] bg-[#0d1323]/80 p-5 overflow-hidden">
          <MainContent />
        </div>
      )}
    </div>
  )
}
