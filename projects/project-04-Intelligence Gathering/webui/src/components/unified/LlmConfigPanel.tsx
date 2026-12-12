import { useEffect, useState } from 'react'
import {
  BrainCircuit,
  CheckCircle2,
  Eye,
  EyeOff,
  Loader2,
  PlugZap,
  Save,
  SlidersHorizontal,
  Sparkles,
  XCircle,
} from 'lucide-react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { unifiedApi, type LlmTestResponse } from '@/lib/api'

interface StageDraft {
  override: boolean
  provider: string
  base_url: string
  model: string
  api_key: string
  keyEdited: boolean
}

export function LlmConfigPanel() {
  const queryClient = useQueryClient()
  const configQuery = useQuery({
    queryKey: ['unifiedLlmConfig'],
    queryFn: async () => (await unifiedApi.getLlmConfig()).data,
  })

  const [provider, setProvider] = useState('deepseek')
  const [baseUrl, setBaseUrl] = useState('https://api.deepseek.com/v1')
  const [model, setModel] = useState('deepseek-chat')
  const [apiKey, setApiKey] = useState('')
  const [keyEdited, setKeyEdited] = useState(false)
  const [showKey, setShowKey] = useState(false)
  const [stageDrafts, setStageDrafts] = useState<Record<string, StageDraft>>({})
  const [testResults, setTestResults] = useState<Record<string, LlmTestResponse>>({})

  useEffect(() => {
    const data = configQuery.data
    if (!data) return
    setProvider(data.global.provider || 'deepseek')
    setBaseUrl(data.global.base_url || 'https://api.deepseek.com/v1')
    setModel(data.global.model || 'deepseek-chat')
    const nextDrafts: Record<string, StageDraft> = {}
    for (const st of data.stages) {
      nextDrafts[st.id] = {
        override: st.override,
        provider: st.provider || data.global.provider,
        base_url: st.base_url || '',
        model: st.model || '',
        api_key: '',
        keyEdited: false,
      }
    }
    setStageDrafts(nextDrafts)
  }, [configQuery.data])

  const saveGlobalMutation = useMutation({
    mutationFn: () =>
      unifiedApi.saveLlmConfig({
        global: {
          provider,
          base_url: baseUrl.trim(),
          model: model.trim(),
          ...(keyEdited ? { api_key: apiKey.trim() } : {}),
        },
      }),
    onSuccess: () => {
      setKeyEdited(false)
      setApiKey('')
      toast.success('全局大模型配置已保存并同步至 .env 与所有阶段')
      queryClient.invalidateQueries({ queryKey: ['unifiedLlmConfig'] })
      queryClient.invalidateQueries({ queryKey: ['unifiedDashboard'] })
      queryClient.invalidateQueries({ queryKey: ['analysisConfig'] })
      queryClient.invalidateQueries({ queryKey: ['experimentEnvStatus'] })
    },
    onError: () => toast.error('保存全局配置失败'),
  })

  const saveStageMutation = useMutation({
    mutationFn: (stageId: string) => {
      const draft = stageDrafts[stageId]
      return unifiedApi.saveLlmConfig({
        stages: {
          [stageId]: {
            override: draft.override,
            provider: draft.provider,
            base_url: draft.base_url.trim(),
            model: draft.model.trim(),
            ...(draft.keyEdited ? { api_key: draft.api_key.trim() } : {}),
          },
        },
      })
    },
    onSuccess: (_, stageId) => {
      setStageDrafts((prev) => ({
        ...prev,
        [stageId]: { ...prev[stageId], api_key: '', keyEdited: false },
      }))
      toast.success('该阶段模型配置已保存')
      queryClient.invalidateQueries({ queryKey: ['unifiedLlmConfig'] })
      queryClient.invalidateQueries({ queryKey: ['experimentEnvStatus'] })
    },
    onError: () => toast.error('保存阶段配置失败'),
  })

  const testMutation = useMutation({
    mutationFn: (payload: { stage: string; base_url?: string; model?: string; api_key?: string }) =>
      unifiedApi.testLlmConfig(payload),
    onSuccess: (res, vars) => {
      setTestResults((prev) => ({ ...prev, [vars.stage]: res.data }))
      if (res.data.ok) {
        toast.success(`连通性测试通过（${res.data.latency_ms} ms）`)
      } else {
        toast.error(res.data.error || '连通性测试失败')
      }
    },
    onError: () => toast.error('请求连通性测试失败'),
  })

  const providers = configQuery.data?.providers || []
  const currentPreset = providers.find((p) => p.id === provider)
  const globalData = configQuery.data?.global
  const globalTest = testResults['global']

  return (
    <div className="space-y-6">
      {/* Global Default LLM Config Card */}
      <section className="rounded-2xl border border-white/[0.08] bg-[#0d1323]/85 backdrop-blur-md p-6 space-y-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-cyan-500/15 border border-cyan-400/25 flex items-center justify-center">
              <BrainCircuit className="w-5 h-5 text-cyan-300" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-white">全局默认大模型 API 配置</h2>
              <p className="text-xs text-slate-400 mt-0.5">
                一次配置，自动生效于内容分析、安全 RAG 问答、灵感构思、实验脚本生成、论文写作审稿及 BFTS 子进程
              </p>
            </div>
          </div>
          <span
            className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium ${
              globalData?.ready
                ? 'border-emerald-400/30 bg-emerald-500/15 text-emerald-300'
                : 'border-amber-400/30 bg-amber-500/15 text-amber-200'
            }`}
          >
            <span className={`w-1.5 h-1.5 rounded-full ${globalData?.ready ? 'bg-emerald-400' : 'bg-amber-400'}`} />
            {globalData?.ready ? `已就绪 · ${globalData.model}` : '未配置 API Key（离线兜底模式）'}
          </span>
        </div>

        {/* Provider Quick Presets */}
        <div className="space-y-2">
          <span className="text-xs font-medium text-slate-300">模型服务商预设</span>
          <div className="flex flex-wrap gap-2">
            {providers.map((p) => (
              <button
                key={p.id}
                type="button"
                onClick={() => {
                  setProvider(p.id)
                  if (p.base_url) setBaseUrl(p.base_url)
                  if (p.models.length > 0) setModel(p.models[0])
                }}
                className={`rounded-xl border px-3 py-1.5 text-xs font-medium transition-all ${
                  provider === p.id
                    ? 'border-cyan-400/50 bg-cyan-500/20 text-cyan-100'
                    : 'border-white/[0.08] bg-slate-950/60 text-slate-400 hover:text-slate-200 hover:border-white/15'
                }`}
              >
                {p.label}
              </button>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="space-y-1.5">
            <label className="text-xs font-medium text-slate-300">Base URL（OpenAI 兼容端点）</label>
            <input
              value={baseUrl}
              onChange={(e) => setBaseUrl(e.target.value)}
              placeholder="https://api.deepseek.com/v1"
              className="w-full h-10 rounded-xl border border-white/10 bg-slate-950/75 px-3 text-sm text-white outline-none focus:border-cyan-400/60 font-mono"
            />
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-medium text-slate-300">模型名称 (Model)</label>
            <input
              value={model}
              onChange={(e) => setModel(e.target.value)}
              list="unified-model-suggestions"
              placeholder="deepseek-chat / gpt-4o-mini"
              className="w-full h-10 rounded-xl border border-white/10 bg-slate-950/75 px-3 text-sm text-white outline-none focus:border-cyan-400/60 font-mono"
            />
            <datalist id="unified-model-suggestions">
              {(currentPreset?.models || []).map((m) => (
                <option key={m} value={m} />
              ))}
            </datalist>
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <label className="text-xs font-medium text-slate-300">API Key</label>
              {globalData?.api_key_set && !keyEdited && (
                <span className="text-[11px] font-mono text-emerald-300">
                  已保存：{globalData.api_key_masked}
                </span>
              )}
            </div>
            <div className="relative">
              <input
                type={showKey ? 'text' : 'password'}
                value={apiKey}
                onChange={(e) => {
                  setApiKey(e.target.value)
                  setKeyEdited(true)
                }}
                placeholder={
                  provider === 'ollama'
                    ? '本地 Ollama / llama.cpp 可留空'
                    : globalData?.api_key_set
                    ? '已保存，留空保持不变；输入新 Key 覆盖'
                    : '粘贴 sk-... 密钥'
                }
                className="w-full h-10 rounded-xl border border-white/10 bg-slate-950/75 pl-3 pr-10 text-sm text-white outline-none focus:border-cyan-400/60 font-mono"
              />
              <button
                type="button"
                onClick={() => setShowKey((s) => !s)}
                className="absolute right-2.5 top-2.5 text-slate-400 hover:text-slate-200"
              >
                {showKey ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          <p className="text-[11px] text-slate-500">
            {configQuery.data?.bfts_sync_note || '配置保存在本机 .env 与 data/unified/llm_config.json，不会上传至外部。'}
          </p>
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={() =>
                testMutation.mutate({
                  stage: 'global',
                  base_url: baseUrl.trim(),
                  model: model.trim(),
                  ...(keyEdited ? { api_key: apiKey.trim() } : {}),
                })
              }
              disabled={testMutation.isPending}
              className="inline-flex items-center gap-1.5 rounded-xl border border-cyan-400/30 bg-cyan-500/15 px-4 py-2 text-xs font-medium text-cyan-200 hover:bg-cyan-500/25 disabled:opacity-50"
            >
              {testMutation.isPending ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <PlugZap className="w-3.5 h-3.5" />}
              测试连通性
            </button>
            <button
              type="button"
              onClick={() => saveGlobalMutation.mutate()}
              disabled={saveGlobalMutation.isPending}
              className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-cyan-500 to-indigo-500 px-5 py-2 text-xs font-semibold text-white shadow-md shadow-cyan-500/20 hover:opacity-95 disabled:opacity-50"
            >
              {saveGlobalMutation.isPending ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Save className="w-3.5 h-3.5" />}
              保存全局配置
            </button>
          </div>
        </div>

        {globalTest && (
          <div
            className={`rounded-xl border px-4 py-3 text-xs flex items-center gap-2 ${
              globalTest.ok
                ? 'border-emerald-400/25 bg-emerald-500/10 text-emerald-200'
                : 'border-rose-400/25 bg-rose-500/10 text-rose-200'
            }`}
          >
            {globalTest.ok ? <CheckCircle2 className="w-4 h-4 shrink-0" /> : <XCircle className="w-4 h-4 shrink-0" />}
            <span>
              {globalTest.ok
                ? `连接成功：${globalTest.model} 响应正常（延迟 ${globalTest.latency_ms} ms，回复：${globalTest.reply_preview || 'OK'}）`
                : `连接失败：${globalTest.error}`}
            </span>
          </div>
        )}
      </section>

      {/* Per-Stage Override Cards */}
      <section className="rounded-2xl border border-white/[0.08] bg-[#0d1323]/80 p-6 space-y-4">
        <div className="flex items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-white flex items-center gap-2">
              <SlidersHorizontal className="w-4 h-4 text-violet-300" />
              分阶段独立模型覆盖（可选）
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              默认所有阶段共用全局配置；如需为「灵感构思 / 自动写代码 / 论文审稿」指定更强模型（如 deepseek-reasoner、gpt-4o），可单独开启覆盖
            </p>
          </div>
          <span className="inline-flex items-center gap-1 rounded-full bg-white/[0.05] px-2.5 py-1 text-[11px] text-slate-300">
            <Sparkles className="w-3 h-3 text-amber-300" />
            5 大科研阶段全覆盖
          </span>
        </div>

        <div className="space-y-3">
          {(configQuery.data?.stages || []).map((st) => {
            const draft = stageDrafts[st.id]
            const stTest = testResults[st.id]
            if (!draft) return null
            return (
              <div
                key={st.id}
                className={`rounded-xl border p-4 transition-all ${
                  draft.override
                    ? 'border-violet-400/35 bg-violet-500/[0.05]'
                    : 'border-white/[0.07] bg-slate-950/50'
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-semibold text-white">{st.label}</span>
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-mono ${
                          st.effective_ready
                            ? 'bg-emerald-500/15 text-emerald-300'
                            : 'bg-slate-800 text-slate-400'
                        }`}
                      >
                        当前生效：{st.effective_model}
                      </span>
                    </div>
                    <p className="text-xs text-slate-400 mt-0.5">{st.desc}</p>
                  </div>

                  <label className="inline-flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={draft.override}
                      onChange={(e) => {
                        const checked = e.target.checked
                        setStageDrafts((prev) => ({
                          ...prev,
                          [st.id]: { ...prev[st.id], override: checked },
                        }))
                        if (!checked && st.override) {
                          unifiedApi
                            .saveLlmConfig({ stages: { [st.id]: { override: false } } })
                            .then(() => {
                              toast.success(`${st.label} 已恢复继承全局配置`)
                              queryClient.invalidateQueries({ queryKey: ['unifiedLlmConfig'] })
                            })
                        }
                      }}
                      className="accent-violet-400"
                    />
                    {draft.override ? '使用独立模型配置' : '继承全局默认配置'}
                  </label>
                </div>

                {draft.override && (
                  <div className="mt-4 pt-4 border-t border-white/[0.06] space-y-3">
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                      <input
                        value={draft.base_url}
                        onChange={(e) =>
                          setStageDrafts((prev) => ({
                            ...prev,
                            [st.id]: { ...prev[st.id], base_url: e.target.value },
                          }))
                        }
                        placeholder={`留空沿用全局：${baseUrl}`}
                        className="h-9 rounded-lg border border-white/10 bg-slate-950/80 px-3 text-xs font-mono text-white outline-none focus:border-violet-400/60"
                      />
                      <input
                        value={draft.model}
                        onChange={(e) =>
                          setStageDrafts((prev) => ({
                            ...prev,
                            [st.id]: { ...prev[st.id], model: e.target.value },
                          }))
                        }
                        placeholder={`例如 deepseek-reasoner / gpt-4o`}
                        className="h-9 rounded-lg border border-white/10 bg-slate-950/80 px-3 text-xs font-mono text-white outline-none focus:border-violet-400/60"
                      />
                      <input
                        type="password"
                        value={draft.api_key}
                        onChange={(e) =>
                          setStageDrafts((prev) => ({
                            ...prev,
                            [st.id]: { ...prev[st.id], api_key: e.target.value, keyEdited: true },
                          }))
                        }
                        placeholder={
                          st.api_key_set
                            ? `已存独立 Key (${st.api_key_masked})`
                            : '留空沿用全局 API Key'
                        }
                        className="h-9 rounded-lg border border-white/10 bg-slate-950/80 px-3 text-xs font-mono text-white outline-none focus:border-violet-400/60"
                      />
                    </div>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      {stTest ? (
                        <span className={`text-xs ${stTest.ok ? 'text-emerald-300' : 'text-rose-300'}`}>
                          {stTest.ok ? `✓ 测试通过 (${stTest.latency_ms} ms)` : `✗ ${stTest.error}`}
                        </span>
                      ) : (
                        <span className="text-[11px] text-slate-500">支持只覆盖模型名称，其余项留空自动继承全局。</span>
                      )}
                      <div className="flex gap-2">
                        <button
                          type="button"
                          onClick={() =>
                            testMutation.mutate({
                              stage: st.id,
                              base_url: draft.base_url.trim(),
                              model: draft.model.trim(),
                              ...(draft.keyEdited ? { api_key: draft.api_key.trim() } : {}),
                            })
                          }
                          className="inline-flex items-center gap-1 rounded-lg border border-white/10 bg-white/[0.04] px-3 py-1.5 text-xs text-slate-200 hover:bg-white/[0.08]"
                        >
                          <PlugZap className="w-3 h-3 text-cyan-300" />
                          测试此阶段
                        </button>
                        <button
                          type="button"
                          onClick={() => saveStageMutation.mutate(st.id)}
                          className="inline-flex items-center gap-1 rounded-lg bg-violet-500 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-violet-400"
                        >
                          <Save className="w-3 h-3" />
                          保存覆盖
                        </button>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            )
          })}
        </div>
      </section>
    </div>
  )
}
