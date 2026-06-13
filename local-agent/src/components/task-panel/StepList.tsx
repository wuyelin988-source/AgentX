import { useState } from 'react'
import {
  Loader2, CheckCircle2, XCircle, Circle,
  ChevronDown, ChevronRight, Clock, Brain,
  Wrench, Search, Terminal, AlertTriangle,
  MessageSquare, Code, FilePlus, FileSearch, Globe,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import { ArtifactList } from './ArtifactList'
import { Markdown } from '@/components/shared/Markdown'

interface StepListProps {
  steps: TaskStep[]
}

// ─── 公共工具 ────────────────────────────────────────────

function formatDuration(ms?: number): string | null {
  if (ms == null || ms <= 0) return null
  return ms < 1000 ? `${ms}ms` : `${(ms / 1000).toFixed(1)}s`
}

function stepContent(step: TaskStep): string {
  return step.content || step.detail || step.title || ''
}

function extractCode(step: TaskStep): string {
  if (step.tool === 'powershell_exec' || step.tool === 'python_exec') {
    const m = step.content?.match(/"(command|code)"\s*:\s*"([\s\S]*)"\s*}/)
    if (m?.[2]) {
      try { return JSON.parse(`"${m[2]}"`) } catch { return m[2] }
    }
  }
  const r = step.tool_result
  if (typeof r === 'string') return r
  if (r && typeof r === 'object') return JSON.stringify(r, null, 2)
  return step.content || step.detail || step.title || ''
}

// ─── 状态图标 ────────────────────────────────────────────

function StepStatusIcon({ status }: { status: TaskStep['status'] }) {
  switch (status) {
    case 'running':   return <Loader2 className="w-4 h-4 text-orange-500 animate-spin" />
    case 'completed': return <CheckCircle2 className="w-4 h-4 text-green-500" />
    case 'failed':    return <XCircle className="w-4 h-4 text-red-500" />
    case 'pending':   return <Circle className="w-4 h-4 text-gray-300 dark:text-gray-600" />
    default:          return null
  }
}

// ─── 气泡容器 ────────────────────────────────────────────

function Bubble({
  children, className, running,
}: {
  children: React.ReactNode
  className?: string
  running?: boolean
}) {
  return (
    <div className={cn('animate-msg-in ml-2', running && 'animate-pulse')}>
      <div className={cn('rounded-2xl rounded-tl-sm border px-4 py-3', className)}>
        {children}
      </div>
    </div>
  )
}

// ─── 思考气泡 ────────────────────────────────────────────

function ThinkingBubble({ step }: { step: TaskStep }) {
  const [expanded, setExpanded] = useState(false)
  const content = stepContent(step)
  const hasDetail = !!content && content !== step.title

  return (
    <Bubble
      running={step.status === 'running'}
      className="bg-purple-50/40 dark:bg-purple-950/15 border-purple-100 dark:border-purple-800/20"
    >
      <button
        type="button"
        onClick={() => hasDetail && setExpanded(!expanded)}
        disabled={!hasDetail}
        className="flex items-center gap-2.5 w-full text-left disabled:cursor-default"
      >
        <span className="w-7 h-7 rounded-lg bg-purple-50 dark:bg-purple-900/20 flex items-center justify-center shrink-0">
          <Brain className="w-4 h-4 text-purple-500" />
        </span>
        <span className="text-xs font-medium text-purple-700 dark:text-purple-300 flex-1 truncate">
          {step.title || '思考'}
        </span>
        <StepStatusIcon status={step.status} />
        {hasDetail && (
          <span className="text-purple-300 dark:text-purple-600">
            {expanded ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
          </span>
        )}
      </button>
      {expanded && hasDetail && (
        <div className="mt-2.5 pt-2.5 border-t border-purple-100 dark:border-purple-800/20">
          <p className="text-xs text-purple-700/80 dark:text-purple-300/70 italic leading-relaxed whitespace-pre-wrap">
            {content}
          </p>
        </div>
      )}
    </Bubble>
  )
}

// ─── 工具调用气泡 ────────────────────────────────────────

function ToolCallBubble({ step }: { step: TaskStep }) {
  const [showArgs, setShowArgs] = useState(false)
  const [showResult, setShowResult] = useState(false)
  const duration = formatDuration(step.duration)
  const hasArgs = !!(step.arguments && Object.keys(step.arguments).length > 0)
  const hasResult = !!step.tool_result
  const hasArtifacts = !!(step.artifacts?.length)

  return (
    <div className="animate-msg-in ml-2">
      <div className={cn(
        'rounded-2xl rounded-tl-sm border overflow-hidden',
        'bg-gray-900 dark:bg-gray-950 border-gray-700 dark:border-gray-800',
        step.status === 'running' && 'ring-1 ring-amber-500/50',
      )}>
        <div className="flex items-center gap-2 px-4 py-2.5 bg-gray-800 dark:bg-gray-900 border-b border-gray-700">
          <Terminal className="w-3.5 h-3.5 text-amber-400 shrink-0" />
          <span className="text-[11px] font-mono text-amber-300/80 truncate">{step.tool || '工具调用'}</span>
          <span className="flex-1" />
          {duration && <span className="text-[10px] text-gray-500">{duration}</span>}
          <StepStatusIcon status={step.status} />
        </div>
        {step.title && (
          <p className="px-4 pt-3 text-xs text-gray-400 leading-relaxed">{step.title}</p>
        )}
        {hasArgs && (
          <div className="px-4 py-2">
            <button
              type="button"
              onClick={() => setShowArgs(!showArgs)}
              className="flex items-center gap-1 text-[10px] text-gray-500 hover:text-gray-300 transition-colors"
            >
              {showArgs ? <ChevronDown className="w-3 h-3" /> : <ChevronRight className="w-3 h-3" />}
              参数 ({Object.keys(step.arguments!).length})
            </button>
            {showArgs && (
              <pre className="mt-1.5 text-[11px] font-mono text-green-300 bg-gray-950 rounded-lg p-2.5 overflow-x-auto whitespace-pre-wrap max-h-48">
                {JSON.stringify(step.arguments, null, 2)}
              </pre>
            )}
          </div>
        )}
        {hasResult && (
          <div className="border-t border-gray-700">
            <button
              type="button"
              onClick={() => setShowResult(!showResult)}
              className="flex items-center gap-1 w-full px-4 py-2 text-[10px] text-gray-500 hover:text-gray-300 transition-colors"
            >
              {showResult ? <ChevronDown className="w-3 h-3" /> : <ChevronRight className="w-3 h-3" />}
              结果
            </button>
            {showResult && (
              <pre className="text-[11px] font-mono text-gray-300 bg-gray-950 px-4 py-3 overflow-x-auto whitespace-pre-wrap max-h-48 border-t border-gray-800">
                {typeof step.tool_result === 'string'
                  ? step.tool_result.slice(0, 2000)
                  : JSON.stringify(step.tool_result, null, 2).slice(0, 2000)}
              </pre>
            )}
          </div>
        )}
        {hasArtifacts && (
          <div className="border-t border-gray-700 px-4 py-3 bg-gray-900/50">
            <ArtifactList artifacts={step.artifacts!} compact />
          </div>
        )}
      </div>
    </div>
  )
}

// ─── 代码执行气泡 ────────────────────────────────────────

function CodeExecBubble({ step }: { step: TaskStep }) {
  const code = extractCode(step)
  const duration = formatDuration(step.duration)
  const hasArtifacts = !!(step.artifacts?.length)

  return (
    <div className="animate-msg-in ml-2">
      <div className={cn(
        'rounded-2xl rounded-tl-sm border overflow-hidden',
        'bg-[#0d1117] dark:bg-[#0a0e14] border-gray-700 dark:border-gray-800',
        step.status === 'running' && 'ring-1 ring-cyan-500/50',
      )}>
        <div className="flex items-center gap-2 px-4 py-2.5 bg-[#161b22] dark:bg-[#11161c] border-b border-gray-700">
          <Terminal className="w-3.5 h-3.5 text-cyan-400" />
          <Code className="w-3.5 h-3.5 text-cyan-400/60" />
          <span className="text-[11px] font-mono text-cyan-300/80">执行代码</span>
          <span className="flex-1" />
          {duration && <span className="text-[10px] text-gray-500">{duration}</span>}
          <StepStatusIcon status={step.status} />
        </div>
        <pre className="px-4 py-3 text-[11px] font-mono text-slate-200 leading-relaxed overflow-x-auto whitespace-pre-wrap max-h-56">
          {code || '（无代码内容）'}
        </pre>
        {hasArtifacts && (
          <div className="border-t border-gray-700 px-4 py-3 bg-gray-900/50">
            <ArtifactList artifacts={step.artifacts!} compact />
          </div>
        )}
      </div>
    </div>
  )
}

// ─── 搜索气泡 ────────────────────────────────────────────

function SearchBubble({ step }: { step: TaskStep }) {
  return (
    <Bubble
      running={step.status === 'running'}
      className="bg-blue-50/30 dark:bg-blue-950/10 border-blue-100 dark:border-blue-800/20"
    >
      <div className="flex items-center gap-2.5">
        <Search className="w-4 h-4 text-blue-500 shrink-0" />
        <span className="text-xs font-medium text-blue-700 dark:text-blue-300">{step.title || '搜索信息'}</span>
        <span className="flex-1" />
        <StepStatusIcon status={step.status} />
      </div>
    </Bubble>
  )
}

// ─── 回复气泡 ────────────────────────────────────────────

function ResponseBubble({ step }: { step: TaskStep }) {
  const [expanded, setExpanded] = useState(false)
  const content = stepContent(step)
  const hasDetail = !!content && content !== step.title
  const hasArtifacts = !!(step.artifacts?.length)
  const duration = formatDuration(step.duration)

  return (
    <div className="animate-msg-in">
      <div className="rounded-2xl rounded-tl-sm border border-gray-100/60 dark:border-gray-800/50 bg-white dark:bg-gray-900 shadow-[0_1px_4px_rgba(0,0,0,0.03)]">
        <button
          type="button"
          onClick={() => hasDetail && setExpanded(!expanded)}
          disabled={!hasDetail}
          className="flex items-center gap-2.5 w-full px-4 py-3 text-left disabled:cursor-default"
        >
          <span className="w-7 h-7 rounded-lg bg-gray-50 dark:bg-gray-800 flex items-center justify-center shrink-0">
            <MessageSquare className="w-4 h-4 text-gray-500 dark:text-gray-400" />
          </span>
          <span className="text-xs font-medium text-gray-700 dark:text-gray-300 flex-1 truncate">
            {step.title || '回复'}
          </span>
          {duration && (
            <span className="flex items-center gap-1 text-[10px] text-gray-400">
              <Clock className="w-3 h-3" />{duration}
            </span>
          )}
          <StepStatusIcon status={step.status} />
          {hasDetail && (
            <span className="text-gray-300 dark:text-gray-600">
              {expanded ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
            </span>
          )}
        </button>
        {expanded && hasDetail && (
          <div className="px-4 pb-3 border-t border-gray-100 dark:border-gray-800">
            <div className="pt-3 lx-prose text-[13px]">
              <Markdown content={content} />
            </div>
          </div>
        )}
        {hasArtifacts && (
          <div className="px-4 pb-3 border-t border-gray-100 dark:border-gray-800">
            <div className="pt-3">
              <ArtifactList artifacts={step.artifacts!} compact />
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

// ─── 错误气泡 ────────────────────────────────────────────

function ErrorBubble({ step }: { step: TaskStep }) {
  return (
    <Bubble className="bg-red-50/40 dark:bg-red-950/15 border-red-200 dark:border-red-800/30">
      <div className="flex items-start gap-2.5">
        <AlertTriangle className="w-4 h-4 text-red-500 shrink-0 mt-0.5" />
        <div className="flex-1 min-w-0">
          <span className="text-xs font-medium text-red-700 dark:text-red-300">
            {step.title || '执行出错'}
          </span>
          {(step.error || step.content) && (
            <pre className="mt-1.5 text-[11px] text-red-600 dark:text-red-400 bg-red-100/50 dark:bg-red-900/20 rounded-lg p-2.5 overflow-x-auto whitespace-pre-wrap max-h-32">
              {step.error || stepContent(step)}
            </pre>
          )}
        </div>
      </div>
    </Bubble>
  )
}

// ─── 警告气泡 ────────────────────────────────────────────

function WarningBubble({ step }: { step: TaskStep }) {
  return (
    <Bubble className="bg-yellow-50/40 dark:bg-yellow-950/15 border-yellow-200 dark:border-yellow-800/30">
      <div className="flex items-start gap-2.5">
        <AlertTriangle className="w-4 h-4 text-yellow-500 shrink-0 mt-0.5" />
        <div className="flex-1 min-w-0">
          <span className="text-xs font-medium text-yellow-700 dark:text-yellow-300">
            {step.title || '警告'}
          </span>
          {step.content && (
            <p className="mt-1 text-xs text-yellow-600/80 dark:text-yellow-300/70 leading-relaxed">
              {step.content}
            </p>
          )}
        </div>
      </div>
    </Bubble>
  )
}

// ─── 文件操作气泡 ────────────────────────────────────────

function FileOpBubble({ step }: { step: TaskStep }) {
  const isCreate = step.type === 'file_create'
  const FIcon = isCreate ? FilePlus : FileSearch
  const duration = formatDuration(step.duration)
  const hasArtifacts = !!(step.artifacts?.length)

  return (
    <Bubble
      running={step.status === 'running'}
      className={isCreate
        ? 'bg-green-50/20 dark:bg-green-950/10 border-green-100 dark:border-green-800/20'
        : 'bg-teal-50/20 dark:bg-teal-950/10 border-teal-100 dark:border-teal-800/20'}
    >
      <div className="flex items-center gap-2.5">
        <FIcon className={cn('w-4 h-4 shrink-0', isCreate ? 'text-green-500' : 'text-teal-500')} />
        <span className={cn('text-xs font-medium flex-1 truncate',
          isCreate ? 'text-green-700 dark:text-green-300' : 'text-teal-700 dark:text-teal-300')}>
          {step.title || (isCreate ? '创建文件' : '读取文件')}
        </span>
        {duration && <span className="text-[10px] text-gray-400">{duration}</span>}
        <StepStatusIcon status={step.status} />
      </div>
      {hasArtifacts && (
        <div className="mt-2.5 pt-2.5 border-t border-inherit">
          <ArtifactList artifacts={step.artifacts!} compact />
        </div>
      )}
    </Bubble>
  )
}

// ─── 模型推理气泡 ────────────────────────────────────────

function ModelCallBubble({ step }: { step: TaskStep }) {
  const duration = formatDuration(step.duration)
  return (
    <Bubble className="bg-indigo-50/30 dark:bg-indigo-950/10 border-indigo-100 dark:border-indigo-800/20">
      <div className="flex items-center gap-2.5">
        <Brain className="w-4 h-4 text-indigo-500 shrink-0" />
        <span className="text-xs font-medium text-indigo-700 dark:text-indigo-300 flex-1 truncate">
          {step.title || '模型推理'}
        </span>
        {duration && <span className="text-[10px] text-gray-400">{duration}</span>}
        <StepStatusIcon status={step.status} />
      </div>
    </Bubble>
  )
}

// ─── 默认气泡 ────────────────────────────────────────────

function DefaultBubble({ step }: { step: TaskStep }) {
  const [expanded, setExpanded] = useState(false)
  const content = stepContent(step)
  const duration = formatDuration(step.duration)
  const hasDetail = !!content && content !== step.title
  const hasArtifacts = !!(step.artifacts?.length)

  const TYPE_META: Record<string, { icon: React.ComponentType<any>; label: string }> = {
    thinking:    { icon: Brain,         label: '思考' },
    search:      { icon: Globe,         label: '搜索' },
    code_exec:   { icon: Terminal,      label: '执行代码' },
    file_create: { icon: FilePlus,      label: '创建文件' },
    file_read:   { icon: FileSearch,    label: '读取文件' },
    model_call:  { icon: Brain,         label: '模型推理' },
    tool_call:   { icon: Wrench,        label: '调用工具' },
    response:    { icon: MessageSquare, label: '回复' },
    error:       { icon: AlertTriangle, label: '错误' },
    warning:     { icon: AlertTriangle, label: '警告' },
  }
  const meta = TYPE_META[step.type] || { icon: Circle, label: '步骤' }
  const Icon = meta.icon

  return (
    <Bubble
      running={step.status === 'running'}
      className="bg-white dark:bg-gray-900 border-gray-100 dark:border-gray-800"
    >
      <button
        type="button"
        onClick={() => hasDetail && setExpanded(!expanded)}
        disabled={!hasDetail}
        className="flex items-center gap-2.5 w-full text-left disabled:cursor-default"
      >
        <span className="w-7 h-7 rounded-lg bg-gray-50 dark:bg-gray-800 flex items-center justify-center shrink-0">
          <Icon className="w-4 h-4 text-gray-500 dark:text-gray-400" />
        </span>
        <span className="text-xs font-medium text-gray-700 dark:text-gray-300 flex-1 truncate">
          {step.title || meta.label}
        </span>
        {step.tool && (
          <code className="text-[10px] px-1.5 py-0.5 rounded bg-gray-100 dark:bg-gray-800 text-gray-500 dark:text-gray-400 font-mono shrink-0">
            {step.tool}
          </code>
        )}
        {duration && (
          <span className="flex items-center gap-1 text-[10px] text-gray-400">
            <Clock className="w-3 h-3" />{duration}
          </span>
        )}
        <StepStatusIcon status={step.status} />
        {hasDetail && (
          <span className="text-gray-300 dark:text-gray-600">
            {expanded ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
          </span>
        )}
      </button>
      {expanded && hasDetail && (
        <div className="mt-2.5 pt-2.5 border-t border-gray-100 dark:border-gray-800">
          <pre className="text-[11px] text-gray-600 dark:text-gray-400 overflow-x-auto whitespace-pre-wrap max-h-40">
            {content}
          </pre>
        </div>
      )}
      {hasArtifacts && (
        <div className="mt-2.5 pt-2.5 border-t border-gray-100 dark:border-gray-800">
          <ArtifactList artifacts={step.artifacts!} compact />
        </div>
      )}
    </Bubble>
  )
}

// ─── 消息流步骤路由 ──────────────────────────────────────

function MessageFlowStep({ step }: { step: TaskStep }) {
  switch (step.type) {
    case 'thinking':    return <ThinkingBubble step={step} />
    case 'tool_call':   return <ToolCallBubble step={step} />
    case 'code_exec':   return <CodeExecBubble step={step} />
    case 'search':      return <SearchBubble step={step} />
    case 'response':    return <ResponseBubble step={step} />
    case 'error':       return <ErrorBubble step={step} />
    case 'warning':     return <WarningBubble step={step} />
    case 'file_create':
    case 'file_read':   return <FileOpBubble step={step} />
    case 'model_call':  return <ModelCallBubble step={step} />
    default:            return <DefaultBubble step={step} />
  }
}

// ─── 消息流容器 ──────────────────────────────────────────

export function StepList({ steps }: StepListProps) {
  if (steps.length === 0) return null

  return (
    <div className="space-y-3 py-1">
      {steps.map((step) => (
        <MessageFlowStep key={step.stepId} step={step} />
      ))}
    </div>
  )
}
