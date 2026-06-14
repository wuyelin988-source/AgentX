import { useEffect, useRef } from 'react'
import { Keyboard, X } from 'lucide-react'

interface ShortcutsCheatsheetProps {
  open: boolean
  onClose: () => void
}

const SHORTCUT_GROUPS = [
  {
    title: '对话',
    items: [
      { keys: ['Ctrl', 'N'], desc: '新建对话' },
      { keys: ['Ctrl', 'Shift', 'K'], desc: '打开命令面板' },
      { keys: ['Ctrl', '/'], desc: '打开快捷键速查表' },
    ],
  },
  {
    title: '导航',
    items: [
      { keys: ['Ctrl', 'B'], desc: '切换产物面板' },
      { keys: ['Ctrl', 'Shift', '['], desc: '上一个对话' },
      { keys: ['Ctrl', 'Shift', ']'], desc: '下一个对话' },
    ],
  },
  {
    title: '输入',
    items: [
      { keys: ['Enter'], desc: '发送消息' },
      { keys: ['Shift', 'Enter'], desc: '换行' },
      { keys: ['Ctrl', 'Backspace'], desc: '删除前一个词' },
    ],
  },
  {
    title: '工具',
    items: [
      { keys: ['Ctrl', 'Shift', 'T'], desc: '打开工具箱' },
      { keys: ['Ctrl', 'Shift', 'D'], desc: '桌面控制面板' },
      { keys: ['Ctrl', 'Shift', 'M'], desc: '切换模式' },
    ],
  },
  {
    title: '通用',
    items: [
      { keys: ['Ctrl', 'Shift', 'E'], desc: '导出当前对话' },
      { keys: ['Ctrl', 'Shift', 'K'], desc: '命令面板' },
    ],
  },
]

function ShortcutKey({ keys }: { keys: string[] }) {
  return (
    <div className="flex items-center gap-1">
      {keys.map((key, i) => (
        <span key={i} className="flex items-center gap-1">
          <kbd className="inline-flex items-center justify-center min-w-[24px] h-6 px-1.5 text-[11px] font-mono font-medium bg-gray-100 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-md text-gray-600 dark:text-gray-300 shadow-sm">
            {key}
          </kbd>
          {i < keys.length - 1 && <span className="text-gray-300 dark:text-gray-600 text-xs">+</span>}
        </span>
      ))}
    </div>
  )
}

export function ShortcutsCheatsheet({ open, onClose }: ShortcutsCheatsheetProps) {
  const panelRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault()
        onClose()
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [open, onClose])

  if (!open) return null

  return (
    <div className="fixed inset-0 z-[70] flex items-center justify-center" onClick={onClose}>
      <div className="absolute inset-0 bg-black/40" />
      <div
        ref={panelRef}
        className="relative w-[480px] max-h-[80vh] bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-700 rounded-2xl shadow-2xl overflow-hidden animate-fade-in-scale"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between px-5 py-4 border-b border-gray-100 dark:border-gray-800">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-orange-50 dark:bg-orange-900/20 flex items-center justify-center">
              <Keyboard className="w-4 h-4 text-orange-400" />
            </div>
            <div>
              <h2 className="text-sm font-semibold text-gray-900 dark:text-gray-100">快捷键</h2>
              <p className="text-xs text-gray-400 dark:text-gray-500">所有可用快捷键一览</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
            aria-label="关闭快捷键面板"
            title="关闭"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="overflow-y-auto max-h-[calc(80vh-64px)] p-5">
          <div className="space-y-6">
            {SHORTCUT_GROUPS.map((group) => (
              <div key={group.title}>
                <h3 className="text-xs font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-wider mb-3">
                  {group.title}
                </h3>
                <div className="space-y-1.5">
                  {group.items.map((item, i) => (
                    <div
                      key={i}
                      className="flex items-center justify-between px-3 py-2 rounded-lg hover:bg-gray-50 dark:hover:bg-gray-800/50 transition-colors"
                    >
                      <span className="text-sm text-gray-700 dark:text-gray-300">{item.desc}</span>
                      <ShortcutKey keys={item.keys} />
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>

          <div className="mt-6 pt-4 border-t border-gray-100 dark:border-gray-800">
            <p className="text-xs text-gray-400 dark:text-gray-500 text-center">
              部分快捷键可在系统设置中自定义
            </p>
          </div>
        </div>
      </div>
    </div>
  )
}


export default ShortcutsCheatsheet
