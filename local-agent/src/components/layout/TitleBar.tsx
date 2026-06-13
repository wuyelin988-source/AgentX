import { Minus, Square, X, Maximize2 } from 'lucide-react'
import { useEffect, useState } from 'react'

// 浏览器模式下不渲染自定义标题栏（使用原生浏览器窗口）
const isElectron = typeof window !== 'undefined' && !!window.electronAPI

export function TitleBar() {
  if (!isElectron) return null
  const [maximized, setMaximized] = useState(false)

  useEffect(() => {
    window.electronAPI?.window.isMaximized().then(setMaximized)
  }, [])

  return (
    <div className="drag-region absolute top-0 left-0 right-0 z-50 flex items-center h-9 justify-end">
      <button
        type="button"
        title="最小化"
        aria-label="最小化窗口"
        onClick={() => window.electronAPI?.window.minimize()}
        className="no-drag h-9 w-12 flex items-center justify-center hover:bg-black/5 dark:hover:bg-white/10 text-gray-400 dark:text-gray-500 transition-colors"
      >
        <Minus className="w-3.5 h-3.5" aria-hidden />
      </button>
      <button
        type="button"
        title="最大化或还原窗口"
        aria-label="最大化或还原窗口"
        onClick={async () => {
          await window.electronAPI?.window.maximize()
          const isMax = await window.electronAPI?.window?.isMaximized?.()
          if (isMax !== undefined) setMaximized(isMax)
        }}
        className="no-drag h-9 w-12 flex items-center justify-center hover:bg-black/5 dark:hover:bg-white/10 text-gray-400 dark:text-gray-500 transition-colors"
      >
        {maximized ? <Maximize2 className="w-3 h-3" aria-hidden /> : <Square className="w-3 h-3" aria-hidden />}
      </button>
      <button
        type="button"
        title="关闭"
        aria-label="关闭窗口"
        onClick={() => window.electronAPI?.window.close()}
        className="no-drag h-9 w-12 flex items-center justify-center hover:bg-red-500 hover:text-white text-gray-400 dark:text-gray-500 transition-colors"
      >
        <X className="w-3.5 h-3.5" aria-hidden />
      </button>
    </div>
  )
}
