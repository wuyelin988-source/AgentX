import { useState, useEffect, useCallback } from 'react'
import { getBackendUrl } from '@/lib/api'
import { cn } from '@/lib/utils'
import { Cpu, MemoryStick, HardDrive, Wifi, RefreshCw } from 'lucide-react'

/** 后端实际返回的系统信息结构 */
interface SysInfoRaw {
  system?: { platform: string; hostname: string; cpu_count: number; cpu_count_physical: number; total_memory_gb: number }
  cpu_percent: number
  memory: { total_gb: number; used_gb: number; percent: number }
  disk: Array<{ mountpoint: string; device: string; total_gb: number; used_gb: number; free_gb: number; percent: number }>
  network: { bytes_sent_mb: number; bytes_recv_mb: number; packets_sent?: number; packets_recv?: number }
  hostname?: string
  platform?: string
  uptime?: number
}

/** 前端使用的规范化结构 */
interface SysInfo {
  cpu_percent: number
  memory: { total_gb: number; used_gb: number; percent: number }
  disk: Array<{ mountpoint: string; percent: number; total_gb: number; used_gb: number }>
  network: { sent_mb: number; recv_mb: number }
  hostname: string
  platform: string
}

interface ProcessInfo {
  pid: number
  name: string
  cpu: number
  memory: number
}

/** 将后端原始响应规范化为前端所需结构 */
function normalizeSysInfo(raw: SysInfoRaw): SysInfo {
  return {
    cpu_percent: raw.cpu_percent ?? 0,
    memory: raw.memory ?? { total_gb: 0, used_gb: 0, percent: 0 },
    disk: Array.isArray(raw.disk)
      ? raw.disk.map(d => ({ mountpoint: d.mountpoint || d.device, percent: d.percent, total_gb: d.total_gb, used_gb: d.used_gb }))
      : [],
    network: {
      sent_mb: raw.network?.bytes_sent_mb ?? 0,
      recv_mb: raw.network?.bytes_recv_mb ?? 0,
    },
    hostname: raw.hostname || raw.system?.hostname || 'unknown',
    platform: raw.platform || raw.system?.platform || 'unknown',
  }
}

function formatSize(gb: number): string {
  if (gb < 1) return (gb * 1024).toFixed(0) + ' MB'
  return gb.toFixed(1) + ' GB'
}

export function SystemMonitorPanel() {
  const [info, setInfo] = useState<SysInfo | null>(null)
  const [processes, setProcesses] = useState<ProcessInfo[]>([])
  const [loading, setLoading] = useState(false)
  const [autoRefresh, setAutoRefresh] = useState(false)

  const refresh = useCallback(async () => {
    setLoading(true)
    try {
      const [sysRes, procRes] = await Promise.all([
        fetch(`${getBackendUrl()}/api/system/info`),
        fetch(`${getBackendUrl()}/api/system/processes?n=15`),
      ])
      if (sysRes.ok) {
        const raw: SysInfoRaw = await sysRes.json()
        setInfo(normalizeSysInfo(raw))
      }
      if (procRes.ok) {
        const d = await procRes.json()
        setProcesses(d.processes || [])
      }
    } catch (e) { console.error(e) }
    setLoading(false)
  }, [])

  useEffect(() => { refresh() }, [refresh])

  useEffect(() => {
    if (!autoRefresh) return
    const id = setInterval(refresh, 3000)
    return () => clearInterval(id)
  }, [autoRefresh, refresh])

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2">
        <button onClick={refresh} disabled={loading}
          className="lx-btn-ghost text-xs px-2 py-1 rounded">
          <RefreshCw className={cn('w-3 h-3 mr-1', loading && 'animate-spin')} />
          刷新
        </button>
        <label className="flex items-center gap-1 text-xs text-gray-500 cursor-pointer">
          <input type="checkbox" checked={autoRefresh} onChange={e => setAutoRefresh(e.target.checked)}
            className="rounded" />
          自动刷新
        </label>
      </div>

      {info && (
        <>
          {/* Resource Cards */}
          <div className="grid grid-cols-2 gap-2">
            {[
              { label: 'CPU', value: `${info.cpu_percent.toFixed(1)}%`, percent: info.cpu_percent, icon: Cpu, color: 'text-blue-500' },
              { label: '内存', value: `${formatSize(info.memory.used_gb)} / ${formatSize(info.memory.total_gb)}`, percent: info.memory.percent, icon: MemoryStick, color: 'text-green-500' },
              { label: '磁盘', value: `${info.disk.map(d => `${d.mountpoint} ${d.percent.toFixed(0)}%`).join(', ')}`, percent: 0, icon: HardDrive, color: 'text-orange-500' },
              { label: '网络', value: `↑${info.network.sent_mb.toFixed(1)} MB ↓${info.network.recv_mb.toFixed(1)} MB`, percent: 0, icon: Wifi, color: 'text-purple-500' },
            ].map(card => {
              const Icon = card.icon
              return (
                <div key={card.label} className="bg-gray-50 dark:bg-gray-800 rounded-lg p-3">
                  <div className="flex items-center gap-1.5 mb-2">
                    <Icon className={cn('w-3.5 h-3.5', card.color)} />
                    <span className="text-xs text-gray-400">{card.label}</span>
                  </div>
                  <div className="text-sm font-medium">{card.value}</div>
                  {card.percent > 0 && (
                    <div className="mt-2 h-1.5 bg-gray-200 dark:bg-gray-700 rounded-full overflow-hidden">
                      <div className={cn(
                        'h-full rounded-full transition-all duration-500',
                        card.percent > 80 ? 'bg-red-500' : card.percent > 50 ? 'bg-yellow-500' : 'bg-blue-500'
                      )} style={{ width: `${Math.min(card.percent, 100)}%` }} />
                    </div>
                  )}
                </div>
              )
            })}
          </div>

          {/* Disk details */}
          {info.disk.length > 0 && (
            <div>
              <div className="text-xs font-medium text-gray-400 mb-2">磁盘详情</div>
              <div className="space-y-1">
                {info.disk.map(d => (
                  <div key={d.mountpoint} className="flex items-center gap-2 text-xs">
                    <span className="text-gray-500 w-8">{d.mountpoint}</span>
                    <div className="flex-1 h-1.5 bg-gray-200 dark:bg-gray-700 rounded-full overflow-hidden">
                      <div className={cn(
                        'h-full rounded-full',
                        d.percent > 80 ? 'bg-red-500' : d.percent > 50 ? 'bg-yellow-500' : 'bg-blue-500'
                      )} style={{ width: `${Math.min(d.percent, 100)}%` }} />
                    </div>
                    <span className="text-gray-400 w-20 text-right">{formatSize(d.used_gb)} / {formatSize(d.total_gb)} ({d.percent.toFixed(0)}%)</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="flex gap-3 text-xs text-gray-400">
            <span>{info.hostname}</span>
            <span>{info.platform}</span>
          </div>
        </>
      )}

      {/* Process Table */}
      <div>
        <div className="text-xs font-medium text-gray-400 mb-2">进程列表 (Top 15)</div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-gray-400 border-b">
                <th className="text-left py-1 pr-2">PID</th>
                <th className="text-left py-1 pr-2">名称</th>
                <th className="text-right py-1 pr-2">CPU%</th>
                <th className="text-right py-1">内存%</th>
              </tr>
            </thead>
            <tbody>
              {processes.map(p => (
                <tr key={p.pid} className="border-b border-gray-100 dark:border-gray-800 hover:bg-gray-50 dark:hover:bg-gray-800/50">
                  <td className="py-1 pr-2 text-gray-400">{p.pid}</td>
                  <td className="py-1 pr-2 font-medium truncate max-w-[140px]">{p.name}</td>
                  <td className={cn('py-1 pr-2 text-right', p.cpu > 10 && 'text-red-500 font-medium')}>{p.cpu.toFixed(1)}</td>
                  <td className={cn('py-1 text-right', p.memory > 10 && 'text-orange-500 font-medium')}>{p.memory.toFixed(1)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
