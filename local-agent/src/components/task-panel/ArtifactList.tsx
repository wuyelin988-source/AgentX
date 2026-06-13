import {
  FileText, FileSpreadsheet, FileImage, FileCode, Film,
  Eye, ExternalLink,
} from 'lucide-react'
import { cn, formatFileSize } from '@/lib/utils'

interface ArtifactListProps {
  artifacts: Artifact[]
  compact?: boolean
  onPreview?: (file: Artifact) => void
}

const TYPE_ICONS: Record<string, any> = {
  docx: FileText, doc: FileText, pdf: FileText,
  xlsx: FileSpreadsheet, xls: FileSpreadsheet, csv: FileSpreadsheet,
  png: FileImage, jpg: FileImage, jpeg: FileImage, gif: FileImage, webp: FileImage, svg: FileImage,
  mp4: Film, webm: Film, mov: Film, mkv: Film,
  py: FileCode, js: FileCode, ts: FileCode, html: FileCode, css: FileCode, json: FileCode,
  md: FileText, txt: FileText,
}

const TYPE_COLORS: Record<string, string> = {
  docx: 'bg-blue-50 text-blue-500 dark:bg-blue-900/20 dark:text-blue-400',
  doc: 'bg-blue-50 text-blue-500 dark:bg-blue-900/20 dark:text-blue-400',
  pdf: 'bg-red-50 text-red-500 dark:bg-red-900/20 dark:text-red-400',
  xlsx: 'bg-green-50 text-green-500 dark:bg-green-900/20 dark:text-green-400',
  xls: 'bg-green-50 text-green-500 dark:bg-green-900/20 dark:text-green-400',
  csv: 'bg-green-50 text-green-500 dark:bg-green-900/20 dark:text-green-400',
  png: 'bg-purple-50 text-purple-500 dark:bg-purple-900/20 dark:text-purple-400',
  jpg: 'bg-purple-50 text-purple-500 dark:bg-purple-900/20 dark:text-purple-400',
  jpeg: 'bg-purple-50 text-purple-500 dark:bg-purple-900/20 dark:text-purple-400',
  mp4: 'bg-rose-50 text-rose-500 dark:bg-rose-900/20 dark:text-rose-400',
  webm: 'bg-rose-50 text-rose-500 dark:bg-rose-900/20 dark:text-rose-400',
  mov: 'bg-rose-50 text-rose-500 dark:bg-rose-900/20 dark:text-rose-400',
  mkv: 'bg-rose-50 text-rose-500 dark:bg-rose-900/20 dark:text-rose-400',
  py: 'bg-yellow-50 text-yellow-600 dark:bg-yellow-900/20 dark:text-yellow-400',
  html: 'bg-orange-50 text-orange-500 dark:bg-orange-900/20 dark:text-orange-400',
  md: 'bg-gray-50 text-gray-500 dark:bg-gray-900/20 dark:text-gray-400',
}

function getFileType(name: string): string {
  const ext = name.split('.').pop()?.toLowerCase() || ''
  return ext
}

function getFileTypeColor(name: string): string {
  const ext = getFileType(name)
  return TYPE_COLORS[ext] || 'bg-gray-50 text-gray-500 dark:bg-gray-900/20 dark:text-gray-400'
}

export function ArtifactList({ artifacts, compact, onPreview }: ArtifactListProps) {
  if (!artifacts || artifacts.length === 0) return null

  return (
    <div className={cn('space-y-1', !compact && 'mt-2')}>
      {artifacts.map((artifact, i) => {
        const ext = getFileType(artifact.name || artifact.path || 'file')
        const IconComp = TYPE_ICONS[ext] || FileText
        const colorClass = getFileTypeColor(artifact.name || artifact.path || 'file')
        const size = artifact.size ? formatFileSize(typeof artifact.size === 'string' ? parseInt(artifact.size) : artifact.size) : ''

        return (
          <div
            key={artifact.path || i}
            className={cn(
              'group flex items-center gap-2 rounded-lg border border-gray-100 dark:border-gray-800 bg-white dark:bg-gray-900 hover:shadow-sm transition-all duration-200',
              compact ? 'px-2 py-1.5' : 'px-3 py-2',
              'animate-artifact-appear',
            )}
          >
            {/* 图标 */}
            <div className={cn('w-7 h-7 rounded-lg flex items-center justify-center shrink-0', colorClass)}>
              <IconComp className="w-3.5 h-3.5" />
            </div>

            {/* 文件名+大小 */}
            <div className="flex-1 min-w-0">
              <p className={cn('truncate', compact ? 'text-[11px]' : 'text-xs', 'font-medium text-gray-700 dark:text-gray-300')}>
                {artifact.name || artifact.path?.split(/[/\\]/).pop() || `文件${i + 1}`}
              </p>
              {size && !compact && (
                <p className="text-[10px] text-gray-400 dark:text-gray-600">{size}</p>
              )}
            </div>

            {/* 操作按钮 */}
            <div className="flex items-center gap-0.5 opacity-0 group-hover:opacity-100 transition-opacity">
              {onPreview && (
                <button
                  type="button"
                  onClick={() => onPreview(artifact)}
                  className="p-1 rounded text-gray-400 hover:text-blue-500 hover:bg-blue-50 dark:hover:bg-blue-900/20"
                  title="预览"
                  aria-label="预览文件"
                >
                  <Eye className="w-3 h-3" />
                </button>
              )}
              <button
                type="button"
                onClick={() => {
                  if (window.electronAPI?.app?.openPath) {
                    window.electronAPI.app.openPath(artifact.path)
                  } else {
                    const fileUrl = artifact.path.replace(/\\/g, '/')
                    const w = window.open(`file:///${fileUrl}`, '_blank')
                    if (!w || w.closed || typeof w.closed === 'undefined') {
                      navigator.clipboard?.writeText(artifact.path)
                    }
                  }
                }}
                className="p-1 rounded text-gray-400 hover:text-green-500 hover:bg-green-50 dark:hover:bg-green-900/20"
                title="打开文件"
                aria-label="打开文件"
              >
                <ExternalLink className="w-3 h-3" />
              </button>
            </div>
          </div>
        )
      })}
    </div>
  )
}
