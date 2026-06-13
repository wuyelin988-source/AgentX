import { useCallback, useEffect, useState } from 'react'
import { ChevronDown, ChevronRight, Folder, FileText, ExternalLink } from 'lucide-react'
import { cn } from '@/lib/utils'
import { useSettingsStore, useTaskPanelStore } from '@/stores'

interface DirEntry {
  name: string
  path: string
  isDirectory: boolean
}

interface TreeNodeProps {
  entry: DirEntry
  depth: number
}

function TreeNode({ entry, depth }: TreeNodeProps) {
  const [open, setOpen] = useState(depth === 0)
  const [children, setChildren] = useState<DirEntry[] | null>(null)
  const [loading, setLoading] = useState(false)

  const loadChildren = useCallback(async () => {
    if (!entry.isDirectory || children !== null) return
    setLoading(true)
    try {
      const items = await window.electronAPI.fs.listDir(entry.path)
      setChildren(
        items.sort((a, b) => {
          if (a.isDirectory !== b.isDirectory) return a.isDirectory ? -1 : 1
          return a.name.localeCompare(b.name)
        })
      )
    } catch {
      setChildren([])
    } finally {
      setLoading(false)
    }
  }, [entry.path, entry.isDirectory, children])

  useEffect(() => {
    if (entry.isDirectory && depth === 0) loadChildren()
  }, [entry.isDirectory, depth, loadChildren])

  const toggle = async () => {
    if (!entry.isDirectory) return
    if (!open) await loadChildren()
    setOpen(!open)
  }

  return (
    <div className={depth > 0 ? 'pl-3.5' : undefined}>
      <div
        className={cn(
          'flex items-center gap-1 py-1.5 pr-2 pl-2 rounded-lg hover:bg-gray-50 dark:hover:bg-gray-800/60 group',
          !entry.isDirectory && 'cursor-default'
        )}
      >
        {entry.isDirectory ? (
          <button type="button" onClick={toggle} className="p-0.5 text-gray-400 shrink-0" aria-label={open ? '收起' : '展开'}>
            {loading ? (
              <span className="w-3.5 h-3.5 block animate-pulse bg-gray-200 rounded" />
            ) : open ? (
              <ChevronDown className="w-3.5 h-3.5" />
            ) : (
              <ChevronRight className="w-3.5 h-3.5" />
            )}
          </button>
        ) : (
          <span className="w-4 shrink-0" />
        )}
        {entry.isDirectory ? (
          <Folder className="w-4 h-4 text-amber-500 shrink-0" />
        ) : (
          <FileText className="w-4 h-4 text-gray-400 shrink-0" />
        )}
        <span className="flex-1 text-xs text-gray-700 dark:text-gray-300 truncate">{entry.name}</span>
        <button
          type="button"
          onClick={() => window.electronAPI?.app.openPath(entry.path)}
          className="p-1 opacity-0 group-hover:opacity-100 text-gray-400 hover:text-gray-600 transition-opacity shrink-0"
          title="在资源管理器中打开"
          aria-label="打开"
        >
          <ExternalLink className="w-3 h-3" />
        </button>
      </div>
      {entry.isDirectory && open && children && (
        <div>
          {children.map((child) => (
            <TreeNode key={child.path} entry={child} depth={depth + 1} />
          ))}
        </div>
      )}
    </div>
  )
}

export function TaskFileTree() {
  const [root, setRoot] = useState<DirEntry[]>([])
  const [error, setError] = useState<string | null>(null)
  const workDir = useSettingsStore((s) => s.workDir)
  const artifacts = useTaskPanelStore((s) => s.artifacts)

  useEffect(() => {
    let cancelled = false
    ;(async () => {
      try {
        if (!window.electronAPI?.fs) {
          if (!cancelled) setError('浏览器模式暂不支持读取本机任务文件，请使用 Agent X 桌面窗口。')
          return
        }
        const currentWorkDir = workDir || await window.electronAPI?.app?.getWorkDir?.() || 'E:\\AgentX\\workspace'
        const items = await window.electronAPI.fs.listDir(currentWorkDir)
        if (!cancelled) {
          setRoot(
            items.sort((a, b) => {
              if (a.isDirectory !== b.isDirectory) return a.isDirectory ? -1 : 1
              return a.name.localeCompare(b.name)
            })
          )
          setError(null)
        }
      } catch (e) {
        if (!cancelled) setError(e instanceof Error ? e.message : '无法读取工作区')
      }
    })()
    return () => { cancelled = true }
  }, [workDir, artifacts.length])

  if (error) {
    return <p className="text-xs text-gray-400 text-center py-8">{error}</p>
  }

  if (root.length === 0) {
    return <p className="text-xs text-gray-400 text-center py-12">暂无文件</p>
  }

  return (
    <div className="py-2">
      <div className="mb-2 rounded-lg bg-[#f6f6f7] px-3 py-2 text-[11px] text-[#697386] dark:bg-white/5 dark:text-white/45">
        任务文件目录：<span className="break-all">{workDir || 'E:\\AgentX\\workspace'}</span>
      </div>
      {root.map((entry) => (
        <TreeNode key={entry.path} entry={entry} depth={0} />
      ))}
    </div>
  )
}
