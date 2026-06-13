import { useEffect, useRef, useState, useCallback } from 'react'
import { Virtuoso } from 'react-virtuoso'
import { MessageBubble } from './MessageBubble'
import { useConversationStore, useTaskPanelStore } from '@/stores'
import { cn } from '@/lib/utils'
import {CheckCircle2, ChevronDown, Loader2, MessageSquarePlus, SquareTerminal, ArrowDown, FileText, Globe, Terminal, Wrench, Clock, Play} from 'lucide-react'

type RenderItem =
  | { kind: 'message'; message: Message }
  | { kind: 'trace'; id: string }

export function MessageList({ onRegenerate }: { onRegenerate?: () => void }) {
  const messages = useConversationStore((s) => s.messages)
  const streaming = useConversationStore((s) => s.streaming)
  const streamingContent = useConversationStore((s) => s.streamingContent)
  const loading = useConversationStore((s) => s.loading)
  const steps = useTaskPanelStore((s) => s.steps)

  if (loading) {
    return (
      <div className="flex flex-col gap-4 p-6">
        {[1, 2, 3].map((i) => (
          <div key={i} className={cn(
            'flex gap-3 animate-pulse',
            i % 2 === 0 ? 'justify-start' : 'justify-end'
          )}>
            <div className={cn(
              'rounded-2xl',
              i % 2 === 0
                ? 'flex-1 max-w-[70%] bg-white dark:bg-gray-900 border border-gray-100 dark:border-gray-800'
                : 'max-w-[50%] bg-[#f0f4ff]',
            )}>
              <div className="h-3.5 bg-gray-100 dark:bg-gray-800 rounded-lg mb-2 w-3/4" />
              <div className="h-3.5 bg-gray-100 dark:bg-gray-800 rounded-lg mb-2 w-1/2" />
              <div className="h-3.5 bg-gray-100 dark:bg-gray-800 rounded-lg w-2/3" />
            </div>
          </div>
        ))}
      </div>
    )
  }

  const allMessages = streaming
    ? [
        ...messages,
        {
          id: 'streaming',
          conversation_id: '',
          role: 'assistant' as const,
          content: streamingContent,
          tokens_used: 0,
          created_at: Date.now(),
        },
      ]
    : messages

  if (allMessages.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center h-full text-gray-400 gap-4 py-20 animate-fade-in">
        <div className="w-16 h-16 rounded-2xl bg-orange-50 dark:bg-orange-900/20 flex items-center justify-center">
          <MessageSquarePlus className="w-8 h-8 text-orange-300 dark:text-orange-600" />
        </div>
        <p className="text-sm text-gray-400 dark:text-gray-500">发送消息开始对话</p>
        <p className="text-xs text-gray-300 dark:text-gray-600">
          支持拖拽文件、选择技能、切换工作模式
        </p>
      </div>
    )
  }

  const renderItems: RenderItem[] = allMessages.map((message) => ({ kind: 'message', message }))
  // 思考过程追踪：有步骤时展示步骤，无步骤但流式中展示思考指示器
  if (steps.length > 0 || (streaming && steps.length === 0)) {
    let lastAssistantIndex = -1
    for (let i = renderItems.length - 1; i >= 0; i -= 1) {
      const item = renderItems[i]
      if (item.kind === 'message' && item.message.role === 'assistant') {
        lastAssistantIndex = i
        break
      }
    }
    const traceIndex = lastAssistantIndex >= 0 ? lastAssistantIndex : renderItems.length
    renderItems.splice(traceIndex, 0, { kind: 'trace', id: 'task-trace' })
  }

  const virtuosoRef = useRef<any>(null)
  const [showScrollBtn, setShowScrollBtn] = useState(false)

  const handleScroll = useCallback((ev: React.UIEvent<HTMLDivElement>) => {
    const target = ev.target as HTMLDivElement
    const distanceFromBottom = target.scrollHeight - target.scrollTop - target.clientHeight
    setShowScrollBtn(distanceFromBottom > 300)
  }, [])

  const scrollToBottom = useCallback(() => {
    virtuosoRef.current?.scrollToIndex({ index: renderItems.length - 1, behavior: 'smooth' })
  }, [renderItems.length])

  return (
    <div className="flex-1 min-h-0 px-4 py-2 relative">
      <Virtuoso
        ref={virtuosoRef}
        data={renderItems}
        followOutput="smooth"
        className="h-full"
        itemContent={(_index, item) => {
          if (item.kind === 'trace') return <TaskTrace steps={steps} streaming={streaming} />
          const isLastAssistant = item.message.role === 'assistant' &&
            !renderItems.slice(_index + 1).some(r => r.kind === 'message' && r.message.role === 'assistant')
          return (
            <MessageBubble
              message={item.message}
              streaming={streaming && item.message.id === 'streaming'}
              isLastAssistant={isLastAssistant}
              onRegenerate={isLastAssistant ? onRegenerate : undefined}
            />
          )
        }}
        atBottomThreshold={300}
        onScroll={handleScroll}
      />
      {showScrollBtn && (
        <button
          type="button"
          onClick={scrollToBottom}
          className="lx-scroll-bottom-btn lx-press"
          title="滚动到底部"
          aria-label="滚动到底部"
        >
          <ArrowDown className="w-4 h-4" />
        </button>
      )}
    </div>
  )
}

/** Enhanced tool icon based on tool name */
function toolIcon(step: TaskStep) {
  const tool = (step.tool || '').toLowerCase()
  if (tool.includes('search') || tool.includes('web')) return Globe
  if (tool.includes('python') || tool.includes('exec') || step.type === 'code_exec') return Terminal
  if (tool.includes('file') && (tool.includes('read') || tool.includes('write'))) return FileText
  if (tool.includes('image') || tool.includes('generate')) return Wrench
  return SquareTerminal
}

/** Extract tool parameter summary from step content/detail */
function extractToolSummary(step: TaskStep): string | null {
  const raw = step.content || step.detail || ''

  // python_exec / code_exec: extract code first line
  const codeMatch = raw.match(/"(?:code|command)":\s*"([\s\S]*?)"/) || raw.match(/```[\w]*\s*([\s\S]*?)```/)
  if (codeMatch?.[1]) {
    const firstLine = codeMatch[1].trim().split('\n')[0].trim()
    if (firstLine.length > 80) return firstLine.slice(0, 77) + '...'
    return firstLine
  }

  // read_file: extract path
  const pathMatch = raw.match(/"(?:path|file_path)":\s*"([^"]+)"/) || raw.match(/path[=:]\s*["']?([^"'\s,}]+)/)
  if (pathMatch?.[1]) {
    const SPLIT_PATH_RE = /[/\\]/
    const name = pathMatch[1].split(SPLIT_PATH_RE).pop() || pathMatch[1]
    return `读取 ${name}`
  }

  // search: extract query
  const searchMatch = raw.match(/"(?:query|q)":\s*"([^"]+)"/) || raw.match(/(?:搜索|search)[：:]\s*(.+)/i)
  if (searchMatch?.[1]) {
    return `搜索: ${searchMatch[1].slice(0, 60)}`
  }

  return null
}

/** Extract result summary from tool_result */
function extractResultSummary(step: TaskStep): string | null {
  const result = step.tool_result
  if (!result) return null
  const text = typeof result === 'string' ? result : JSON.stringify(result)
  if (text.length < 5) return null
  const lines = text.replace(/\s+/g, ' ').trim().slice(0, 100)
  if (lines.length < 5) return null
  return lines.length > 97 ? lines.slice(0, 97) + '...' : lines
}

function TaskTrace({ steps, streaming }: { steps: TaskStep[]; streaming?: boolean }) {
  const [expanded, setExpanded] = useState(true)
  const wasRunningRef = useRef(false)
  const completed = steps.filter((step) => step.status === 'completed').length
  const running = steps.some((step) => step.status === 'running')
  const isThinking = streaming && steps.length === 0

  // 分类统计步骤（与灵犀一致）
  const categoryStats = (() => {
    const fileReadCount = steps.filter((s) =>
      (s.type === 'tool_call' || s.type === 'code_exec') &&
      s.tool && /file.*read|read.*file|view_file|file_read/i.test(s.tool || '')
    ).length
    const fileWriteCount = steps.filter((s) =>
      (s.type === 'tool_call' || s.type === 'code_exec') &&
      s.tool && /file.*write|write.*file|create|save|edit/i.test(s.tool || '')
    ).length
    const fileTotal = fileReadCount + fileWriteCount
    const codeExecCount = steps.filter((s) =>
      s.type === 'code_exec' || (s.type === 'tool_call' && /python|exec|node|shell|run/i.test(s.tool || ''))
    ).length
    const searchCount = steps.filter((s) =>
      (s.type === 'tool_call' || s.type === 'code_exec') &&
      (s.tool && /search|web|tavily|bing|google/i.test(s.tool || '') ||
       s.title && /搜索|search|检索/i.test(s.title || ''))
    ).length
    const imageCount = steps.filter((s) =>
      (s.type === 'tool_call' || s.type === 'code_exec') &&
      (s.tool && /image|generate|图片|画|生成图/i.test(s.tool || ''))
    ).length
    const otherCount = (() => {
      const allTool = steps.filter((s) => s.type === 'tool_call' || s.type === 'code_exec').length
      return allTool - codeExecCount - searchCount - imageCount - (fileTotal > 0 ? fileTotal : 0)
    })()
    return { fileTotal, fileReadCount, fileWriteCount, codeExecCount, searchCount, imageCount, otherCount }
  })()

  // 生成摘要文本（与灵犀格式一致）
  const summaryParts: string[] = []
  if (categoryStats.codeExecCount > 0) summaryParts.push(`运行了${categoryStats.codeExecCount}个命令`)
  if (categoryStats.fileTotal > 0) summaryParts.push(categoryStats.fileWriteCount > 0 && categoryStats.fileReadCount > 0
    ? `编辑了${categoryStats.fileReadCount}个文件` : `查看了${categoryStats.fileTotal}个文件`)
  if (categoryStats.searchCount > 0) summaryParts.push(`搜索了${categoryStats.searchCount}次`)
  if (categoryStats.imageCount > 0) summaryParts.push(`生成了${categoryStats.imageCount}张图片`)
  const summaryText = summaryParts.length > 0 ? summaryParts.join('，') : `运行了${steps.filter(s => s.type === 'tool_call' || s.type === 'code_exec').length}个命令`

  const thinkingSteps = steps
    .filter((step) => step.type !== 'tool_call' && step.type !== 'code_exec' && step.type !== 'model_call')
    .slice(-4)
  const toolSteps = steps.filter((step) => step.type === 'tool_call' || step.type === 'code_exec').slice(-10)
  const orderedSteps = [...thinkingSteps, ...toolSteps]
  const thinkingSummary = thinkingSteps.length > 0 ? formatTraceStep(thinkingSteps[0]) : ''
  const [resultOpen, setResultOpen] = useState<string | null>(null)

  useEffect(() => {
    if (running) {
      wasRunningRef.current = true
      setExpanded(true)
    } else if (wasRunningRef.current) {
      setExpanded(false)
      wasRunningRef.current = false
    }
  }, [running])

  const toggleResult = (stepId: string) => {
    setResultOpen((prev) => prev === stepId ? null : stepId)
  }

  return (
    <div className="px-5 py-3 lx-step-new">
      <div className="max-w-[720px] text-[#535353] dark:text-white/70">
        {/* 初始思考指示器：无步骤但流式中 */}
        {isThinking ? (
          <div className="mb-3 flex items-center gap-2 text-[15px] font-medium text-[#697386] dark:text-white/55">
            <Loader2 className="w-4 h-4 animate-spin text-[#5d63f0]" />
            Agent X 正在思考...
          </div>
        ) : (
          <>
            <button
              type="button"
              onClick={() => setExpanded((value) => !value)}
              className="lx-press mb-3 flex items-center gap-1.5 text-[15px] font-medium text-[#697386] dark:text-white/55 hover:text-[#111827] dark:hover:text-white transition-colors duration-200"
            >
              <Play className="w-3 h-3 text-[#5d63f0]" />
              {summaryText}
              <ChevronDown className={cn('h-4 w-4 transition-transform duration-200', !expanded && '-rotate-90')} />
            </button>
        {!running && completed > 0 && (
          <div className="mb-3 flex items-start gap-2 text-[14px] text-[#697386] dark:text-white/55 animate-fade-in">
            <CheckCircle2 className="h-4 w-4 mt-0.5 text-green-500" />
            <span>{thinkingSummary || '思考已完成'}</span>
          </div>
        )}
        {!expanded && thinkingSummary && running && (
          <div className="mb-3 text-[14px] leading-6 text-[#697386] dark:text-white/55">
            {thinkingSummary}
          </div>
        )}
        {expanded && (
          <div className="space-y-1.5">
            {orderedSteps.map((step) => {
              const isRunning = step.status === 'running'
              const isFailed = step.status === 'failed'
              const isTool = step.type === 'tool_call' || step.type === 'code_exec'
              const displayText = formatTraceStep(step)
              const toolSummary = isTool ? extractToolSummary(step) : null
              const resultSummary = isTool ? extractResultSummary(step) : null
              const ToolIconComponent = isTool ? toolIcon(step) : CheckCircle2
              const duration = step.duration ? formatDuration(step.duration) : null
              const isResultOpen = resultOpen === step.stepId

              return (
                <div key={step.stepId} className="lx-step-enter flex items-start gap-3 text-[14px] group/step py-1 px-2 -mx-2 rounded-lg hover:bg-gray-50/80 dark:hover:bg-white/[0.03] transition-colors duration-150">
                  <div className="mt-0.5 flex h-5 w-5 items-center justify-center shrink-0">
                    {isRunning ? (
                      <div className="relative">
                        <Loader2 className="h-4 w-4 animate-spin text-[#5d63f0]" />
                      </div>
                    ) : isFailed ? (
                      <div className="h-2 w-2 rounded-full bg-red-400 ring-2 ring-red-100" />
                    ) : (
                      <ToolIconComponent className="h-4 w-4 text-[#a3aab8]" />
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className={cn(
                      'leading-6 transition-colors duration-150',
                      isRunning ? 'font-medium text-[#111827] dark:text-white' : 'text-[#697386] dark:text-white/55'
                    )}>
                      {displayText}
                    </p>
                    {/* Tool summary line */}
                    {toolSummary && toolSummary !== displayText && (
                      <p className="mt-0.5 text-[12.5px] text-[#8a8a8a] dark:text-white/40 truncate font-mono">
                        {toolSummary}
                      </p>
                    )}
                    {/* Tool name badge + duration */}
                    {step.tool && isTool && (
                      <div className="mt-1 flex items-center gap-2 flex-wrap">
                        <span className="inline-flex items-center gap-1 rounded-md bg-[#f3f3f5] dark:bg-white/10 px-2 py-0.5 font-mono text-[11px] text-[#697386] dark:text-white/55">
                          <SquareTerminal className="w-2.5 h-2.5" />
                          {step.tool}
                        </span>
                        {duration && (
                          <span className="inline-flex items-center gap-1 text-[11px] text-[#a3aab8] dark:text-white/35">
                            <Clock className="w-3 h-3" />
                            {duration}
                          </span>
                        )}
                      </div>
                    )}
                    {/* Result — toggle expand instead of native details */}
                    {resultSummary && !isRunning && (
                      <button
                        type="button"
                        onClick={() => toggleResult(step.stepId)}
                        className="mt-1.5 flex items-center gap-1.5 text-[12px] text-[#a3aab8] dark:text-white/35 hover:text-[#5d63f0] dark:hover:text-[#5d63f0]/80 transition-colors duration-150 lx-press"
                      >
                        <ChevronDown className={cn('w-3 h-3 transition-transform duration-200', isResultOpen && 'rotate-180')} />
                        {isResultOpen ? '收起结果' : '查看结果'}
                      </button>
                    )}
                    {isResultOpen && resultSummary && (
                      <pre className="lx-step-enter mt-1.5 max-h-20 overflow-auto rounded-lg bg-[#f8f9fa] dark:bg-white/5 px-2.5 py-1.5 font-mono text-[11.5px] leading-5 text-[#697386] dark:text-white/50 whitespace-pre-wrap border border-gray-100/80 dark:border-white/5">
                        {resultSummary}
                      </pre>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        )}
          </>
        )}
      </div>
    </div>
  )
}

/** Format duration in seconds to human readable */
function formatDuration(ms: number): string {
  if (ms < 1000) return `${ms}ms`
  const sec = ms / 1000
  if (sec < 60) return `${sec.toFixed(1)}s`
  const min = Math.floor(sec / 60)
  const rem = Math.round(sec % 60)
  return `${min}m${rem}s`
}

function formatTraceStep(step: TaskStep): string {
  if (step.title?.startsWith('分析用户问题') || step.title?.startsWith('选择执行流程')) {
    const text = step.content || step.title
    return cleanTraceText(text).slice(0, 200) || text.slice(0, 200)
  }

  if (step.title?.startsWith('匹配技能')) {
    if (step.title.includes('desktop_control') || step.title.includes('desktop-control')) {
      return '分析用户问题：需要操作本机系统，进入桌面控制与系统修复流程'
    }
    return step.title.replace('匹配技能:', '分析用户问题并匹配技能：')
  }

  // Better title for tool calls
  if (step.type === 'tool_call' || step.type === 'code_exec') {
    if (step.tool) {
      const toolNames: Record<string, string> = {
        python_exec: '执行 Python 代码',
        powershell_exec: '执行 PowerShell 命令',
        search_web: '搜索网络信息',
        read_file: '查看文件',
        write_file: '编辑文件',
        edit_file: '编辑文件',
        list_files: '列出文件目录',
        generate_image: '生成图片',
        analyze_image: '分析图片',
        browser_navigate: '打开网页',
        browser_click: '点击页面元素',
        browser_fill: '填写表单',
        browser_screenshot: '截取页面截图',
      }
      let label = toolNames[step.tool] || `调用工具: ${step.tool}`

      // 附加文件名（从brief/detail/content中提取）
      const raw = step.detail || step.content || ''
      const pathMatch = raw.match(/"path":\s*"([^"]+)"/) || raw.match(/"file_path":\s*"([^"]+)"/) || raw.match(/"brief":\s*"([^"]+)"/)
      if (pathMatch?.[1] && (step.tool || '').includes('file')) {
        const fullPath = pathMatch[1]
        const fileName = fullPath.split(/[/\\]/).pop() || fullPath
        label += ` ${fileName}`
        // 附加行数（从brief中提取，如"查看xxx 39行"）
        const briefMatch = raw.match(/"brief":\s*"([^"]*?(\d+)\s*行[^"]*)"/) || raw.match(/(\d+)\s*行/)
        if (briefMatch?.[2]) {
          label += ` ${briefMatch[2]}行`
        }
      }
      // 附加搜索关键词
      if ((step.tool || '').includes('search')) {
        const queryMatch = raw.match(/"(?:query|queries)":\s*"([^"]+)"/) || raw.match(/"brief":\s*"([^"]+)"/)
        if (queryMatch?.[1]) {
          const q = queryMatch[1].slice(0, 50)
          label += ` ${q}`
        }
      }
      return label
    }
  }

  const detail = cleanTraceText(step.detail || '')
  if (detail) return detail

  const content = cleanTraceText(step.content || '')
  if (content && content !== step.title) return content

  return step.title || '思考完成'
}

function cleanTraceText(value: string): string {
  return value
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean)
    .filter((line) => !/\b(the user|let me|this is a|i need to|i should|asking me)\b/i.test(line))
    .join('\n')
    .slice(0, 260)
}