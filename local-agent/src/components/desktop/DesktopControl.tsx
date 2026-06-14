import { useState, useEffect, useCallback, useRef } from 'react'
import { CONFIG } from '@/lib/config'
import { cn } from '@/lib/utils'
import {
  Monitor,
  MousePointer,
  Keyboard,
  Clipboard,
  AppWindow,
  Scan,
  Activity,
  X,
  RefreshCw,
  Target,
  CornerDownLeft,
  Copy,
  Search,
  Image,
  FileText,
  Loader2,
  Minimize2,
  Type,
} from 'lucide-react'

// ============================================================
// Types
// ============================================================

interface ScreenInfo {
  width: number
  height: number
  mouse_x: number
  mouse_y: number
  mouse_on_screen: boolean
}

interface WindowInfo {
  title: string
  left: number
  top: number
  width: number
  height: number
  is_active: boolean
  is_minimized: boolean
  is_maximized: boolean
}

interface ProcessInfo {
  pid: number
  name: string
  cpu: number
  memory: number
  status: string
}

interface DesktopActionResponse {
  status?: string
  error?: string
  [key: string]: unknown
}

// ============================================================
// API helpers
// ============================================================

const API = CONFIG.API_BASE || 'http://127.0.0.1:18722'

async function getJson(path: string): Promise<unknown> {
  const res = await fetch(`${API}${path}`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return res.json()
}

async function postAction(action: string, params: Record<string, unknown> = {}): Promise<DesktopActionResponse> {
  const res = await fetch(`${API}/api/desktop/action`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ action, params }),
  })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return res.json()
}

// ============================================================
// Tab definition
// ============================================================

type TabId = 'screen' | 'windows' | 'processes' | 'mouse' | 'keyboard' | 'clipboard' | 'ocr'

interface TabDef {
  id: TabId
  label: string
  icon: typeof Monitor
}

const TABS: TabDef[] = [
  { id: 'screen', label: '\u5c4f\u5e55', icon: Monitor },
  { id: 'windows', label: '\u7a97\u53e3', icon: AppWindow },
  { id: 'processes', label: '\u8fdb\u7a0b', icon: Activity },
  { id: 'mouse', label: '\u9f20\u6807', icon: MousePointer },
  { id: 'keyboard', label: '\u952e\u76d8', icon: Keyboard },
  { id: 'clipboard', label: '\u526a\u8d34\u677f', icon: Clipboard },
  { id: 'ocr', label: 'OCR', icon: FileText },
]

// ============================================================
// Sub-components
// ============================================================

function ScreenTab() {
  const [info, setInfo] = useState<ScreenInfo | null>(null)
  const [screenshot, setScreenshot] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  const refresh = useCallback(async () => {
    setLoading(true)
    try {
      const data = await getJson('/api/desktop/screen') as ScreenInfo
      setInfo(data)
    } catch (e) {
      console.error(e)
    }
    setLoading(false)
  }, [])

  const takeScreenshot = useCallback(async () => {
    setLoading(true)
    try {
      const data = await postAction('screenshot_base64')
      if (data.image_base64) {
        setScreenshot(`data:image/png;base64,${data.image_base64}`)
      }
    } catch (e) {
      console.error(e)
    }
    setLoading(false)
  }, [])

  useEffect(() => { refresh() }, [refresh])

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2">
        <button onClick={refresh} disabled={loading} className="lx-btn-ghost text-xs px-2 py-1 rounded">
          <RefreshCw className={cn('w-3 h-3 mr-1', loading && 'animate-spin')} />
          {'\u5237\u65b0'}
        </button>
        <button onClick={takeScreenshot} disabled={loading} className="lx-btn-ghost text-xs px-2 py-1 rounded">
          <Image className="w-3 h-3 mr-1" />
          {'\u622a\u56fe'}
        </button>
      </div>

      {info && (
        <div className="grid grid-cols-2 gap-2 text-xs">
          <div className="bg-gray-50 dark:bg-gray-800 rounded p-2">
            <div className="text-gray-400 mb-1">{'\u5206\u8fa8\u7387'}</div>
            <div className="font-medium">{info.width} x {info.height}</div>
          </div>
          <div className="bg-gray-50 dark:bg-gray-800 rounded p-2">
            <div className="text-gray-400 mb-1">{'\u9f20\u6807\u4f4d\u7f6e'}</div>
            <div className="font-medium">({info.mouse_x}, {info.mouse_y})</div>
          </div>
        </div>
      )}

      {screenshot && (
        <div className="border rounded overflow-hidden">
          <img src={screenshot} alt="screenshot" className="w-full h-auto max-h-[300px] object-contain" />
        </div>
      )}
    </div>
  )
}

function WindowsTab() {
  const [windows, setWindows] = useState<WindowInfo[]>([])
  const [loading, setLoading] = useState(false)
  const [searchTerm, setSearchTerm] = useState('')

  const refresh = useCallback(async () => {
    setLoading(true)
    try {
      const data = await getJson('/api/desktop/windows') as { windows: WindowInfo[] }
      setWindows(data.windows || [])
    } catch (e) {
      console.error(e)
    }
    setLoading(false)
  }, [])

  useEffect(() => { refresh() }, [refresh])

  const filtered = windows.filter(w =>
    w.title.toLowerCase().includes(searchTerm.toLowerCase())
  )

  const handleFocus = async (title: string) => {
    await postAction('window_focus', { title })
  }

  const handleMinimize = async (title: string) => {
    await postAction('window_minimize', { title })
  }

  const handleClose = async (title: string) => {
    await postAction('window_close', { title })
    refresh()
  }

  return (
    <div className="space-y-2">
      <div className="flex items-center gap-2">
        <div className="flex-1 relative">
          <Search className="absolute left-2 top-1/2 -translate-y-1/2 w-3 h-3 text-gray-400" />
          <input
            type="text"
            value={searchTerm}
            onChange={e => setSearchTerm(e.target.value)}
            placeholder={'\u641c\u7d22\u7a97\u53e3...'}
            className="w-full pl-7 pr-2 py-1 text-xs border rounded bg-transparent"
          />
        </div>
        <button onClick={refresh} disabled={loading} className="lx-btn-ghost text-xs px-2 py-1 rounded">
          <RefreshCw className={cn('w-3 h-3', loading && 'animate-spin')} />
        </button>
      </div>

      <div className="max-h-[300px] overflow-y-auto space-y-1">
        {filtered.slice(0, 50).map((w, i) => (
          <div
            key={i}
            className={cn(
              'flex items-center gap-2 px-2 py-1.5 rounded text-xs group hover:bg-gray-100 dark:hover:bg-gray-800',
              w.is_active && 'bg-blue-50 dark:bg-blue-900/20'
            )}
          >
            <div className="flex-1 min-w-0">
              <div className="truncate font-medium">{w.title}</div>
              <div className="text-gray-400">{w.width}x{w.height} @ ({w.left},{w.top})</div>
            </div>
            <div className="flex gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
              <button onClick={() => handleFocus(w.title)} className="p-1 hover:bg-gray-200 dark:hover:bg-gray-700 rounded" title={'\u6fc0\u6d3b'}>
                <Target className="w-3 h-3" />
              </button>
              <button onClick={() => handleMinimize(w.title)} className="p-1 hover:bg-gray-200 dark:hover:bg-gray-700 rounded" title={'\u6700\u5c0f\u5316'}>
                <Minimize2 className="w-3 h-3" />
              </button>
              <button onClick={() => handleClose(w.title)} className="p-1 hover:bg-red-100 dark:hover:bg-red-900/30 rounded text-red-500" title={'\u5173\u95ed'}>
                <X className="w-3 h-3" />
              </button>
            </div>
          </div>
        ))}
        {filtered.length === 0 && (
          <div className="text-center text-gray-400 py-4 text-xs">{'\u65e0\u5339\u914d\u7a97\u53e3'}</div>
        )}
      </div>
    </div>
  )
}

function ProcessesTab() {
  const [processes, setProcesses] = useState<ProcessInfo[]>([])
  const [loading, setLoading] = useState(false)
  const [filter, setFilter] = useState('')

  const refresh = useCallback(async () => {
    setLoading(true)
    try {
      const path = filter ? `/api/desktop/processes?filter=${encodeURIComponent(filter)}` : '/api/desktop/processes'
      const data = await getJson(path) as { processes: ProcessInfo[] }
      setProcesses(data.processes || [])
    } catch (e) {
      console.error(e)
    }
    setLoading(false)
  }, [filter])

  useEffect(() => { refresh() }, [refresh])

  const handleKill = async (pid: number) => {
    await postAction('process_kill', { pid })
    refresh()
  }

  return (
    <div className="space-y-2">
      <div className="flex items-center gap-2">
        <div className="flex-1 relative">
          <Search className="absolute left-2 top-1/2 -translate-y-1/2 w-3 h-3 text-gray-400" />
          <input
            type="text"
            value={filter}
            onChange={e => setFilter(e.target.value)}
            placeholder={'\u8fc7\u6ee4\u8fdb\u7a0b\u540d...'}
            className="w-full pl-7 pr-2 py-1 text-xs border rounded bg-transparent"
          />
        </div>
        <button onClick={refresh} disabled={loading} className="lx-btn-ghost text-xs px-2 py-1 rounded">
          <RefreshCw className={cn('w-3 h-3', loading && 'animate-spin')} />
        </button>
      </div>

      <div className="max-h-[300px] overflow-y-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="text-gray-400 border-b">
              <th className="text-left py-1 pr-2">PID</th>
              <th className="text-left py-1 pr-2">{'\u540d\u79f0'}</th>
              <th className="text-right py-1 pr-2">CPU%</th>
              <th className="text-right py-1 pr-2">{'\u5185\u5b58%'}</th>
              <th className="text-right py-1"></th>
            </tr>
          </thead>
          <tbody>
            {processes.map((p) => (
              <tr key={p.pid} className="border-b border-gray-100 dark:border-gray-800 hover:bg-gray-50 dark:hover:bg-gray-800/50">
                <td className="py-1 pr-2 text-gray-400">{p.pid}</td>
                <td className="py-1 pr-2 font-medium truncate max-w-[150px]">{p.name}</td>
                <td className="py-1 pr-2 text-right">{p.cpu.toFixed(1)}</td>
                <td className="py-1 pr-2 text-right">{p.memory.toFixed(1)}</td>
                <td className="py-1 text-right">
                  <button onClick={() => handleKill(p.pid)} className="p-1 hover:bg-red-100 dark:hover:bg-red-900/30 rounded text-red-400 hover:text-red-600" title={'\u7ec8\u6b62\u8fdb\u7a0b'}>
                    <X className="w-3 h-3" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

function MouseTab() {
  const [x, setX] = useState('500')
  const [y, setY] = useState('500')
  const [result, setResult] = useState<string>('')

  const doAction = async (action: string, params: Record<string, unknown> = {}) => {
    try {
      const data = await postAction(action, params)
      setResult(JSON.stringify(data, null, 2))
    } catch (e) {
      setResult(String(e))
    }
  }

  const getPosition = async () => {
    try {
      const data = await postAction('mouse_position')
      setResult(JSON.stringify(data, null, 2))
      if (data.x !== undefined && data.y !== undefined) {
        setX(String(data.x))
        setY(String(data.y))
      }
    } catch (e) {
      setResult(String(e))
    }
  }

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2">
        <label className="text-xs text-gray-400">X:</label>
        <input type="number" value={x} onChange={e => setX(e.target.value)}
          className="w-20 px-2 py-1 text-xs border rounded bg-transparent" />
        <label className="text-xs text-gray-400">Y:</label>
        <input type="number" value={y} onChange={e => setY(e.target.value)}
          className="w-20 px-2 py-1 text-xs border rounded bg-transparent" />
        <button onClick={getPosition} className="lx-btn-ghost text-xs px-2 py-1 rounded">
          <Target className="w-3 h-3 mr-1" />
          {'\u83b7\u53d6\u4f4d\u7f6e'}
        </button>
      </div>

      <div className="flex flex-wrap gap-2">
        <button onClick={() => doAction('mouse_move', { x: Number(x), y: Number(y) })}
          className="lx-btn-ghost text-xs px-3 py-1.5 rounded border">
          <MousePointer className="w-3 h-3 mr-1" />
          {'\u79fb\u52a8'}
        </button>
        <button onClick={() => doAction('mouse_click', { x: Number(x), y: Number(y) })}
          className="lx-btn-ghost text-xs px-3 py-1.5 rounded border">
          <CornerDownLeft className="w-3 h-3 mr-1" />
          {'\u70b9\u51fb'}
        </button>
        <button onClick={() => doAction('mouse_double_click', { x: Number(x), y: Number(y) })}
          className="lx-btn-ghost text-xs px-3 py-1.5 rounded border">
          {'\u53cc\u51fb'}
        </button>
        <button onClick={() => doAction('mouse_right_click', { x: Number(x), y: Number(y) })}
          className="lx-btn-ghost text-xs px-3 py-1.5 rounded border">
          {'\u53f3\u952e'}
        </button>
        <button onClick={() => doAction('mouse_scroll', { clicks: -3 })}
          className="lx-btn-ghost text-xs px-3 py-1.5 rounded border">
          {'\u5411\u4e0b\u6eda\u52a8'}
        </button>
        <button onClick={() => doAction('mouse_scroll', { clicks: 3 })}
          className="lx-btn-ghost text-xs px-3 py-1.5 rounded border">
          {'\u5411\u4e0a\u6eda\u52a8'}
        </button>
      </div>

      {result && (
        <pre className="text-xs bg-gray-50 dark:bg-gray-800 rounded p-2 overflow-x-auto max-h-[120px]">
          {result}
        </pre>
      )}
    </div>
  )
}

function KeyboardTab() {
  const [text, setText] = useState('')
  const [result, setResult] = useState<string>('')

  const doAction = async (action: string, params: Record<string, unknown> = {}) => {
    try {
      const data = await postAction(action, params)
      setResult(JSON.stringify(data, null, 2))
    } catch (e) {
      setResult(String(e))
    }
  }

  return (
    <div className="space-y-3">
      <div>
        <textarea
          value={text}
          onChange={e => setText(e.target.value)}
          placeholder={'\u8f93\u5165\u8981\u952e\u5165\u7684\u6587\u672c...'}
          rows={3}
          className="w-full px-2 py-1.5 text-xs border rounded bg-transparent resize-none"
        />
      </div>

      <div className="flex flex-wrap gap-2">
        <button onClick={() => doAction('keyboard_type', { text })}
          className="lx-btn-ghost text-xs px-3 py-1.5 rounded border">
          <Type className="w-3 h-3 mr-1" />
          {'\u952e\u5165\u6587\u672c'}
        </button>
        <button onClick={() => doAction('keyboard_press', { keys: ['enter'] })}
          className="lx-btn-ghost text-xs px-3 py-1.5 rounded border">
          <CornerDownLeft className="w-3 h-3 mr-1" />
          Enter
        </button>
        <button onClick={() => doAction('keyboard_press', { keys: ['tab'] })}
          className="lx-btn-ghost text-xs px-3 py-1.5 rounded border">
          Tab
        </button>
        <button onClick={() => doAction('keyboard_press', { keys: ['escape'] })}
          className="lx-btn-ghost text-xs px-3 py-1.5 rounded border">
          Esc
        </button>
        <button onClick={() => doAction('keyboard_hotkey', { keys: ['ctrl', 'c'] })}
          className="lx-btn-ghost text-xs px-3 py-1.5 rounded border">
          Ctrl+C
        </button>
        <button onClick={() => doAction('keyboard_hotkey', { keys: ['ctrl', 'v'] })}
          className="lx-btn-ghost text-xs px-3 py-1.5 rounded border">
          Ctrl+V
        </button>
        <button onClick={() => doAction('keyboard_hotkey', { keys: ['alt', 'tab'] })}
          className="lx-btn-ghost text-xs px-3 py-1.5 rounded border">
          Alt+Tab
        </button>
      </div>

      {result && (
        <pre className="text-xs bg-gray-50 dark:bg-gray-800 rounded p-2 overflow-x-auto max-h-[120px]">
          {result}
        </pre>
      )}
    </div>
  )
}

function ClipboardTab() {
  const [content, setContent] = useState('')
  const [result, setResult] = useState<string>('')

  const readClipboard = async () => {
    try {
      const data = await postAction('clipboard_read')
      setResult(JSON.stringify(data, null, 2))
      if (data.text) setContent(data.text as string)
    } catch (e) {
      setResult(String(e))
    }
  }

  const writeClipboard = async () => {
    try {
      const data = await postAction('clipboard_set', { text: content })
      setResult(JSON.stringify(data, null, 2))
    } catch (e) {
      setResult(String(e))
    }
  }

  return (
    <div className="space-y-3">
      <div className="flex gap-2">
        <button onClick={readClipboard} className="lx-btn-ghost text-xs px-3 py-1.5 rounded border">
          <Clipboard className="w-3 h-3 mr-1" />
          {'\u8bfb\u53d6\u526a\u8d34\u677f'}
        </button>
        <button onClick={writeClipboard} className="lx-btn-ghost text-xs px-3 py-1.5 rounded border">
          <Copy className="w-3 h-3 mr-1" />
          {'\u5199\u5165\u526a\u8d34\u677f'}
        </button>
      </div>

      <textarea
        value={content}
        onChange={e => setContent(e.target.value)}
        placeholder={'\u526a\u8d34\u677f\u5185\u5bb9...'}
        rows={4}
        className="w-full px-2 py-1.5 text-xs border rounded bg-transparent resize-none"
      />

      {result && (
        <pre className="text-xs bg-gray-50 dark:bg-gray-800 rounded p-2 overflow-x-auto max-h-[120px]">
          {result}
        </pre>
      )}
    </div>
  )
}

function OcrTab() {
  const [screenshot, setScreenshot] = useState<string | null>(null)
  const [ocrText, setOcrText] = useState('')
  const [loading, setLoading] = useState(false)

  const doOcr = async () => {
    setLoading(true)
    setOcrText('')
    try {
      const ss = await postAction('screenshot_base64')
      if (ss.image_base64) {
        setScreenshot(`data:image/png;base64,${ss.image_base64}`)
      }
      const data = await postAction('screenshot_ocr')
      setOcrText((data.text as string) || '(\u672a\u8bc6\u522b\u5230\u6587\u5b57)')
    } catch (e) {
      setOcrText(`\u9519\u8bef: ${e}`)
    }
    setLoading(false)
  }

  return (
    <div className="space-y-3">
      <button onClick={doOcr} disabled={loading}
        className="lx-btn-ghost text-xs px-3 py-1.5 rounded border">
        {loading ? (
          <><Loader2 className="w-3 h-3 mr-1 animate-spin" /> {'\u8bc6\u522b\u4e2d...'}</>
        ) : (
          <><Scan className="w-3 h-3 mr-1" /> {'\u622a\u56fe\u5e76\u8bc6\u522b\u6587\u5b57'}</>
        )}
      </button>

      {screenshot && (
        <div className="border rounded overflow-hidden">
          <img src={screenshot} alt="ocr source" className="w-full h-auto max-h-[200px] object-contain" />
        </div>
      )}

      {ocrText && (
        <div className="bg-gray-50 dark:bg-gray-800 rounded p-2">
          <div className="text-xs font-medium text-gray-400 mb-1">{'\u8bc6\u522b\u7ed3\u679c:'}</div>
          <pre className="text-xs whitespace-pre-wrap">{ocrText}</pre>
        </div>
      )}
    </div>
  )
}

// ============================================================
// Main DesktopControl Component
// ============================================================

interface DesktopControlProps {
  open: boolean
  onClose: () => void
}

export function DesktopControl({ open, onClose }: DesktopControlProps) {
  const [activeTab, setActiveTab] = useState<TabId>('screen')
  const panelRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    const handler = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [open, onClose])

  if (!open) return null

  const ActiveComponent = () => {
    switch (activeTab) {
      case 'screen': return <ScreenTab />
      case 'windows': return <WindowsTab />
      case 'processes': return <ProcessesTab />
      case 'mouse': return <MouseTab />
      case 'keyboard': return <KeyboardTab />
      case 'clipboard': return <ClipboardTab />
      case 'ocr': return <OcrTab />
      default: return null
    }
  }

  return (
    <div className="fixed inset-0 z-[100] flex items-start justify-center pt-12">
      <div className="absolute inset-0 bg-black/20 dark:bg-black/40" onClick={onClose} />
      <div
        ref={panelRef}
        className="relative w-[560px] max-h-[80vh] bg-white dark:bg-gray-900 rounded-xl shadow-2xl border border-gray-200 dark:border-gray-700 flex flex-col overflow-hidden animate-fade-in-up"
      >
        <div className="flex items-center justify-between px-4 py-3 border-b border-gray-200 dark:border-gray-700">
          <div className="flex items-center gap-2">
            <Monitor className="w-4 h-4 text-[#5d63f0]" />
            <span className="text-sm font-semibold">{'\u684c\u9762\u63a7\u5236'}</span>
          </div>
          <button onClick={onClose} className="p-1 hover:bg-gray-100 dark:hover:bg-gray-800 rounded">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="flex border-b border-gray-200 dark:border-gray-700 overflow-x-auto px-2">
          {TABS.map(tab => {
            const Icon = tab.icon
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={cn(
                  'flex items-center gap-1.5 px-3 py-2 text-xs border-b-2 transition-colors whitespace-nowrap',
                  activeTab === tab.id
                    ? 'border-[#5d63f0] text-[#5d63f0] font-medium'
                    : 'border-transparent text-gray-500 hover:text-gray-700 dark:hover:text-gray-300'
                )}
              >
                <Icon className="w-3.5 h-3.5" />
                {tab.label}
              </button>
            )
          })}
        </div>

        <div className="flex-1 overflow-y-auto p-4">
          <ActiveComponent />
        </div>
      </div>
    </div>
  )
}


export default DesktopControl
