import { useState } from 'react'
import { Globe, Loader2, Trash2 } from 'lucide-react'

export function ModelRow({ model, onDelete }: { model: ModelConfig; onDelete: () => void }) {
  const [testing, setTesting] = useState(false)
  const [testResult, setTestResult] = useState<string | null>(null)

  const testConnection = async () => {
    setTesting(true)
    try {
      const url = await window.electronAPI.app.getBackendUrl()
      const apiKey = await window.electronAPI.keys.get(model.provider)
      const res = await fetch(`${url}/api/models/${model.model_id}/test`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...model, api_key: apiKey }),
      })
      const data = await res.json()
      setTestResult(data.status === 'ok' ? `连接成功` : `失败: ${data.message || '未知错误'}`)
    } catch {
      setTestResult('连接失败')
    }
    setTesting(false)
  }

  return (
    <div className="flex items-center gap-3 px-4 py-2.5 bg-gray-50 dark:bg-gray-800/50 rounded-xl text-sm border border-gray-100/60 dark:border-gray-700/40">
      <Globe className="w-3.5 h-3.5 text-orange-400" />
      <span className="flex-1 font-medium text-gray-800 dark:text-gray-200">{model.name}</span>
      <span className="text-xs text-gray-400 dark:text-gray-500">{model.model_id}</span>
      {testResult && <span className="text-xs text-gray-500">{testResult}</span>}
      <button
        type="button"
        onClick={testConnection}
        disabled={testing}
        title="测试模型连接"
        aria-label="测试模型连接"
        className="px-2.5 py-1 text-xs bg-white dark:bg-gray-700 hover:bg-gray-100 dark:hover:bg-gray-600 rounded-lg border border-gray-200/60 dark:border-gray-600/40 disabled:opacity-50 transition-colors"
      >
        {testing ? (
          <Loader2 className="w-3 h-3 animate-spin" aria-hidden />
        ) : '测试'}
      </button>
      <button
        type="button"
        onClick={onDelete}
        title="删除模型"
        aria-label="删除模型"
        className="p-1 rounded-lg hover:bg-red-50 dark:hover:bg-red-900/20 text-gray-400 hover:text-red-500 transition-colors"
      >
        <Trash2 className="w-3 h-3" aria-hidden />
      </button>
    </div>
  )
}
