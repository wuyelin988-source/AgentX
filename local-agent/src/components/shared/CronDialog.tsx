import { useEffect, useState } from 'react'
import { X, Trash2, FileText } from 'lucide-react'
import { useCronStore } from '@/stores'

interface CronDialogProps {
  open: boolean
  onClose: () => void
}

export function CronDialog({ open, onClose }: CronDialogProps) {
  const { jobs, selectedLog, loading, load, create, update, remove, loadLog } = useCronStore()
  const [type, setType] = useState<'cron' | 'onetime'>('cron')
  const [schedule, setSchedule] = useState('*/1 * * * *')
  const [runAt, setRunAt] = useState('')
  const [prompt, setPrompt] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    if (open) void load()
  }, [open, load])

  if (!open) return null

  const submit = async () => {
    setError('')
    try {
      await create({
        type,
        prompt,
        schedule: type === 'cron' ? schedule : undefined,
        run_at: type === 'onetime' ? runAt : undefined,
      })
      setPrompt('')
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err))
    }
  }

  return (
    <div className="fixed inset-0 z-[80] flex items-center justify-center bg-black/30">
      <div className="flex h-[78vh] w-[860px] max-w-[94vw] flex-col rounded-2xl bg-white shadow-2xl dark:bg-gray-900">
        <div className="flex items-center justify-between border-b border-gray-100 px-5 py-4 dark:border-white/10">
          <div>
            <h2 className="text-lg font-semibold">定时任务</h2>
            <p className="text-sm text-gray-500">创建、查看、删除任务，并读取最近一次执行日志。</p>
          </div>
          <button type="button" onClick={onClose} className="rounded-lg p-2 hover:bg-gray-100 dark:hover:bg-white/10" aria-label="关闭定时任务">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="grid min-h-0 flex-1 grid-cols-[320px_1fr] gap-0">
          <div className="space-y-3 border-r border-gray-100 p-4 dark:border-white/10">
            <select aria-label="定时任务类型" value={type} onChange={(e) => setType(e.target.value as 'cron' | 'onetime')} className="w-full rounded-lg border px-3 py-2 text-sm dark:border-white/10 dark:bg-gray-800">
              <option value="cron">Cron 循环任务</option>
              <option value="onetime">一次性任务</option>
            </select>
            {type === 'cron' ? (
              <input value={schedule} onChange={(e) => setSchedule(e.target.value)} className="w-full rounded-lg border px-3 py-2 text-sm dark:border-white/10 dark:bg-gray-800" placeholder="*/1 * * * *" />
            ) : (
              <input value={runAt} onChange={(e) => setRunAt(e.target.value)} className="w-full rounded-lg border px-3 py-2 text-sm dark:border-white/10 dark:bg-gray-800" placeholder="2026-06-01 09:00" />
            )}
            <textarea value={prompt} onChange={(e) => setPrompt(e.target.value)} className="h-28 w-full rounded-lg border px-3 py-2 text-sm dark:border-white/10 dark:bg-gray-800" placeholder="到时间后要执行的任务" aria-label="定时任务内容" />
            {error && <div className="rounded-lg bg-red-50 px-3 py-2 text-xs text-red-600">{error}</div>}
            <button type="button" onClick={submit} disabled={!prompt.trim()} className="w-full rounded-lg bg-[#5d63f0] px-4 py-2 text-sm font-medium text-white disabled:opacity-50">
              创建任务
            </button>
          </div>

          <div className="min-h-0 overflow-y-auto p-4">
            {loading ? <div className="text-sm text-gray-500">加载中...</div> : (
              <div className="space-y-3">
                {jobs.map((job) => (
                  <div key={job.id} className="rounded-xl border border-gray-100 p-3 dark:border-white/10">
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <div className="text-sm font-medium">{job.type === 'cron' ? job.schedule : job.run_at}</div>
                        <div className="mt-1 line-clamp-2 text-sm text-gray-500">{job.prompt}</div>
                        <div className="mt-1 text-xs text-gray-400">{job.id}</div>
                      </div>
                      <div className="flex shrink-0 gap-1">
                        {job.type === 'cron' && (
                          <button type="button" onClick={() => update(job.id, { enabled: !job.enabled })} className="rounded-lg border px-2 py-1 text-xs dark:border-white/10">
                            {job.enabled === false ? '启用' : '停用'}
                          </button>
                        )}
                        <button type="button" onClick={() => loadLog(job.id)} className="rounded-lg p-2 hover:bg-gray-100 dark:hover:bg-white/10" title="查看日志">
                          <FileText className="h-4 w-4" />
                        </button>
                        <button type="button" onClick={() => remove(job.id)} className="rounded-lg p-2 text-red-500 hover:bg-red-50 dark:hover:bg-red-500/10" title="删除">
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </div>
                  </div>
                ))}
                {jobs.length === 0 && <div className="py-10 text-center text-sm text-gray-400">暂无定时任务</div>}
              </div>
            )}
            {selectedLog && (
              <pre className="mt-4 max-h-64 overflow-auto rounded-xl bg-gray-950 p-3 text-xs text-gray-100">
                {JSON.stringify(selectedLog, null, 2)}
              </pre>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}


export default CronDialog
