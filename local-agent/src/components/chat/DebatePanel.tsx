import { useState } from 'react'
import { X, Loader2, Sparkles, CheckSquare, Square } from 'lucide-react'
import { useModelStore } from '@/stores'
import { Markdown } from '@/components/shared/Markdown'
import { getBackendUrl } from '@/lib/api'
import { resolveApiKey } from '@/lib/model'
import { cn } from '@/lib/utils'

interface Props {
  message: string
  open: boolean
  onClose: () => void
}

interface ModelResult {
  modelId: string
  modelName: string
  content: string
  status: 'pending' | 'running' | 'done' | 'error'
  error?: string
  duration?: number
}

export function DebatePanel({ message, open, onClose }: Props) {
  if (!open) return null
  return <DebatePanelInner message={message} onClose={onClose} />
}

function DebatePanelInner({ message, onClose }: { message: string; onClose: () => void }) {
  const models = useModelStore((s) => s.models)
  const [selected, setSelected] = useState<Set<string>>(new Set(models.slice(0, Math.min(3, models.length)).map((m) => m.id)))
  const [results, setResults] = useState<ModelResult[]>([])
  const [running, setRunning] = useState(false)

  const toggleModel = (id: string) => {
    if (running) return
    setSelected((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const startDebate = async () => {
    const selectedModels = models.filter((m) => selected.has(m.id))
    if (selectedModels.length === 0) return
    setRunning(true)
    setResults(selectedModels.map((m) => ({
      modelId: m.id, modelName: m.name, content: '', status: 'pending' as const,
    })))

    const backendUrl = getBackendUrl()
    await Promise.all(selectedModels.map(async (model) => {
      const start = Date.now()
      try {
        setResults((prev) => prev.map((r) => r.modelId === model.id ? { ...r, status: 'running' as const } : r))
        const apiKey = await resolveApiKey(model)
        const res = await fetch(`${backendUrl}/api/conversations/debate`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ message, llm_config: { provider: model.provider, base_url: model.base_url, model_id: model.model_id, api_key: apiKey } }),
        })
        const reader = res.body?.getReader()
        if (!reader) throw new Error('No stream')
        const decoder = new TextDecoder()
        let buffer = ''
        let content = ''
        while (true) {
          const { done, value } = await reader.read()
          if (done) break
          buffer += decoder.decode(value, { stream: true })
          const lines = buffer.split('\n')
          buffer = lines.pop() || ''
          for (const line of lines) {
            if (line.startsWith('data: ')) {
              const d = line.slice(6).trim()
              if (d === '[DONE]') break
              try {
                const p = JSON.parse(d)
                if (p.content) content += p.content
                if (p.error) { setResults((prev) => prev.map((r) => r.modelId === model.id ? { ...r, status: 'error' as const, error: p.error } : r)); return }
              } catch {}
            }
          }
          setResults((prev) => prev.map((r) => r.modelId === model.id ? { ...r, content, status: 'running' as const } : r))
        }
        setResults((prev) => prev.map((r) => r.modelId === model.id ? { ...r, content, status: 'done' as const, duration: Date.now() - start } : r))
      } catch (err: any) {
        setResults((prev) => prev.map((r) => r.modelId === model.id ? { ...r, status: 'error' as const, error: err.message } : r))
      }
    }))
    setRunning(false)
  }

  const finished = results.filter((r) => r.status === 'done').length

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div className="absolute inset-0 bg-black/60" onClick={onClose} />
      <div className="relative bg-card border border-border rounded-xl shadow-2xl w-[90vw] max-w-[1000px] max-h-[85vh] overflow-hidden flex flex-col z-10" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between px-5 py-3 border-b border-border">
          <div className="flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-primary" />
            <h2 className="font-semibold">多模型辩论</h2>
            {running && <span className="text-xs text-muted-foreground">({finished}/{results.length} 完成)</span>}
          </div>
          <button
            type="button"
            onClick={onClose}
            title="关闭"
            aria-label="关闭多模型辩论"
            className="p-1.5 hover:bg-muted rounded-lg"
          >
            <X className="w-4 h-4" aria-hidden />
          </button>
        </div>

        <div className="overflow-y-auto p-4">
          {results.length === 0 ? (
            <div className="space-y-4">
              <p className="text-sm text-muted-foreground">选择模型，同一问题并行对比：</p>
              <div className="grid grid-cols-2 gap-2">
                {models.map((m) => (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => toggleModel(m.id)}
                    title="选择或取消模型"
                    className={cn('flex items-center gap-2 px-3 py-2 text-sm rounded-lg border text-left',
                      selected.has(m.id) ? 'border-primary bg-primary/5' : 'border-border hover:bg-muted')}
                  >
                    {selected.has(m.id) ? (
                      <CheckSquare className="w-4 h-4 text-primary" aria-hidden />
                    ) : (
                      <Square className="w-4 h-4 text-muted-foreground" aria-hidden />
                    )}
                    <span>{m.name}</span>
                  </button>
                ))}
              </div>
              <button
                type="button"
                onClick={startDebate}
                disabled={selected.size === 0}
                title="开始多模型辩论"
                aria-label="开始多模型辩论"
                className="flex items-center gap-2 px-4 py-2 bg-primary text-primary-foreground rounded-lg text-sm hover:bg-primary/90 disabled:opacity-30"
              >
                <Sparkles className="w-4 h-4" aria-hidden />
                开始辩论 ({selected.size} 个模型)
              </button>
            </div>
          ) : (
            <div
              className={cn(
                'grid gap-4',
                results.length <= 1 ? 'grid-cols-1' : 'grid-cols-2'
              )}
            >
              {results.map((r) => (
                <div key={r.modelId} className="border border-border rounded-lg overflow-hidden">
                  <div className="flex items-center justify-between px-3 py-2 bg-muted/30 border-b border-border">
                    <span className="text-sm font-medium">{r.modelName}</span>
                    {r.status === 'running' && <Loader2 className="w-3.5 h-3.5 animate-spin text-primary" />}
                    {r.status === 'done' && r.duration && <span className="text-xs text-muted-foreground">{(r.duration / 1000).toFixed(1)}s</span>}
                    {r.status === 'error' && <span className="text-xs text-destructive">错误</span>}
                  </div>
                  <div className="p-3 max-h-[450px] overflow-y-auto">
                    {(r.status === 'running' || r.status === 'done') && (
                      <Markdown content={r.content} streaming={r.status === 'running'} />
                    )}
                    {r.status === 'error' && <p className="text-sm text-destructive">{r.error}</p>}
                    {r.status === 'pending' && <div className="h-16 skeleton" />}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
