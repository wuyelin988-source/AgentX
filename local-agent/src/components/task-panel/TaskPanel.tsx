import { useEffect, useState } from 'react'
import {
  ChevronLeft,
  ChevronRight,
  Circle,
  Expand,
  Monitor,
  X,
} from 'lucide-react'
import { ArtifactList } from './ArtifactList'
import { PreviewArea } from './PreviewArea'
import { TaskFileTree } from './TaskFileTree'
import { useTaskPanelStore } from '@/stores'
import { cn } from '@/lib/utils'

type TabId = 'files' | 'artifacts'

export function TaskPanel({
  initialTab = 'artifacts',
  onClose,
}: {
  initialTab?: TabId | null
  onClose?: () => void
}) {
  const [tab, setTab] = useState<TabId>(initialTab || 'artifacts')
  const steps = useTaskPanelStore((s) => s.steps)
  const artifacts = useTaskPanelStore((s) => s.artifacts)
  const previewFile = useTaskPanelStore((s) => s.previewFile)
  const setPreview = useTaskPanelStore((s) => s.setPreview)
  const executableSteps = steps.filter(isExecutableStep)

  const activePreview = previewFile || artifacts[artifacts.length - 1] || null
  const webArtifacts = artifacts.filter((artifact) => artifact.type === 'web')
  const isWebSearch = webArtifacts.length > 0 && artifacts.every((artifact) => artifact.type === 'web')
  const livePreview = getLivePreview(executableSteps)
  const latestExecutableStep = executableSteps[executableSteps.length - 1] || null
  const subtitle = isWebSearch ? `网页搜索 (${webArtifacts.length}条)` : tab === 'files' ? '任务文件' : activePreview ? (activePreview.name || '写出最终产物') : '任务产物'

  useEffect(() => {
    if (initialTab) setTab(initialTab)
  }, [initialTab])

  return (
    <aside className="lx-task-panel flex h-full flex-col overflow-hidden rounded-[22px] border border-[#e6e8ef] bg-white shadow-xl dark:border-white/10 dark:bg-gray-950">
      <div className="flex shrink-0 items-center gap-3 border-b border-[#edf0f4] px-5 py-4 dark:border-white/10">
        <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-white text-[#111827] ring-1 ring-[#edf0f4] dark:bg-white/10 dark:text-white dark:ring-white/10">
          <Monitor className="h-7 w-7" />
        </div>
        <div className="min-w-0 flex-1">
          <h3 className="truncate text-[20px] font-bold leading-tight text-[#111827] dark:text-white">我的电脑</h3>
          <p className="mt-0.5 truncate text-[14px] text-[#697386] dark:text-white/50">{subtitle}</p>
        </div>
        {tab === 'artifacts' && (
          <button
            type="button"
            className="rounded-lg p-1.5 text-[#697386] transition hover:bg-[#f3f3f5] hover:text-[#111827] dark:text-white/55 dark:hover:bg-white/10"
            title="展开预览"
            aria-label="展开预览"
          >
            <Expand className="h-4 w-4" />
          </button>
        )}
        <button
          type="button"
          onClick={onClose}
          className="rounded-lg p-1.5 text-[#697386] transition hover:bg-[#f3f3f5] hover:text-[#111827] dark:text-white/55 dark:hover:bg-white/10"
          title="关闭"
          aria-label="关闭面板"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto bg-white px-3 py-3 dark:bg-gray-950">
        {tab === 'files' ? (
          <div className="rounded-xl bg-white dark:bg-gray-950">
            <TaskFileTree />
          </div>
        ) : isWebSearch ? (
          <WebSearchList items={webArtifacts} latestStep={latestExecutableStep} />
        ) : activePreview || livePreview ? (
          <div className="space-y-3">
            <div className="overflow-hidden rounded-lg bg-[#061b2b] shadow-lg ring-1 ring-black/5">
              <div className="border-b border-white/5 px-4 py-2 text-center text-[12px] text-sky-200/70">
                {activePreview
                  ? (activePreview.name || activePreview.path?.split(/[/\\]/).pop() || 'main.py')
                  : livePreview?.filename || 'main.py'} — agent-x-workspace
              </div>
              <div className="max-h-[430px] overflow-auto">
                {activePreview ? (
                  <PreviewArea file={activePreview} />
                ) : livePreview ? (
                  <LiveCodePreview preview={livePreview} />
                ) : null}
              </div>
              <div className="border-t border-white/5 bg-[#0d2a3e]">
                <div className="px-4 py-2 text-[13px] font-medium text-white">Output</div>
                <div className="max-h-[160px] overflow-auto px-4 pb-3 font-mono text-[12px] leading-6 text-slate-100">
                  {executableSteps.length > 0 ? executableSteps.slice(-3).map((step) => (
                    <p key={step.stepId}>{formatStepOutput(step)}</p>
                  )) : (
                    <p>产物已生成，可在此预览。</p>
                  )}
                </div>
              </div>
              <div className="flex items-center gap-2 bg-[#0d2a3e] px-3 pb-3 text-[12px] text-slate-300">
                <Circle className={cn(
                  'h-2 w-2',
                  latestExecutableStep?.status === 'running'
                    ? 'fill-amber-300 text-amber-300'
                    : latestExecutableStep?.status === 'failed'
                      ? 'fill-red-400 text-red-400'
                      : 'fill-lime-400 text-lime-400'
                )} />
                <span className="truncate">
                  {latestExecutableStep
                    ? formatStatusLine(latestExecutableStep)
                    : subtitle}
                </span>
              </div>
            </div>
            {artifacts.length > 0 && (
              <div>
                <h4 className="mb-1.5 px-2 text-[11px] font-medium text-[#8a8a8a] dark:text-white/45">产物</h4>
                <ArtifactList artifacts={artifacts} onPreview={setPreview} />
              </div>
            )}
          </div>
        ) : (
          <div className="flex h-full items-center justify-center">
            <p className="text-sm text-[#9aa3b2] dark:text-white/35">暂无产物</p>
          </div>
        )}
      </div>

      <div className="flex shrink-0 items-center gap-3 border-t border-[#edf0f4] px-5 py-3 text-[12px] text-[#8a8a8a] dark:border-white/10 dark:text-white/45">
        <button type="button" title="上一项" aria-label="上一项" className="rounded p-1 hover:bg-[#f3f3f5] dark:hover:bg-white/10">
          <ChevronLeft className="h-4 w-4" />
        </button>
        <div className="flex flex-1 items-center gap-3">
          <span className="h-[6px] flex-1 rounded-full bg-[#d1d5db]" />
          <span className="h-[6px] flex-1 rounded-full bg-[#d1d5db]" />
          <span className="h-5 w-5 rounded-full bg-white shadow-[0_0_0_4px_rgba(0,0,0,0.25)] ring-2 ring-[#6b7280]" />
        </div>
        <span className="font-semibold text-[#111827] dark:text-white">{tab === 'files' ? '1 / 1' : `${Math.max(1, artifacts.length)} / ${Math.max(1, artifacts.length)}`}</span>
        <button type="button" title="下一项" aria-label="下一项" className="rounded p-1 text-[#d1d5db] hover:bg-[#f3f3f5] dark:hover:bg-white/10">
          <ChevronRight className="h-4 w-4" />
        </button>
        <div className="flex items-center gap-1">
          <span className="h-1.5 w-1.5 rounded-full bg-[#9ca3af]" />
          <span>实时</span>
        </div>
      </div>

    </aside>
  )
}

function WebSearchList({ items, latestStep }: { items: Artifact[]; latestStep: TaskStep | null }) {
  return (
    <div className="space-y-2 px-1 py-1">
      {latestStep && (
        <div className="mb-3 overflow-hidden rounded-xl bg-[#061b2b] text-slate-100 shadow-sm">
          <div className="flex items-center gap-2 border-b border-white/10 px-3 py-2 text-[12px] text-sky-100/80">
            <Circle className={cn(
              'h-2 w-2',
              latestStep.status === 'running'
                ? 'fill-amber-300 text-amber-300'
                : latestStep.status === 'failed'
                  ? 'fill-red-400 text-red-400'
                  : 'fill-lime-400 text-lime-400'
            )} />
            <span className="truncate">{formatStatusLine(latestStep)}</span>
          </div>
          <pre className="max-h-28 overflow-auto whitespace-pre-wrap px-3 py-2 font-mono text-[12px] leading-5 text-slate-200">
            {formatStepOutput(latestStep)}
          </pre>
        </div>
      )}
      {items.map((item, index) => (
        <button
          key={`${item.path}-${index}`}
          type="button"
          onClick={() => item.url && window.electronAPI?.app.openExternal(item.url)}
          className="flex w-full gap-3 rounded-xl px-3 py-3 text-left transition hover:bg-[#f8f8f9] dark:hover:bg-white/8"
        >
          <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-[#f3f3f5] text-[12px] font-semibold text-[#697386] dark:bg-white/10 dark:text-white/65">
            {index + 1}
          </span>
          <span className="min-w-0 flex-1">
            <span className="line-clamp-2 text-[13px] font-medium leading-5 text-[#111827] dark:text-white">
              {item.name}
            </span>
            {item.preview && (
              <span className="mt-1 line-clamp-2 text-[12px] leading-5 text-[#697386] dark:text-white/55">
                {item.preview}
              </span>
            )}
            {item.url && (
              <span className="mt-1 block truncate text-[11px] text-[#8a8a8a] dark:text-white/40">
                {item.url}
              </span>
            )}
          </span>
        </button>
      ))}
    </div>
  )
}

interface LivePreview {
  filename: string
  code: string
}

function isExecutableStep(step: TaskStep): boolean {
  if (step.type === 'code_exec') return true
  if (step.type !== 'tool_call') return false
  if (!step.panelRelevant && !['python_exec', 'powershell_exec', 'search_web', 'write_file', 'read_file', 'list_files'].includes(step.tool || '')) {
    return false
  }
  return Boolean(step.tool || step.tool_result || step.content)
}

function getLivePreview(steps: TaskStep[]): LivePreview | null {
  const candidates = [...steps].reverse()
  for (const step of candidates) {
    const source = stringifyStepPayload(step)
    if (!source.trim()) continue

    const fenced = source.match(/```([\w-]+)?\s*([\s\S]*?)```/)
    if (fenced?.[2]?.trim()) {
      return {
        filename: languageToFilename(fenced[1] || 'txt'),
        code: fenced[2].trim(),
      }
    }

    if (looksLikeCode(source)) {
      return {
        filename: inferFilename(source),
        code: source.trim(),
      }
    }
  }

  return null
}

function stringifyStepPayload(step: TaskStep): string {
  if (step.tool === 'powershell_exec' || step.tool === 'python_exec') {
    const commandMatch = step.content?.match(/"(command|code)"\s*:\s*"([\s\S]*)"\s*}/)
    if (commandMatch?.[2]) {
      try {
        return JSON.parse(`"${commandMatch[2]}"`)
      } catch {
        return commandMatch[2]
      }
    }
  }
  const result = step.tool_result
  if (typeof result === 'string') return result
  if (result && typeof result === 'object') return JSON.stringify(result, null, 2)
  return step.content || step.detail || step.title || ''
}

function looksLikeCode(value: string): boolean {
  return /(?:^|\n)\s*(import |from |def |class |const |let |var |function |with open\(|print\(|Get-|Set-|Restart-|Start-|Stop-|\{|\[)/.test(value)
}

function inferFilename(value: string): string {
  if (/^\s*[\[{]/.test(value)) return 'result.json'
  if (/\b(Get-|Set-|Restart-|Start-|Stop-)\b/.test(value)) return 'command.ps1'
  if (/\b(import|from|def|with open|print)\b/.test(value)) return 'main.py'
  if (/\b(const|let|function|=>)\b/.test(value)) return 'script.js'
  return 'output.txt'
}

function languageToFilename(language: string): string {
  const lang = language.toLowerCase()
  if (lang.includes('python') || lang === 'py') return 'main.py'
  if (lang.includes('json')) return 'result.json'
  if (lang.includes('javascript') || lang === 'js') return 'script.js'
  if (lang.includes('typescript') || lang === 'ts') return 'script.ts'
  if (lang.includes('powershell') || lang === 'ps1') return 'command.ps1'
  if (lang.includes('html')) return 'index.html'
  if (lang.includes('css')) return 'style.css'
  return `output.${lang || 'txt'}`
}

function formatStepOutput(step: TaskStep): string {
  const value = stringifyStepPayload(step)
  const title = step.title || step.type || step.status
  if (!value || value === title) return title
  return value.replace(/\s+/g, ' ').slice(0, 120)
}

function formatStatusLine(step: TaskStep): string {
  const title = step.title || step.content || step.tool || '任务产物'
  const status = step.status === 'running'
    ? '运行中'
    : step.status === 'failed'
      ? '执行失败'
      : '已完成'
  return `${title} · ${status}`
}

function LiveCodePreview({ preview }: { preview: LivePreview }) {
  const lines = preview.code.split('\n')
  return (
    <pre className="m-0 min-h-[320px] overflow-auto bg-[#061b2b] px-4 py-4 font-mono text-[12px] leading-6 text-slate-100">
      {lines.map((line, index) => (
        <div key={`${index}-${line}`} className="grid grid-cols-[34px_1fr] gap-3">
          <span className="select-none text-right text-sky-200/45">{index + 1}</span>
          <code className="whitespace-pre-wrap break-words">{line || ' '}</code>
        </div>
      ))}
    </pre>
  )
}
