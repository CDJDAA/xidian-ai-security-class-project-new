import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'

export type Provider = { model: string; endpoint: string; billing?: 'magpie' }
type Catalog = { endpoint: string; models: string[] }
type Request = <Result>(path: string, body?: unknown) => Promise<Result>
const input = 'mt-2 w-full rounded-md border border-white/15 bg-[#161616] px-3 py-2 text-sm text-zinc-100'
const queryKey = ['wb-model-default']

export function useModelDefault(request: Request) {
  return useQuery({ queryKey, queryFn: () => request<Provider | null>('/magpie/default'), retry: false })
}

export function ModelSummary({ provider }: { provider?: Provider | null }) {
  return <span className="break-all text-sm text-zinc-300">{provider
    ? <><strong className="text-sky-200">{provider.model}</strong> · {provider.billing === 'magpie' ? '费用在 Magpie 查看' : '历史预算配置，重新保存可切换到 Magpie 计费'}</>
    : '请先在「模型设置」中选择默认模型。'}</span>
}

export function ModelSettings({ request, close, provider }: { request: Request; close: () => void; provider?: Provider | null }) {
  const cache = useQueryClient()
  const [model, setModel] = useState(provider?.model ?? '')
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const catalog = useQuery({ queryKey: ['magpie-catalog'], queryFn: () => request<Catalog>('/magpie/catalog', {}),
    retry: false, refetchOnWindowFocus: false })
  const current = catalog.data
  const valid = current?.models.includes(model) && !catalog.isError && !catalog.isFetching

  async function save() {
    if (!valid || !current) return
    setSaving(true); setError('')
    try {
      const result = await request<Provider>('/magpie/default', {
        model, endpoint: current.endpoint, billing: 'magpie',
      })
      await cache.cancelQueries({ queryKey })
      cache.setQueryData(queryKey, result)
      close()
    } catch (reason) { setError(reason instanceof Error ? reason.message : '保存失败') }
    finally { setSaving(false) }
  }

  return <Dialog open onOpenChange={open => { if (!open && !saving) close() }}>
    <DialogContent className="max-h-[90vh] w-[calc(100%-2rem)] overflow-y-auto border-white/10 !bg-[#202020] text-zinc-100">
      <DialogHeader>
        <DialogTitle>模型设置</DialogTitle>
        <DialogDescription className="text-zinc-300">找论文、生成研究方案和新建实验共用此配置。所有项目生效，已有候选与方案保留原配置。</DialogDescription>
      </DialogHeader>
      <form className="space-y-4 text-sm" onSubmit={event => { event.preventDefault(); void save() }}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <strong>Magpie 本机网关</strong>
          <Button type="button" variant="outline" disabled={catalog.isFetching || saving} onClick={() => { setError(''); void catalog.refetch() }}>测试连接</Button>
        </div>
        <p role="status" className="break-all text-zinc-400">{catalog.isFetching ? '正在读取模型目录…' :
          catalog.isError ? catalog.error.message : current && '已连接 · ' + current.models.length + ' 个模型 · ' + current.endpoint}</p>
        <label className="block">默认模型<select className={input} required disabled={!current || saving} value={valid ? model : ''}
          onChange={event => { setModel(event.target.value); setError('') }}>
          <option value="">请选择完整模型 ID</option>
          {current?.models.map(id => <option key={id}>{id}</option>)}
        </select></label>
        {current && !catalog.isFetching && model && !valid && <p className="text-amber-200">已保存的模型暂不可用，请重新选择。</p>}
        <p className="leading-6 text-zinc-400">费用与金额限制由 Magpie 管理。工作台保留请求次数、输出 Token 上限和调用前确认。测试连接与保存不会调用模型。</p>
        {error && <p role="alert" className="text-amber-200">{error}</p>}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="ghost" disabled={saving} onClick={close}>取消</Button>
          <Button type="submit" disabled={!valid || saving}>{saving ? '保存中…' : '保存默认配置'}</Button>
        </div>
      </form>
    </DialogContent>
  </Dialog>
}
