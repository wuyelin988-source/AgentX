import { ExternalLink } from 'lucide-react'
import { cn } from '@/lib/utils'

const EXT_ICONS: Record<string, string> = {
  pdf: '📄', docx: '📝', doc: '📝', xlsx: '📊', xls: '📊',
  pptx: '🎬', ppt: '🎬', png: '🖼️', jpg: '🖼️', jpeg: '🖼️',
  csv: '📋', md: '📝', py: '🐍', html: '🌐', json: '📋',
}

interface FileShareCardProps {
  name: string
  path: string
  size?: string
  className?: string
}

export function FileShareCard({ name, path, size, className }: FileShareCardProps) {
  const ext = name.includes('.') ? name.split('.').pop()!.toLowerCase() : 'file'
  const icon = EXT_ICONS[ext] || '📁'

  const openFile = () => {
    if (window.electronAPI?.app?.openPath) {
      window.electronAPI.app.openPath(path)
    } else {
      // 浏览器模式兜底：尝试用 file:// 协议打开，不支持则复制路径
      const fileUrl = path.replace(/\\/g, '/')
      const w = window.open(`file:///${fileUrl}`, '_blank')
      if (!w || w.closed || typeof w.closed === 'undefined') {
        navigator.clipboard?.writeText(path).then(() => {
          alert(`文件路径已复制到剪贴板：\n${path}`)
        }).catch(() => {
          alert(`文件路径：\n${path}`)
        })
      }
    }
  }

  return (
    <button
      type="button"
      onClick={openFile}
      title={`打开 ${name}`}
      aria-label="打开文件"
      className={cn(
        'flex items-center gap-3 p-3 rounded-lg border bg-card w-full text-left',
        'border-border hover:border-primary/30 hover:shadow-sm transition-all group',
        className
      )}
    >
      <span className="w-10 h-10 rounded-lg bg-muted flex items-center justify-center text-lg shrink-0" aria-hidden>
        {icon}
      </span>
      <span className="flex-1 min-w-0 block">
        <span className="text-sm font-medium text-foreground truncate block group-hover:text-primary transition-colors">
          {name}
        </span>
        <span className="text-xs text-muted-foreground mt-0.5 block">
          {size ? `${size} · ` : ''}点击查看
        </span>
      </span>
      <ExternalLink className="w-4 h-4 text-muted-foreground group-hover:text-primary shrink-0" aria-hidden />
    </button>
  )
}

/** 从消息正文解析文件卡片：格式 filecard:name|path|size */
export function parseFileCards(content: string): { text: string; files: { name: string; path: string; size?: string }[] } {
  const files: { name: string; path: string; size?: string }[] = []
  const regex = /\[filecard:([^|\]]+)\|([^|\]]+)(?:\|([^\]]*))?\]/g
  let text = content
  let match
  while ((match = regex.exec(content)) !== null) {
    files.push({ name: match[1], path: match[2], size: match[3] || undefined })
  }
  text = content.replace(regex, '').trim()
  return { text, files }
}

export function formatArtifactsMarkdown(artifacts: Artifact[]): string {
  if (!artifacts.length) return ''
  return '\n\n' + artifacts.map((a) => `[filecard:${a.name}|${a.path}|${a.size}]`).join('\n')
}
