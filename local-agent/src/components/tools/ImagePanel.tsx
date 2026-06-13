import { useState, useCallback } from 'react'
import { getBackendUrl } from '@/lib/api'
import { cn } from '@/lib/utils'
import { ImagePlus, Eye, Loader2, Download, Sparkles } from 'lucide-react'

type SubTab = 'generate' | 'analyze'

const MODELS = ['dall-e-3', 'dall-e-2', 'stable-diffusion', 'dashscope-wanx']
const SIZES = ['1024x1024', '1024x1792', '1792x1024', '512x512']

export function ImagePanel() {
  const [subTab, setSubTab] = useState<SubTab>('generate')
  // Generate state
  const [prompt, setPrompt] = useState('')
  const [model, setModel] = useState('dall-e-3')
  const [size, setSize] = useState('1024x1024')
  const [genLoading, setGenLoading] = useState(false)
  const [genResult, setGenResult] = useState<{ url?: string; base64?: string; error?: string } | null>(null)
  // Analyze state
  const [analyzeFile, setAnalyzeFile] = useState<string | null>(null)
  const [analyzePrompt, setAnalyzePrompt] = useState('请描述这张图片的内容。')
  const [analyzeLoading, setAnalyzeLoading] = useState(false)
  const [analyzeResult, setAnalyzeResult] = useState<string | null>(null)

  const handleGenerate = useCallback(async () => {
    if (!prompt.trim()) return
    setGenLoading(true)
    setGenResult(null)
    try {
      const res = await fetch(`${getBackendUrl()}/api/image/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt, model, size }),
      })
      const data = await res.json()
      setGenResult(data)
    } catch (e: any) {
      setGenResult({ error: e.message })
    }
    setGenLoading(false)
  }, [prompt, model, size])

  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    const reader = new FileReader()
    reader.onload = () => {
      setAnalyzeFile(reader.result as string)
    }
    reader.readAsDataURL(file)
  }

  const handleAnalyze = useCallback(async () => {
    if (!analyzeFile) return
    setAnalyzeLoading(true)
    setAnalyzeResult(null)
    try {
      const base64 = analyzeFile.replace(/^data:image\/\w+;base64,/, '')
      const res = await fetch(`${getBackendUrl()}/api/image/analyze`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ image_base64: base64, prompt: analyzePrompt }),
      })
      const data = await res.json()
      setAnalyzeResult(data.description || data.content || data.error || JSON.stringify(data, null, 2))
    } catch (e: any) {
      setAnalyzeResult('错误: ' + e.message)
    }
    setAnalyzeLoading(false)
  }, [analyzeFile, analyzePrompt])

  return (
    <div className="space-y-4">
      {/* Sub-tabs */}
      <div className="flex gap-1 p-0.5 bg-gray-100 dark:bg-gray-800 rounded-lg">
        {([
          ['generate', '生成图片', ImagePlus],
          ['analyze', '分析图片', Eye],
        ] as const).map(([id, label, Icon]) => (
          <button key={id} onClick={() => setSubTab(id)}
            className={cn(
              'flex-1 flex items-center justify-center gap-1.5 py-1.5 rounded-md text-xs font-medium transition-all',
              subTab === id ? 'bg-white dark:bg-gray-700 shadow-sm text-gray-900 dark:text-gray-100' : 'text-gray-500'
            )}>
            <Icon className="w-3.5 h-3.5" />
            {label}
          </button>
        ))}
      </div>

      {subTab === 'generate' && (
        <div className="space-y-3">
          <textarea value={prompt} onChange={e => setPrompt(e.target.value)}
            placeholder="描述你想生成的图片..."
            rows={3} className="w-full px-3 py-2 text-sm border rounded-lg bg-transparent resize-none" />

          <div className="flex flex-wrap gap-3">
            <div className="flex-1 min-w-[120px]">
              <label className="text-xs text-gray-400 mb-1 block">模型</label>
              <select value={model} onChange={e => setModel(e.target.value)}
                className="w-full px-2 py-1.5 text-xs border rounded bg-transparent">
                {MODELS.map(m => <option key={m} value={m}>{m}</option>)}
              </select>
            </div>
            <div className="flex-1 min-w-[120px]">
              <label className="text-xs text-gray-400 mb-1 block">尺寸</label>
              <select value={size} onChange={e => setSize(e.target.value)}
                className="w-full px-2 py-1.5 text-xs border rounded bg-transparent">
                {SIZES.map(s => <option key={s} value={s}>{s}</option>)}
              </select>
            </div>
          </div>

          <button onClick={handleGenerate} disabled={genLoading || !prompt.trim()}
            className="w-full py-2 rounded-lg text-sm font-medium text-white bg-[#5d63f0] hover:bg-[#4f54d4] disabled:opacity-50 transition-colors flex items-center justify-center gap-2">
            {genLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
            {genLoading ? '生成中...' : '生成图片'}
          </button>

          {genResult && (
            <div className="space-y-2">
              {genResult.error && (
                <div className="text-red-500 text-xs bg-red-50 dark:bg-red-900/20 rounded-lg p-3">{genResult.error}</div>
              )}
              {(genResult.url || genResult.base64) && (
                <div className="border rounded-lg overflow-hidden">
                  <img
                    src={genResult.base64 ? `data:image/png;base64,${genResult.base64}` : genResult.url}
                    alt="generated" className="w-full h-auto max-h-[400px] object-contain" />
                </div>
              )}
              {genResult.url && (
                <a href={genResult.url} download className="flex items-center gap-1 text-xs text-[#5d63f0] hover:underline">
                  <Download className="w-3 h-3" /> 下载原图
                </a>
              )}
            </div>
          )}
        </div>
      )}

      {subTab === 'analyze' && (
        <div className="space-y-3">
          <div className="border-2 border-dashed rounded-lg p-6 text-center cursor-pointer hover:border-[#5d63f0] transition-colors"
            onClick={() => document.getElementById('image-upload')?.click()}>
            {analyzeFile ? (
              <img src={analyzeFile} alt="preview" className="max-h-[200px] mx-auto rounded" />
            ) : (
              <div className="text-gray-400 text-xs">
                <ImagePlus className="w-8 h-8 mx-auto mb-2 opacity-50" />
                点击上传图片
              </div>
            )}
            <input id="image-upload" type="file" accept="image/*" onChange={handleFileUpload} className="hidden" />
          </div>

          <textarea value={analyzePrompt} onChange={e => setAnalyzePrompt(e.target.value)}
            placeholder="分析提示词（可选）..."
            rows={2} className="w-full px-3 py-2 text-sm border rounded-lg bg-transparent resize-none" />

          <button onClick={handleAnalyze} disabled={analyzeLoading || !analyzeFile}
            className="w-full py-2 rounded-lg text-sm font-medium text-white bg-[#5d63f0] hover:bg-[#4f54d4] disabled:opacity-50 transition-colors flex items-center justify-center gap-2">
            {analyzeLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Eye className="w-4 h-4" />}
            {analyzeLoading ? '分析中...' : '分析图片'}
          </button>

          {analyzeResult && (
            <div className="bg-gray-50 dark:bg-gray-800 rounded-lg p-3 text-sm whitespace-pre-wrap">{analyzeResult}</div>
          )}
        </div>
      )}
    </div>
  )
}
