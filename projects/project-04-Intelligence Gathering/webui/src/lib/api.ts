import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 180000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Types
export interface CrawlerConfig {
  platform: string
  platforms: string[]
  login_type: string
  crawler_type: string
  keywords: string
  start_page: number
  enable_comments: boolean
  enable_sub_comments: boolean
  save_option: string
  cookies: string
  headless: boolean
}

export interface CrawlerStatus {
  status: 'idle' | 'running' | 'stopping' | 'error'
  platform: string | null
  crawler_type: string | null
  started_at: string | null
  error_message: string | null
}

export interface LogEntry {
  id: number
  timestamp: string
  level: 'info' | 'warning' | 'error' | 'success' | 'debug'
  message: string
}

export interface DataFile {
  name: string
  path: string
  size: number
  modified_at: number
  record_count: number | null
  type: string
}

export interface FilePreviewResponse {
  data: Record<string, unknown>[]
  total: number
  columns?: string[]
}

export interface AnalysisProviderPreset {
  value: string
  label: string
  base_url: string
  models: string[]
}

export interface AnalysisConfig {
  models: { value: string; label: string }[]
  providers: AnalysisProviderPreset[]
  model: string
  base_url: string
  api_key_set: boolean
  api_key_masked: string
  batch_size: number
  enrich_items: boolean
  ai_enabled: boolean
  themes: string[]
}

export interface AnalysisConfigUpdate {
  model?: string
  api_key?: string
  base_url?: string
  batch_size?: number
  enrich_items?: boolean
}

export interface AnalysisTestResult {
  ok: boolean
  model?: string
  latency_ms?: number
  error?: string
}

export interface AnalysisResult {
  output_file: string
  input_count: number
  output_count: number
  scope_excluded?: number
  ai_enabled: boolean
  batch_size?: number
  duration_ms?: number
  ai_enriched_count?: number
  batch_errors?: { batch: number; record_count: number; error?: string }[]
  batch_summaries?: { batch: number; record_count: number; summary?: string; topics?: string[]; claims?: string[] }[]
  intelligence?: {
    topics: { topic: string; content_count: number; platforms: Record<string, number>; representative_terms: string[]; recent_count: number; trend: string; evidence_count: number; quality_score: number }[]
    research_directions: { research_direction: string; score: number; topic: string; why_now: string; research_questions: string[]; recommended_methods: string[]; evidence_topics: string[] }[]
  }
}

export interface BatchAnalysisResponse {
  completed: number
  failed: number
  results: { path: string; status: 'completed' | 'failed'; error?: string; result?: AnalysisResult }[]
}

export interface Platform {
  value: string
  label: string
  icon: string
}

export interface ConfigOption {
  value: string
  label: string
}

// API functions
export const crawlerApi = {
  start: (config: CrawlerConfig) => api.post('/crawler/start', config),
  stop: () => api.post('/crawler/stop'),
  getStatus: () => api.get<CrawlerStatus>('/crawler/status'),
  getLogs: (limit = 100) => api.get<{ logs: LogEntry[] }>('/crawler/logs', { params: { limit } }),
}

export const dataApi = {
  getFiles: (platform?: string, fileType?: string, includeAnalysis = true) =>
    api.get<{ files: DataFile[] }>('/data/files', { params: { platform, file_type: fileType, include_analysis: includeAnalysis } }),
  getFileContent: (path: string, limit = 100) =>
    api.get<FilePreviewResponse>('/data/files/' + path, { params: { preview: true, limit } }),
  deleteFile: (path: string) => api.delete<{ deleted: boolean; name: string }>('/data/files/' + path),
  getStats: () => api.get('/data/stats'),
  getDownloadUrl: (path: string) => `/api/data/download/${path}`,
  analyze: (path: string, selectedThemes: string[], customThemes: string[], limit = 500) => api.post<{ source_file: string; output_file: string; input_count: number; output_count: number; scope_excluded?: number; selected_themes?: string[]; ai_enabled: boolean; batch_size?: number; batch_summaries?: { batch: number; record_count: number; summary?: string; topics?: string[]; claims?: string[] }[]; intelligence?: { topics: { topic: string; content_count: number; platforms: Record<string, number>; representative_terms: string[]; recent_count: number; trend: string; evidence_count: number; quality_score: number }[]; research_directions: { research_direction: string; score: number; topic: string; why_now: string; research_questions: string[]; recommended_methods: string[]; evidence_topics: string[] }[] } }>('/data/analyze', { path, limit, selected_themes: selectedThemes, custom_themes: customThemes }),
  analyzeMany: async (paths: string[], selectedThemes: string[], customThemes: string[], limit = 500, merge = false) => {
    try {
      return await api.post<BatchAnalysisResponse>('/data/analyze/batch', { paths, limit, selected_themes: selectedThemes, custom_themes: customThemes, merge })
    } catch (error) {
      // Existing running backends may not have the batch route yet.  Fall back
      // to the established single-file endpoint so multi-select still works.
      if (!axios.isAxiosError(error) || error.response?.status !== 404) throw error
      const results: BatchAnalysisResponse['results'] = []
      for (const path of paths) {
        try {
          const response = await api.post<AnalysisResult>('/data/analyze', { path, limit, selected_themes: selectedThemes, custom_themes: customThemes })
          results.push({ path, status: 'completed', result: response.data })
        } catch (itemError) {
          const detail = axios.isAxiosError(itemError) ? String(itemError.response?.data?.detail || itemError.message) : String(itemError)
          results.push({ path, status: 'failed', error: detail })
        }
      }
      const completed = results.filter((item) => item.status === 'completed').length
      return { data: { results, completed, failed: results.length - completed } }
    }
  },
  getAnalysisConfig: () => api.get<AnalysisConfig>('/data/analysis-config'),
  setAnalysisConfig: (payload: AnalysisConfigUpdate) => api.put<AnalysisConfig>('/data/analysis-config', payload),
  testAnalysisConfig: (payload: AnalysisConfigUpdate) => api.post<AnalysisTestResult>('/data/analysis-config/test', payload),
}

export const configApi = {
  getPlatforms: () => api.get<{ platforms: Platform[] }>('/config/platforms'),
  getOptions: () =>
    api.get<{
      login_types: ConfigOption[]
      crawler_types: ConfigOption[]
      save_options: ConfigOption[]
    }>('/config/options'),
}

// AI Scientist bridge types
export interface ScientistCheck {
  name: string
  ok: boolean
  message: string
  severity?: 'error' | 'warning' | 'info'
}

export interface ScientistOverview {
  root: string
  python: string
  ready: boolean
  counts: {
    records: number
    trends: number
    candidates: number
    production_tasks: number
  }
  checks: ScientistCheck[]
}

export interface ObsidianVault {
  kind: 'academic' | 'social'
  path: string
  available: boolean
  note_count: number
}

export interface ObsidianVaultNote {
  path: string
  title: string
  meta: Record<string, string>
  modified_at: number
}

export interface ScientistPreflight {
  ready: boolean
  root: string
  python: string
  workspace: string
  checks: ScientistCheck[]
  errors: ScientistCheck[]
  warnings: ScientistCheck[]
}

export interface IdeaPreview {
  index: number
  name: string
  title: string
  hypothesis?: string
  abstract?: string
  related_work?: string
  experiments?: string
  risks?: string
}

export interface IdeaFile {
  file: string
  name: string
  count: number
  ideas: IdeaPreview[]
}

export interface ProductionTask {
  id: string
  candidate_title: string
  mode: string
  status: 'queued' | 'running' | 'completed' | 'failed' | 'cancelled'
  created_at: string
  started_at?: string | null
  finished_at?: string | null
  idea_file?: string
  command?: string[]
  pid?: number | null
  exit_code?: number | null
  error?: string | null
  log_path?: string
  base_project?: string
}

export interface GeneratedIdea {
  index: number
  name: string
  title: string
  hypothesis: string
  abstract: string
  related_work: string
  experiments: string
  risks: string
  source: string
  score: number
  evidence: string[]
}

export interface GeneratedIdeasResult {
  file: string
  name: string
  count: number
  method: 'ai' | 'rules'
  strategy: 'v2_reflection' | 'v2_novelty'
  basis: IdeaBasis
  ideas: GeneratedIdea[]
}

export interface IdeaBasis {
  theme: string
  topic_alignment?: { topic_id: string; label: string; taxonomy_version: string; match_method: string }
  fusion_scores?: { ai_scientist_academic: number; mediacrawler_evidence: number; combined: number; weights: { ai_scientist_academic: number; mediacrawler_evidence: number } }
  strategy_label?: string
  counts: { trends: number; records: number; candidates: number; directions: number; topics: number }
  cards: { kind: string; title: string; detail: string; url?: string }[]
  note: string
  openalex?: { title: string; year: string; url: string }[]
  workshop?: { path: string; reference_count: number; references: string[] }
  stage2_corpus?: { pipeline_id: string; count: number; scanned_docs: number; omitted_frames: number; escaped_markers: number; titles: string[] }
  knowledge_base?: { path: string; papers: { title: string; path: string }[]; note: string; auto_update?: { status: string; query: string; imported: number; skipped: number; reason?: string } }
  fallback_reason?: string
}

export interface IdeaStrategy {
  value: 'v2_reflection' | 'v2_novelty'
  label: string
  description: string
}

export interface BaseProjectRecommendation {
  full_name: string
  url: string
  description: string
  stars: number
  language: string
  updated_at: string
  matched_terms: string[]
  score: number
}

export const scientistApi = {
  overview: () => api.get<ScientistOverview>('/scientist/overview'),
  preflight: () => api.get<ScientistPreflight>('/scientist/preflight'),
  ideas: () => api.get<{ files: IdeaFile[] }>('/scientist/ideas'),
  ideaRecommendations: (ideaFile: string, ideaIdx: number) => api.get<{ query: string; terms: string[]; repositories: BaseProjectRecommendation[]; warning: string }>('/scientist/idea-recommendations', { params: { idea_file: ideaFile, idea_idx: ideaIdx } }),
  deleteIdea: (ideaFile: string) => api.delete<{ deleted: boolean; name: string }>('/scientist/ideas', { params: { idea_file: ideaFile } }),
  generateIdeas: (payload: { count: number; theme?: string; strategy: 'v2_reflection' | 'v2_novelty'; reflections: number; allow_rule_fallback: boolean }) => api.post<GeneratedIdeasResult>('/scientist/ideas/generate', payload),
  ideaThemes: () => api.get<{ themes: string[] }>('/scientist/idea-themes'),
  ideaStrategies: () => api.get<{ strategies: IdeaStrategy[] }>('/scientist/idea-strategies'),
  ideaBasisPreview: (theme?: string) => api.get<IdeaBasis>('/scientist/idea-basis-preview', { params: { theme } }),
  records: (limit = 100) => api.get<{ records: Record<string, unknown>[] }>('/scientist/records', { params: { limit } }),
  trends: (limit = 100) => api.get<{ trends: Record<string, unknown>[] }>('/scientist/trends', { params: { limit } }),
  candidates: (limit = 100) => api.get<{ candidates: Record<string, unknown>[] }>('/scientist/candidates', { params: { limit } }),
  startProduction: (payload: { idea_file: string; idea_idx: number; mode: string; attempt_id: number; base_project?: string }) =>
    api.post<ProductionTask>('/scientist/production', payload),
  productionTasks: () => api.get<{ tasks: ProductionTask[] }>('/scientist/production'),
  cancelProductionTask: (taskId: string) => api.post<ProductionTask>(`/scientist/production/${taskId}/cancel`),
  retryProductionTask: (taskId: string) => api.post<ProductionTask>(`/scientist/production/${taskId}/retry`),
  deleteProductionTask: (taskId: string) => api.delete<{ deleted: boolean; id: string }>(`/scientist/production/${taskId}`),
  productionLog: (taskId: string) => api.get<{ log: string }>(`/scientist/production/${taskId}/log`),
  vaultStatus: () => api.get<{ path: string; available: boolean; note_count: number }>('/scientist/vault/status'),
  setVaultPath: (path: string) => api.put<{ path: string; available: boolean; note_count: number }>('/scientist/vault/config', { path }),
  vaultNotes: () => api.get<{ notes: { path: string; title: string; meta: Record<string, string>; modified_at: number }[] }>('/scientist/vault/notes'),
  vaultNote: (path: string) => api.get<{ path: string; content: string; meta: Record<string, string> }>('/scientist/vault/note', { params: { path } }),
  renameVaultReport: (path: string, title: string) => api.put<{ path: string; title: string }>('/scientist/vault/report', { path, title }),
  deleteVaultReport: (path: string) => api.delete<{ deleted: boolean; name: string }>('/scientist/vault/report', { params: { path } }),
  syncObsidian: () => api.post('/scientist/sync-obsidian'),
  vaultsStatus: () => api.get<{ vaults: ObsidianVault[] }>('/scientist/vaults/status'),
  configureVaults: (academicPath: string, socialPath: string) => api.put<{ vaults: ObsidianVault[] }>('/scientist/vaults/config', { academic_path: academicPath, social_path: socialPath }),
  syncVaults: () => api.post('/scientist/vaults/sync'),
  vaultNotesByKind: (kind: ObsidianVault['kind'], limit = 5000) => api.get<{ notes: ObsidianVaultNote[] }>(`/scientist/vaults/${kind}/notes`, { params: { limit } }),
  vaultNoteByKind: (kind: ObsidianVault['kind'], path: string) => api.get<{ path: string; content: string; meta: Record<string, string> }>(`/scientist/vaults/${kind}/note`, { params: { path } }),
}

export interface EnvCheckResult {
  success: boolean
  message: string
  output?: string
  error?: string
}

export const envApi = {
  check: () => api.get<EnvCheckResult>('/env/check'),
}

// Unified Cross-Project Research Suite types & API
export interface UnifiedModuleStatus {
  id: string
  name: string
  stage: string
  ready: boolean
  path: string
  capability: string
}

export interface UnifiedDashboard {
  modules: UnifiedModuleStatus[]
  llm_configured: boolean
  llm_model: string
  counts: {
    raw_files: number
    records: number
    trends: number
    ideas: number
    idea_files: number
    experiments: number
    completed_experiments: number
    papers: number
  }
  recent_experiments: {
    id: string
    title: string
    preset: string
    status: string
    created_at: string
    metric_count: number
  }[]
  recent_papers: {
    id: string
    title: string
    created_at: string
    accepted_claims: number
    rejected_claims: number
    overall_score: number
    decision: string
  }[]
}

export interface PromptSafetyResult {
  original: string
  sanitized: string
  changed: boolean
  omitted_frames: number
  escaped_markers: number
  risk_level: 'safe' | 'medium' | 'high'
  engine: string
}

export interface SafeRagAnswer {
  question: string
  answer: string
  method: 'ai' | 'extractive'
  use_safety: boolean
  safety_summary: {
    omitted_frames: number
    escaped_markers: number
    flagged_sources: number
    engine: string
  }
  sources: {
    index: number
    title: string
    source: string
    snippet: string
    had_protocol_markers: boolean
    omitted_frames: number
    escaped_markers: number
  }[]
}

export interface ExperimentPreset {
  id: 'pipeline_end2end_eval' | 'rag_safety_bench' | 'evidence_audit_bench' | 'custom_idea'
  label: string
  project: string
  description: string
  recommended_for: string
}

export interface EvidenceRecord {
  value: number
  unit: string
  source: string
}

export interface ExperimentChartPoint {
  label: string
  value: number
  unit: string
  group: 'baseline' | 'ablation' | 'improved' | string
}

export interface UnifiedExperiment {
  id: string
  title: string
  preset: string
  idea_file?: string
  idea_idx?: number
  idea_snapshot?: Record<string, unknown>
  status: 'queued' | 'running' | 'completed' | 'failed'
  created_at: string
  started_at?: string | null
  finished_at?: string | null
  script?: string
  exit_code?: number | null
  error?: string | null
  evidence: Record<string, EvidenceRecord>
  chart: ExperimentChartPoint[]
  summary: string
  log?: string
}

export interface PaperAudit {
  status: string
  accepted: { metric: string; value: number; unit: string; source: string }[]
  rejected: { index: number; reason: string }[]
  record_only: { metric: string; value: number; unit: string; source: string }[]
}

export interface PaperReview {
  method: string
  overall_score: number
  decision: string
  scores: Record<string, number>
  strengths: string[]
  weaknesses: string[]
  summary: string
}

export interface PaperLineage {
  pipeline_id: string
  pipeline_name: string
  stage1_raw_files: number
  stage1_records: number
  stage2_scanned_docs: number
  stage2_omitted_frames: number
  stage2_escaped_markers: number
  stage3_idea_title: string
  stage4_experiment_id: string
  stage4_preset: string
  stage5_accepted_claims: number
  stage5_rejected_claims: number
}

export interface UnifiedPaper {
  id: string
  pipeline_id?: string
  title: string
  experiment_id: string
  experiment_title: string
  generation_method: 'ai' | 'structured'
  created_at: string
  updated_at: string
  lineage?: PaperLineage
  sections: Record<string, string>
  markdown: string
  latex: string
  verified_experiments_tex: string
  candidate_claims_json: string
  evidence: Record<string, EvidenceRecord>
  audit: PaperAudit
  review: PaperReview
}

export interface ResearchPipeline {
  id: string
  name: string
  theme: string
  created_at: string
  updated_at: string
  stage1_data: {
    synced_at: string
    raw_file_count: number
    analysis_file_count: number
    raw_files: string[]
    analysis_files: string[]
    record_count: number
    trend_count: number
    candidate_count: number
    top_topics: string[]
    sample_docs: { title: string; platform: string; summary: string }[]
  } | null
  stage2_safety: {
    sanitized_at: string
    engine: string
    scanned_docs: number
    safe_docs: number
    flagged_docs: number
    omitted_frames: number
    escaped_markers: number
    flagged_preview: { title: string; source: string; risk_level: string; omitted_frames: number; escaped_markers: number }[]
    corpus_path: string
    sample_titles: string[]
  } | null
  stage3_idea: {
    selected_at: string
    title: string
    hypothesis: string
    abstract: string
    experiments: string
    related_work: string
    risks: string
    idea_file: string
    idea_idx: number
    source: string
  } | null
  stage4_experiment: {
    experiment_id: string
    title: string
    preset: string
    status: string
    evidence_count: number
    summary: string
    updated_at: string
  } | null
  stage5_paper: {
    paper_id: string
    title: string
    accepted_claims: number
    rejected_claims: number
    overall_score: number
    decision: string
    updated_at: string
  } | null
}

export interface LlmProviderPreset {
  id: string
  label: string
  base_url: string
  models: string[]
}

export interface LlmStageConfig {
  id: string
  label: string
  desc: string
  override: boolean
  provider: string
  base_url: string
  model: string
  api_key_set: boolean
  api_key_masked: string
  effective_model: string
  effective_base_url: string
  effective_ready: boolean
}

export interface UnifiedLlmConfig {
  providers: LlmProviderPreset[]
  global: {
    provider: string
    base_url: string
    model: string
    api_key_set: boolean
    api_key_masked: string
    ready: boolean
  }
  stages: LlmStageConfig[]
  bfts_sync_note: string
}

export interface LlmTestResponse {
  ok: boolean
  stage: string
  model: string
  base_url: string
  latency_ms?: number
  reply_preview?: string
  error?: string
}

export interface EnvCheckItem {
  name: string
  label: string
  ok: boolean
  severity: 'info' | 'warning' | 'error'
  message: string
}

export interface ExperimentEnvStatus {
  sandbox: {
    ready: boolean
    checks: EnvCheckItem[]
  }
  bfts: {
    ready: boolean
    can_auto_init: boolean
    root: string
    checks: EnvCheckItem[]
  }
}

export const unifiedApi = {
  dashboard: () => api.get<UnifiedDashboard>('/unified/dashboard'),
  currentPipeline: () => api.get<{ active: ResearchPipeline; pipelines: ResearchPipeline[] }>('/unified/pipeline/current'),
  createPipeline: (name: string, theme = '') =>
    api.post<{ active: ResearchPipeline; pipelines: ResearchPipeline[] }>('/unified/pipelines', { name, theme }),
  activatePipeline: (pipelineId: string) =>
    api.post<{ active: ResearchPipeline; pipelines: ResearchPipeline[] }>(`/unified/pipelines/${pipelineId}/activate`),
  syncStage1: () => api.post<{ active: ResearchPipeline }>('/unified/pipeline/sync-stage1'),
  runStage2Sanitize: (custom_probe = '') =>
    api.post<{ active: ResearchPipeline }>('/unified/pipeline/run-stage2-sanitize', { custom_probe }),
  selectStage3Idea: (payload: {
    title: string
    hypothesis?: string
    abstract?: string
    experiments?: string
    related_work?: string
    risks?: string
    idea_file?: string
    idea_idx?: number
    source?: string
  }) => api.post<{ active: ResearchPipeline }>('/unified/pipeline/select-idea', payload),
  getLlmConfig: () => api.get<UnifiedLlmConfig>('/unified/llm-config'),
  saveLlmConfig: (payload: {
    global?: { provider?: string; base_url?: string; model?: string; api_key?: string }
    stages?: Record<string, { override?: boolean; provider?: string; base_url?: string; model?: string; api_key?: string }>
  }) => api.put<UnifiedLlmConfig>('/unified/llm-config', payload),
  testLlmConfig: (payload: { stage?: string; base_url?: string; model?: string; api_key?: string }) =>
    api.post<LlmTestResponse>('/unified/llm-config/test', payload),
  experimentEnvStatus: () => api.get<ExperimentEnvStatus>('/unified/experiments/env-status'),
  initBftsWorkspace: () =>
    api.post<{ initialized: boolean; created_dirs: string[]; created_resources: boolean; fixed_python_placeholder: boolean; diagnostics: ExperimentEnvStatus }>('/unified/experiments/init-bfts'),
  importBftsTask: (taskId: string) =>
    api.post<UnifiedExperiment>(`/unified/experiments/import-bfts/${taskId}`),
  safetyCases: () => api.get<{ available: boolean; case_count: number; cases: Record<string, unknown>[]; historical_summary: Record<string, unknown> }>('/unified/safety/cases'),
  testSafety: (text: string) => api.post<PromptSafetyResult>('/unified/safety/test', { text }),
  auditKbSafety: () => api.post<{ scanned: number; safe: number; flagged_count: number; flagged: { title: string; source: string; risk_level: string; omitted_frames: number; escaped_markers: number }[]; engine: string }>('/unified/safety/audit-kb'),
  askRag: (payload: { question: string; use_safety: boolean; injected_doc?: string; limit?: number }) =>
    api.post<SafeRagAnswer>('/unified/rag/ask', payload),
  experimentPresets: () => api.get<{ presets: ExperimentPreset[] }>('/unified/experiments/presets'),
  previewScript: (payload: { preset: ExperimentPreset['id']; idea_title?: string; hypothesis?: string; experiments_plan?: string; use_ai_codegen?: boolean }) =>
    api.post<{ preset: string; method: string; script: string }>('/unified/experiments/script-preview', payload),
  runExperiment: (payload: { title: string; preset: ExperimentPreset['id']; script: string; idea_file?: string; idea_idx?: number; idea_snapshot?: Record<string, unknown> }) =>
    api.post<UnifiedExperiment>('/unified/experiments/run', payload),
  listExperiments: () => api.get<{ experiments: UnifiedExperiment[] }>('/unified/experiments'),
  getExperiment: (expId: string) => api.get<UnifiedExperiment>(`/unified/experiments/${expId}`),
  deleteExperiment: (expId: string) => api.delete<{ deleted: boolean; id: string }>(`/unified/experiments/${expId}`),
  generatePaper: (payload: { experiment_id?: string; custom_title?: string; idea_snapshot?: Record<string, unknown>; simulate_hallucination?: boolean }) =>
    api.post<UnifiedPaper>('/unified/papers/generate', payload),
  listPapers: () => api.get<{ papers: UnifiedPaper[] }>('/unified/papers'),
  getPaper: (paperId: string) => api.get<UnifiedPaper>(`/unified/papers/${paperId}`),
  reauditPaper: (paperId: string, candidate_claims_json: string) =>
    api.post<UnifiedPaper>(`/unified/papers/${paperId}/audit`, { candidate_claims_json }),
  deletePaper: (paperId: string) => api.delete<{ deleted: boolean; id: string }>(`/unified/papers/${paperId}`),
  downloadPaperUrl: (paperId: string, kind: 'tex' | 'md' | 'audit' | 'evidence') =>
    `/api/unified/papers/${paperId}/download/${kind}`,
}

export default api
