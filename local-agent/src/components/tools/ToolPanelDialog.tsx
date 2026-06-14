import { useState, useEffect } from 'react'
import { cn } from '@/lib/utils'
import {
  Activity, Image, Mic, Search, Package, Terminal, MessageSquare, X
} from 'lucide-react'
import { SystemMonitorPanel } from './SystemMonitor'
import { ImagePanel } from './ImagePanel'
import { STTPanel } from './STTPanel'
import { SearchPanel } from './SearchPanel'
import { PipPanel } from './PipPanel'
import { NodeExecPanel } from './NodeExecPanel'
import { WPSCollabPanel } from './WPSCollabPanel'

type ToolTab = 'system' | 'image' | 'stt' | 'search' | 'pip' | 'node' | 'wps'

interface TabDef {
  id: ToolTab
  label: string
  icon: typeof Activity
}

const TABS: TabDef[] = [
  { id: 'system', label: '系统监控', icon: Activity },
  { id: 'image', label: '图片', icon: Image },
  { id: 'stt', label: '语音转文字', icon: Mic },
  { id: 'search', label: '搜索', icon: Search },
  { id: 'pip', label: '依赖管理', icon: Package },
  { id: 'node', label: 'Node.js', icon: Terminal },
  { id: 'wps', label: 'WPS 协作', icon: MessageSquare },
]

interface ToolPanelDialogProps {
  open: boolean
  onClose: () => void
  initialTab?: ToolTab
}

export function ToolPanelDialog({ open, onClose, initialTab }: ToolPanelDialogProps) {
  const [activeTab, setActiveTab] = useState<ToolTab>(initialTab || 'system')

  useEffect(() => {
    if (initialTab) setActiveTab(initialTab)
  }, [initialTab])

  useEffect(() => {
    if (!open) return
    const handler = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [open, onClose])

  if (!open) return null

  const ActivePanel = () => {
    switch (activeTab) {
      case 'system': return <SystemMonitorPanel />
      case 'image': return <ImagePanel />
      case 'stt': return <STTPanel />
      case 'search': return <SearchPanel />
      case 'pip': return <PipPanel />
      case 'node': return <NodeExecPanel />
      case 'wps': return <WPSCollabPanel />
      default: return null
    }
  }

  return (
    <div className="fixed inset-0 z-[100] flex items-start justify-center pt-12">
      <div className="absolute inset-0 bg-black/20 dark:bg-black/40" onClick={onClose} />
      <div className="relative w-[620px] max-h-[80vh] bg-white dark:bg-gray-900 rounded-xl shadow-2xl border border-gray-200 dark:border-gray-700 flex flex-col overflow-hidden animate-fade-in-up">
        {/* Header */}
        <div className="flex items-center justify-between px-4 py-3 border-b border-gray-200 dark:border-gray-700">
          <div className="flex items-center gap-2">
            <Activity className="w-4 h-4 text-[#5d63f0]" />
            <span className="text-sm font-semibold">工具箱</span>
          </div>
          <button onClick={onClose} className="p-1 hover:bg-gray-100 dark:hover:bg-gray-800 rounded">
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Tabs */}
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

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-4">
          <ActivePanel />
        </div>
      </div>
    </div>
  )
}


export default ToolPanelDialog
