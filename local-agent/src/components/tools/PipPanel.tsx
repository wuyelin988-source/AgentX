import { useState, useCallback } from 'react'
import { getBackendUrl } from '@/lib/api'
import { cn } from '@/lib/utils'
import { Package, Search, Download, RefreshCw, Loader2, CheckCircle, AlertCircle } from 'lucide-react'

export function PipPanel() {
  const [packages, setPackages] = useState<{name: string; version: string}[]>([])
  const [filtered, setFiltered] = useState<typeof packages>([])
  const [search, setSearch] = useState('')
  const [installInput, setInstallInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [installing, setInstalling] = useState(false)
  const [installResult, setInstallResult] = useState<{ok: boolean; message: string} | null>(null)

  const loadPackages = useCallback(async () => {
    setLoading(true)
    try {
      const res = await fetch(`${getBackendUrl()}/api/pip/list`)
      const data = await res.json()
      setPackages(data.packages || [])
    } catch (e) { console.error(e) }
    setLoading(false)
  }, [])

  const handleSearch = (term: string) => {
    setSearch(term)
    if (!term) { setFiltered(packages); return }
    setFiltered(packages.filter(p => p.name.toLowerCase().includes(term.toLowerCase())))
  }

  const handleInstall = useCallback(async () => {
    const pkgs = installInput.split(/[\s,]+/).filter(Boolean)
    if (!pkgs.length) return
    setInstalling(true)
    setInstallResult(null)
    try {
      const res = await fetch(`${getBackendUrl()}/api/pip/install`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ packages: pkgs }),
      })
      const data = await res.json()
      setInstallResult({ ok: data.status === 'ok' || data.success, message: data.output || data.error || JSON.stringify(data) })
      if (data.status === 'ok') loadPackages()
    } catch (e: any) {
      setInstallResult({ ok: false, message: e.message })
    }
    setInstalling(false)
  }, [installInput, loadPackages])

  const handleCheck = useCallback(async (pkg: string) => {
    try {
      const res = await fetch(`${getBackendUrl()}/api/pip/check`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ package: pkg }),
      })
      const data = await res.json()
      alert(`${pkg}: ${data.installed ? `已安装 (${data.version})` : '未安装'}`)
    } catch (e: any) {
      alert('检查失败: ' + e.message)
    }
  }, [])

  return (
    <div className="space-y-4">
      {/* Install */}
      <div className="bg-gray-50 dark:bg-gray-800 rounded-lg p-3 space-y-2">
        <div className="flex items-center gap-1.5 text-sm font-medium">
          <Download className="w-4 h-4 text-[#5d63f0]" />
          安装包
        </div>
        <div className="flex gap-2">
          <input value={installInput} onChange={e => setInstallInput(e.target.value)}
            placeholder="package1 package2 ... (空格分隔)"
            className="flex-1 px-3 py-2 text-xs border rounded-lg bg-transparent"
            onKeyDown={e => e.key === 'Enter' && handleInstall()} />
          <button onClick={handleInstall} disabled={installing || !installInput.trim()}
            className="px-3 py-2 rounded-lg text-xs font-medium text-white bg-[#5d63f0] hover:bg-[#4f54d4] disabled:opacity-50 flex items-center gap-1">
            {installing ? <Loader2 className="w-3 h-3 animate-spin" /> : <Download className="w-3 h-3" />}
            安装
          </button>
        </div>
        {installResult && (
          <div className={cn(
            'flex items-start gap-1.5 text-xs p-2 rounded',
            installResult.ok ? 'bg-green-50 dark:bg-green-900/20 text-green-600' : 'bg-red-50 dark:bg-red-900/20 text-red-500'
          )}>
            {installResult.ok ? <CheckCircle className="w-3.5 h-3.5 mt-0.5 shrink-0" /> : <AlertCircle className="w-3.5 h-3.5 mt-0.5 shrink-0" />}
            <pre className="whitespace-pre-wrap">{installResult.message}</pre>
          </div>
        )}
      </div>

      {/* Package List */}
      <div className="space-y-2">
        <div className="flex items-center gap-2">
          <div className="flex-1 relative">
            <Search className="absolute left-2 top-1/2 -translate-y-1/2 w-3 h-3 text-gray-400" />
            <input type="text" value={search} onChange={e => handleSearch(e.target.value)}
              placeholder="搜索已安装包..." className="w-full pl-7 pr-2 py-1.5 text-xs border rounded-lg bg-transparent" />
          </div>
          <button onClick={loadPackages} disabled={loading}
            className="p-1.5 hover:bg-gray-100 dark:hover:bg-gray-800 rounded-lg">
            <RefreshCw className={cn('w-3.5 h-3.5', loading && 'animate-spin')} />
          </button>
        </div>

        <div className="max-h-[300px] overflow-y-auto">
          {filtered.length === 0 && !loading && (
            <div className="text-center text-xs text-gray-400 py-8">
              <Package className="w-6 h-6 mx-auto mb-2 opacity-30" />
              {packages.length === 0 ? '点击刷新加载包列表' : '无匹配结果'}
            </div>
          )}
          {filtered.map(pkg => (
            <div key={pkg.name} className="flex items-center gap-2 px-2 py-1.5 text-xs hover:bg-gray-50 dark:hover:bg-gray-800/50 rounded group">
              <span className="flex-1 font-medium truncate">{pkg.name}</span>
              <span className="text-gray-400">{pkg.version}</span>
              <button onClick={() => handleCheck(pkg.name)}
                className="opacity-0 group-hover:opacity-100 p-0.5 hover:bg-gray-200 dark:hover:bg-gray-700 rounded transition-opacity"
                title="检查更新">
                <RefreshCw className="w-3 h-3" />
              </button>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
