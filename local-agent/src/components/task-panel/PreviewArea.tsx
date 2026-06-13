import { useEffect, useState } from 'react'
import { X, Download, ExternalLink, FileCode, FileText, Image, File, Table, Globe, FileSpreadsheet, Film } from 'lucide-react'
import { Markdown } from '@/components/shared/Markdown'
import { CodeBlock } from '@/components/shared/CodeBlock'
import { useTaskPanelStore } from '@/stores'

interface PreviewAreaProps {
  file: Artifact
}

const EXT_LANG: Record<string, string> = {
  py: 'python', js: 'javascript', ts: 'typescript', json: 'json',
  html: 'html', css: 'css', md: 'markdown', csv: 'csv',
  sql: 'sql', sh: 'bash', bat: 'batch', yaml: 'yaml', yml: 'yaml',
  xml: 'xml', java: 'java', c: 'c', cpp: 'cpp', h: 'c',
  go: 'go', rs: 'rust', rb: 'ruby', php: 'php',
}

function FileIcon({ type }: { type: string }) {
  const ext = type.toLowerCase()
  if (['png', 'jpg', 'jpeg', 'gif', 'webp', 'svg', 'bmp', 'ico'].includes(ext)) return <Image className="w-4 h-4" />
  if (['py', 'js', 'ts', 'tsx', 'jsx', 'json', 'html', 'css', 'sql', 'go', 'rs', 'java', 'vue', 'svelte'].includes(ext)) return <FileCode className="w-4 h-4" />
  if (['pdf'].includes(ext)) return <FileText className="w-4 h-4" />
  if (VIDEO_EXTS.includes(ext)) return <Film className="w-4 h-4" />
  if (['xlsx', 'xls'].includes(ext)) return <FileSpreadsheet className="w-4 h-4" />
  if (['csv', 'tsv'].includes(ext)) return <Table className="w-4 h-4" />
  if (['md', 'markdown'].includes(ext)) return <FileText className="w-4 h-4" />
  if (['html', 'htm'].includes(ext)) return <Globe className="w-4 h-4" />
  return <File className="w-4 h-4" />
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes}B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)}KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)}MB`
}

const IMAGE_EXTS = ['png', 'jpg', 'jpeg', 'gif', 'webp', 'svg', 'bmp', 'ico']
const VIDEO_EXTS = ['mp4', 'webm', 'mov', 'mkv']
const TEXT_EXTS = [
  'md', 'txt', 'py', 'json', 'html', 'csv', 'js', 'ts', 'tsx', 'jsx',
  'css', 'sql', 'yaml', 'yml', 'xml', 'sh', 'bat', 'log', 'env',
  'toml', 'ini', 'cfg', 'conf', 'rs', 'go', 'java', 'c', 'cpp', 'h',
  'rb', 'php', 'vue', 'svelte', 'mdx', 'astro', 'tf', 'hcl',
]

export function PreviewArea({ file }: PreviewAreaProps) {
  const setPreview = useTaskPanelStore((s) => s.setPreview)
  const [content, setContent] = useState<string>('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const ext = (file.type || '').toLowerCase()

  useEffect(() => {
    setLoading(true)
    setContent('')
    setError(null)

    // 图片 / 视频：直接用 file:// 协议显示
    if (IMAGE_EXTS.includes(ext) || VIDEO_EXTS.includes(ext)) {
      setContent(`file:///${file.path.replace(/\\/g, '/')}`)
      setLoading(false)
      return
    }

    // 文本类文件：优先 Electron IPC，浏览器模式用 fetch 兜底
    if (TEXT_EXTS.includes(ext)) {
      const electronFs = window.electronAPI?.fs?.readFile
      if (electronFs) {
        electronFs(file.path)
          .then((text: string) => { setContent(text); setLoading(false) })
          .catch((err: string) => { setError(err || '无法读取'); setLoading(false) })
      } else {
        // 浏览器模式：通过 file:// 协议加载，失败则用 fetch
        const fileUrl = `file:///${file.path.replace(/\\/g, '/')}`
        fetch(fileUrl)
          .then(r => r.text())
          .then(text => { setContent(text); setLoading(false) })
          .catch(() => {
            // 最后尝试：后端 API 读取
            const apiBase = (window as any).__backendUrl || 'http://127.0.0.1:18721'
            fetch(`${apiBase}/api/workspace/read?path=${encodeURIComponent(file.path)}`)
              .then(r => r.json())
              .then(data => { setContent(data.content || data.error || ''); setLoading(false) })
              .catch(() => { setError('无法在浏览器模式下读取此文件，请使用桌面版'); setLoading(false) })
          })
      }
      return
    }

    setLoading(false)
  }, [file.path, file.type])

  const isImage = IMAGE_EXTS.includes(ext)
  const isVideo = VIDEO_EXTS.includes(ext)
  const isMarkdown = ['md', 'markdown', 'mdx'].includes(ext)
  const isHTML = ['html', 'htm'].includes(ext)
  const isPDF = ext === 'pdf'
  const isCode = ext in EXT_LANG
  const lang = EXT_LANG[ext] || 'text'
  const fileSize = typeof file.size === 'number' ? formatSize(file.size) : (file.size || '')

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="flex items-center gap-2 px-3 py-2 border-b border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800/50 shrink-0">
        <FileIcon type={ext} />
        <div className="flex-1 min-w-0">
          <span className="text-xs font-medium text-gray-800 dark:text-gray-200 truncate block">{file.name}</span>
          {fileSize && <span className="text-[10px] text-gray-400 dark:text-gray-500">{fileSize}</span>}
        </div>
        <button
          type="button"
          onClick={() => {
            if (window.electronAPI?.app?.openPath) {
              window.electronAPI.app.openPath(file.path)
            } else {
              const fileUrl = file.path.replace(/\\/g, '/')
              const w = window.open(`file:///${fileUrl}`, '_blank')
              if (!w) navigator.clipboard?.writeText(file.path)
            }
          }}
          title="用系统默认程序打开"
          aria-label="用系统默认程序打开文件"
          className="p-1 hover:bg-gray-200 dark:hover:bg-gray-700 rounded text-gray-500 dark:text-gray-400"
        >
          <ExternalLink className="w-3.5 h-3.5" />
        </button>
        <button
          type="button"
          onClick={() => setPreview(null)}
          title="关闭预览"
          aria-label="关闭文件预览"
          className="p-1 hover:bg-gray-200 dark:hover:bg-gray-700 rounded text-gray-500 dark:text-gray-400"
        >
          <X className="w-3.5 h-3.5" />
        </button>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-auto bg-white dark:bg-gray-900">
        {loading ? (
          <div className="flex flex-col gap-2 p-3">
            <div className="animate-pulse h-4 bg-gray-200 dark:bg-gray-700 rounded w-3/4" />
            <div className="animate-pulse h-4 bg-gray-200 dark:bg-gray-700 rounded w-1/2" />
            <div className="animate-pulse h-4 bg-gray-200 dark:bg-gray-700 rounded w-2/3" />
            <div className="animate-pulse h-4 bg-gray-200 dark:bg-gray-700 rounded w-5/6" />
          </div>
        ) : error ? (
          <div className="flex flex-col items-center justify-center h-full text-red-400 gap-2 p-3">
            <FileText className="w-8 h-8 opacity-50" />
            <p className="text-sm">{error}</p>
          </div>
        ) : isImage ? (
          <div className="flex items-center justify-center min-h-full p-3">
            <img
              src={content}
              alt={file.name}
              className="max-w-full max-h-full rounded-lg shadow-sm object-contain"
            />
          </div>
        ) : isVideo ? (
          <div className="flex items-center justify-center min-h-full p-3">
            <video
              src={content}
              controls
              className="max-w-full max-h-full rounded-lg shadow-sm"
            />
          </div>
        ) : isPDF ? (
          <iframe
            src={`file:///${file.path.replace(/\\/g, '/')}`}
            className="w-full h-full border-0"
            title={file.name}
          />
        ) : isHTML ? (
          <iframe
            srcDoc={content}
            className="w-full h-full border-0 bg-white"
            sandbox="allow-scripts"
            title={file.name}
          />
        ) : isMarkdown ? (
          <div className="p-3">
            <div className="prose prose-sm dark:prose-invert max-w-none">
              <Markdown content={content} />
            </div>
          </div>
        ) : isCode ? (
          <div className="p-3">
            <CodeBlock language={lang} code={content} />
          </div>
        ) : content ? (
          <pre className="text-xs text-gray-700 dark:text-gray-300 whitespace-pre-wrap break-words font-mono leading-relaxed bg-gray-50 dark:bg-gray-800 rounded-lg p-3 m-3 border border-gray-200 dark:border-gray-700">
            {content}
          </pre>
        ) : (
          <div className="flex flex-col items-center justify-center h-full text-gray-400 dark:text-gray-500 gap-3">
            <File className="w-10 h-10 opacity-30" />
            <p className="text-sm">暂不支持预览此文件类型</p>
            <button
              type="button"
              onClick={() => {
            if (window.electronAPI?.app?.openPath) {
              window.electronAPI.app.openPath(file.path)
            } else {
              const fileUrl = file.path.replace(/\\/g, '/')
              const w = window.open(`file:///${fileUrl}`, '_blank')
              if (!w) navigator.clipboard?.writeText(file.path)
            }
          }}
              className="flex items-center gap-1.5 px-3 py-1.5 text-xs rounded-lg bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-300 hover:bg-gray-200 dark:hover:bg-gray-700 transition-colors"
            >
              <Download className="w-3 h-3" />
              用系统默认程序打开
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
