import { useEffect, useState } from 'react'
import { BookOpen, RefreshCw, Search, Send } from 'lucide-react'

type Paper = { title: string; arxiv_id: string; status: string; path: string }
type Inventory = { root: string; inbox: string; papers: Paper[]; warnings: string[] }
type Candidate = { title: string; arxiv_id: string; authors: string[]; summary: string; published: string; url: string; collection: string; existing: Paper | null }

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`/api/papers/${path}`, options)
  const data = await response.json()
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : `请求失败 (${response.status})`)
  return data as T
}

export function PaperDiscoveryWorkspace() {
  const [inventory, setInventory] = useState<Inventory | null>(null)
  const [query, setQuery] = useState('multi-agent security')
  const [results, setResults] = useState<Candidate[]>([])
  const [selected, setSelected] = useState<Candidate | null>(null)
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [searched, setSearched] = useState(false)
  const [showInventory, setShowInventory] = useState(false)
  const button = 'inline-flex items-center justify-center gap-2 rounded-lg border border-white/10 px-4 py-2 text-sm hover:bg-white/5 disabled:opacity-40 disabled:cursor-not-allowed'

  async function loadInventory() {
    setBusy('inventory'); setError('')
    try { setInventory(await request<Inventory>('inventory')) }
    catch (e) { setError((e as Error).message) }
    finally { setBusy('') }
  }
  useEffect(() => { void loadInventory() }, [])

  async function search() {
    setBusy('search'); setError(''); setMessage(''); setSelected(null); setResults([]); setSearched(false)
    try {
      const data = await request<{ results: Candidate[] }>(`search?q=${encodeURIComponent(query.trim())}`)
      setResults(data.results); setSearched(true)
    } catch (e) { setError((e as Error).message) }
    finally { setBusy('') }
  }
  async function send() {
    if (!selected) return
    setBusy('send'); setError(''); setMessage('')
    try {
      const data = await request<{ message: string; path: string; status: string }>('reading', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ arxiv_id: selected.arxiv_id }) })
      setMessage(`${data.message}\n${data.path}`)
      setResults(previous => previous.map(p => p.arxiv_id === selected.arxiv_id ? { ...p, collection: data.status } : p))
      setSelected({ ...selected, collection: data.status })
    } catch (e) { setError((e as Error).message) }
    finally { setBusy('') }
  }
  const labels: Record<string, string> = { collected: '已收录', pending: '已送入 · 待阅读', new: '新候选' }

  return <div className="max-w-6xl mx-auto px-6 py-8">
    <div className="mb-6"><h1 className="text-2xl font-semibold">论文发现与导入</h1><p className="text-sm text-zinc-400 mt-2">Obsidian 论文清单 → 主题检索 → 去重选择 → 现有阅读流程</p></div>
    <section className="rounded-xl border border-white/10 bg-[#202020] p-5 mb-5">
      <div className="flex flex-wrap justify-between items-center gap-3"><div className="flex items-center gap-2"><BookOpen size={18} className="text-cyan-300" /><h2>Obsidian 论文清单</h2><span className="text-cyan-300 text-sm">{inventory ? `${inventory.papers.length} 篇` : '未加载'}</span></div><div className="flex gap-2"><button className={button} onClick={() => setShowInventory(!showInventory)} disabled={!inventory}>{showInventory ? '收起清单' : '查看清单'}</button><button className={button} disabled={!!busy} onClick={loadInventory}><RefreshCw size={14} />刷新</button></div></div>
      {inventory && <><p className="text-xs text-zinc-500 break-all mt-3">{inventory.root}</p><p className="text-xs text-zinc-400 mt-2">按 arXiv 编号或规范化标题匹配；已有论文卡均参与去重，审核状态单独保留。</p>{inventory.warnings.map(w => <p key={w} className="text-xs text-amber-300 mt-2">{w}</p>)}</>}
      {showInventory && inventory && <div className="max-h-64 overflow-auto mt-4 divide-y divide-white/5">{inventory.papers.map(p => <div key={p.path} className="py-3"><div className="flex gap-3 justify-between text-sm"><span>{p.title}</span><span className="text-zinc-400 shrink-0">{p.status}</span></div><p className="text-xs text-zinc-500 break-all mt-1">{p.path}</p></div>)}</div>}
    </section>
    <form className="flex gap-3 mb-3" onSubmit={e => { e.preventDefault(); void search() }}><label htmlFor="paper-topic" className="sr-only">检索主题</label><input id="paper-topic" value={query} onChange={e => setQuery(e.target.value)} maxLength={200} placeholder="输入主题，建议使用英文关键词" className="flex-1 min-w-0 rounded-lg border border-white/10 bg-[#202020] px-4 py-3 text-sm focus:outline-none focus:border-cyan-400" /><button className={`${button} bg-cyan-400/10 text-cyan-200`} disabled={!!busy || !inventory || query.trim().length < 2}><Search size={16} />{busy === 'search' ? '检索中…' : '检索 arXiv'}</button></form>
    <p className="text-xs text-zinc-500 mb-5">每次最多返回 10 篇。检索失败会保留错误提示；下载 PDF 后仍需在 Agent-IFC 中完成阅读与审核。</p>
    {error && <div role="alert" className="p-4 mb-5 rounded-lg border border-red-400/30 text-red-200 text-sm">{error}</div>}
    {message && <div role="status" className="p-4 mb-5 rounded-lg border border-emerald-400/30 text-emerald-200 text-sm whitespace-pre-wrap break-all">{message}</div>}
    {searched && results.length === 0 && <p className="text-zinc-400 py-10 text-center">未找到论文，请缩短主题或更换关键词。</p>}
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 items-start"><div className="space-y-3">{results.map(p => <button key={p.arxiv_id} type="button" disabled={!!busy} onClick={() => setSelected(p)} className={`w-full text-left rounded-xl border p-4 transition-colors ${selected?.arxiv_id === p.arxiv_id ? 'border-cyan-400/60 bg-cyan-400/5' : 'border-white/10 bg-[#202020] hover:border-white/30'}`}><div className="flex gap-2 justify-between"><span className="text-xs text-zinc-500">arXiv:{p.arxiv_id} · {p.published}</span><span className={`text-xs shrink-0 ${p.collection === 'new' ? 'text-cyan-300' : 'text-amber-200'}`}>{labels[p.collection]}</span></div><h3 className="mt-2 text-sm font-medium leading-6">{p.title}</h3><p className="mt-2 text-xs text-zinc-500 line-clamp-2">{p.authors.join(', ')}</p></button>)}</div>
      {selected ? <section className="rounded-xl border border-white/10 bg-[#202020] p-5 lg:sticky lg:top-20"><h2 className="font-medium leading-6">{selected.title}</h2><p className="text-xs text-zinc-400 mt-2">{selected.authors.join(', ')}</p><div className="mt-5 flex flex-wrap gap-3"><a href={selected.url} target="_blank" rel="noreferrer" className={button}>查看来源</a><button className={`${button} bg-cyan-400/10 text-cyan-200`} disabled={!!busy || selected.collection !== 'new'} onClick={send}><Send size={15} />{busy === 'send' ? '下载并送入…' : selected.collection === 'new' ? '送入现有阅读流程' : labels[selected.collection]}</button></div><p className="mt-4 text-sm text-zinc-300 leading-7 whitespace-pre-wrap">{selected.summary}</p>{selected.existing && <p className="text-xs text-amber-200 mt-4 break-all">已有论文卡：{selected.existing.path}（{selected.existing.status}）</p>}<p className="text-xs text-zinc-500 mt-4 break-all">PDF 收件箱：{inventory?.inbox}</p></section> : results.length > 0 && <div className="text-center p-12 text-sm text-zinc-500 border border-dashed border-white/10 rounded-xl">选择左侧一篇论文，查看摘要并送入阅读流程。</div>}
    </div>
  </div>
}
