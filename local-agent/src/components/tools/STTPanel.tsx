import { useState, useCallback } from 'react'
import { getBackendUrl } from '@/lib/api'
import { cn } from '@/lib/utils'
import { Mic, Upload, Loader2, FileText, Volume2 } from 'lucide-react'

const LANGUAGES = [
  { code: 'zh', label: '中文' },
  { code: 'en', label: 'English' },
  { code: 'ja', label: '日本語' },
  { code: 'ko', label: '한국어' },
]

export function STTPanel() {
  const [language, setLanguage] = useState('zh')
  const [result, setResult] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [recording, setRecording] = useState(false)
  const [recDuration, setRecDuration] = useState(5)

  const handleUpload = useCallback(async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    setLoading(true)
    setResult(null)
    try {
      const formData = new FormData()
      formData.append('file', file)
      formData.append('language', language)
      const res = await fetch(`${getBackendUrl()}/api/stt/transcribe`, {
        method: 'POST',
        body: formData,
      })
      const data = await res.json()
      setResult(data.text || data.error || JSON.stringify(data, null, 2))
    } catch (err: any) {
      setResult('错误: ' + err.message)
    }
    setLoading(false)
  }, [language])

  const handleRecord = useCallback(async () => {
    setRecording(true)
    setLoading(true)
    setResult(null)
    try {
      const res = await fetch(`${getBackendUrl()}/api/stt/record?duration=${recDuration}`, { method: 'POST' })
      const data = await res.json()
      setResult(data.text || data.error || JSON.stringify(data, null, 2))
    } catch (err: any) {
      setResult('错误: ' + err.message)
    }
    setRecording(false)
    setLoading(false)
  }, [recDuration])

  return (
    <div className="space-y-4">
      {/* Language Selector */}
      <div>
        <label className="text-xs text-gray-400 mb-1 block">识别语言</label>
        <div className="flex gap-1.5">
          {LANGUAGES.map(l => (
            <button key={l.code} onClick={() => setLanguage(l.code)}
              className={cn(
                'px-3 py-1.5 rounded-lg text-xs font-medium transition-all',
                language === l.code
                  ? 'bg-[#5d63f0] text-white'
                  : 'bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-400'
              )}>
              {l.label}
            </button>
          ))}
        </div>
      </div>

      {/* Record */}
      <div className="bg-gray-50 dark:bg-gray-800 rounded-lg p-4 space-y-3">
        <div className="flex items-center gap-2">
          <Volume2 className="w-4 h-4 text-gray-400" />
          <span className="text-sm font-medium">录音识别</span>
        </div>
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2">
            <label className="text-xs text-gray-400">时长:</label>
            <input type="range" min={2} max={30} value={recDuration} onChange={e => setRecDuration(Number(e.target.value))}
              className="w-24 accent-[#5d63f0]" />
            <span className="text-xs text-gray-500 w-6">{recDuration}s</span>
          </div>
          <button onClick={handleRecord} disabled={loading}
            className={cn(
              'flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-medium transition-all',
              recording
                ? 'bg-red-500 text-white animate-pulse'
                : 'bg-[#5d63f0] text-white hover:bg-[#4f54d4]'
            )}>
            {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Mic className="w-3.5 h-3.5" />}
            {recording ? '录音中...' : '开始录音'}
          </button>
        </div>
      </div>

      {/* Upload */}
      <div className="bg-gray-50 dark:bg-gray-800 rounded-lg p-4 space-y-3">
        <div className="flex items-center gap-2">
          <Upload className="w-4 h-4 text-gray-400" />
          <span className="text-sm font-medium">上传音频文件</span>
        </div>
        <label className="flex items-center justify-center gap-2 py-3 border-2 border-dashed rounded-lg cursor-pointer hover:border-[#5d63f0] transition-colors text-xs text-gray-400">
          <Upload className="w-4 h-4" />
          选择音频文件 (.mp3, .wav, .m4a, .ogg)
          <input type="file" accept="audio/*,.mp3,.wav,.m4a,.ogg,.opus,.silk" onChange={handleUpload} className="hidden" />
        </label>
      </div>

      {/* Result */}
      {result && (
        <div className="space-y-2">
          <div className="flex items-center gap-1.5 text-xs text-gray-400">
            <FileText className="w-3.5 h-3.5" />
            识别结果
          </div>
          <div className="bg-gray-50 dark:bg-gray-800 rounded-lg p-3 text-sm whitespace-pre-wrap max-h-[200px] overflow-y-auto">
            {result}
          </div>
          <button onClick={() => { navigator.clipboard.writeText(result); }}
            className="text-xs text-[#5d63f0] hover:underline">
            复制文本
          </button>
        </div>
      )}
    </div>
  )
}
