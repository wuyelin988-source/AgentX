import React, { Suspense } from 'react'
import { useState, useCallback } from 'react'
const Markdown = React.lazy(() => import('@/components/shared/Markdown'))
import { MessageFeedback } from './MessageFeedback'
import { FileShareCard, parseFileCards } from './FileShareCard'
import { useContextMenu } from '@/components/shared/ContextMenu'
import { cn } from '@/lib/utils'
import { User, Copy, Check } from 'lucide-react'
import mascotImg from '@/assets/home-mascot.png'

interface MessageBubbleProps {
  message: Message
  streaming?: boolean
  isLastAssistant?: boolean
  onRegenerate?: () => void
}

/** Format bytes to human readable */
function formatBytes(size: string | number): string {
  const n = typeof size === 'number' ? size : parseInt(String(size), 10)
  if (isNaN(n) || n <= 0) return ''
  if (n < 1024) return `${n}B`
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)}KB`
  return `${(n / (1024 * 1024)).toFixed(1)}MB`
}

export function MessageBubble({ message, streaming, onRegenerate }: MessageBubbleProps) {
  const ctx = useContextMenu()
  const [copied, setCopied] = useState(false)
  const isUser = message.role === 'user'

  // LingXi style: parse filecard artifacts from message text
  const { text: contentText, files: fileCards } = parseFileCards(message.content)

  const handleCopy = useCallback(async () => {
    try {
      await navigator.clipboard.writeText(message.content)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch { /* ignore */ }
  }, [message.content])

  const handleContextMenu = (e: React.MouseEvent) => {
    if (streaming || !message.content) return
    ctx.show(e, [
      {
        label: '\u590d\u5236\u5185\u5bb9',
        shortcut: 'Ctrl+C',
        action: () => navigator.clipboard.writeText(message.content),
      },
      { label: '', divider: true },
      {
        label: '\u590d\u5236\u4e3a Markdown',
        action: () => navigator.clipboard.writeText(message.content),
      },
    ])
  }

  if (isUser) {
    return (
      <>
        <div className="flex justify-end px-5 py-2.5 animate-msg-in" onContextMenu={handleContextMenu}>
          <div className="flex items-start gap-2.5 max-w-[75%]">
            <div className="lx-user-bubble text-[13.5px] whitespace-pre-wrap break-words relative group px-4 py-2.5 rounded-2xl rounded-tr-sm bg-[#eff3ff] dark:bg-blue-900/25 text-gray-800 dark:text-blue-100 shadow-[0_1px_4px_rgba(0,0,0,0.04)] border border-blue-50 dark:border-blue-800/30">
              {message.content}
              <button
                type="button"
                onClick={handleCopy}
                className={cn(
                  "lx-copy-btn lx-press absolute -top-2 -right-2 w-6 h-6 rounded-full bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 shadow-sm flex items-center justify-center text-gray-400 hover:text-gray-600 dark:hover:text-gray-300 transition-all z-10",
                  copied && "lx-copy-success"
                )}
                title="\u590d\u5236"
                aria-label="\u590d\u5236\u6d88\u606f"
              >
                {copied ? <Check className="w-3 h-3 text-green-500" /> : <Copy className="w-3 h-3" />}
              </button>
            </div>
            <div className="lx-avatar-user mt-0.5 w-7 h-7 rounded-full bg-gray-100 dark:bg-gray-800 flex items-center justify-center shrink-0">
              <User className="w-3.5 h-3.5 text-gray-500 dark:text-gray-400" />
            </div>
          </div>
        </div>
        {ctx.element}
      </>
    )
  }

  return (
    <>
      <div className="flex px-5 py-2.5 animate-msg-in" onContextMenu={handleContextMenu}>
        <div className="flex items-start gap-2.5 max-w-[88%]">
          <img src={mascotImg} alt="Agent X" className="w-[30px] h-[30px] rounded-[10px] object-cover mt-0.5 shrink-0" draggable={false} />
          <div className={cn('flex-1 min-w-0', streaming && 'assistant-streaming')}>
            {/* AI bubble */}
            <div className="lx-ai-bubble relative group rounded-2xl rounded-tl-sm border border-gray-100/60 dark:border-gray-800/50 bg-white dark:bg-gray-900 shadow-[0_1px_4px_rgba(0,0,0,0.03)] hover:shadow-[0_2px_8px_rgba(0,0,0,0.06)] transition-shadow duration-200 px-4 py-3">
              {contentText ? (
                <>
                <button
                  type="button"
                  onClick={handleCopy}
                  className={cn(
                    "lx-copy-btn lx-press absolute -top-2 -right-2 w-6 h-6 rounded-full bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 shadow-sm flex items-center justify-center text-gray-400 hover:text-gray-600 dark:hover:text-gray-300 transition-all z-10",
                    copied && "lx-copy-success"
                  )}
                  title="\u590d\u5236"
                  aria-label="\u590d\u5236\u6d88\u606f"
                >
                  {copied ? <Check className="w-3 h-3 text-green-500" /> : <Copy className="w-3 h-3" />}
                </button>
                {onRegenerate && !streaming && (
                  <button
                    type="button"
                    onClick={onRegenerate}
                    className="lx-copy-btn lx-press absolute -top-2 right-5 w-6 h-6 rounded-full bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 shadow-sm flex items-center justify-center text-gray-400 hover:text-orange-500 dark:hover:text-orange-400 transition-all z-10"
                    title="\u91cd\u65b0\u751f\u6210"
                    aria-label="\u91cd\u65b0\u751f\u6210\u56de\u590d"
                  >
                    <svg className="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>
                  </button>
                )}
                <div className="lx-prose">
                  <Suspense fallback={<div className="animate-pulse h-4 w-48 bg-gray-200 dark:bg-gray-700 rounded" />}>
              <Markdown content={contentText} streaming={streaming} />
              </Suspense>
                </div>
                </>
              ) : streaming ? (
                <span className="inline-flex items-center gap-1 text-gray-400 dark:text-gray-500 text-[13px] h-5">
                  <span className="lx-thinking-dot" />
                  <span className="lx-thinking-dot" />
                  <span className="lx-thinking-dot" />
                </span>
              ) : null}

              {/* Streaming cursor */}
              {streaming && contentText && (
                <span className="lx-streaming-cursor" />
              )}
            </div>

            {/* LingXi style: file cards directly below AI reply */}
            {fileCards.length > 0 && !streaming && (
              <div className="mt-2.5 space-y-2">
                {fileCards.map((file, idx) => (
                  <FileShareCard
                    key={`${file.path}-${idx}`}
                    name={file.name}
                    path={file.path}
                    size={file.size ? (typeof file.size === 'number' ? formatBytes(file.size) : String(file.size)) : undefined}
                  />
                ))}
              </div>
            )}

            {/* Feedback */}
            {!streaming && contentText && (
              <div className="mt-2 opacity-0 group-hover:opacity-100 transition-opacity duration-200">
                <MessageFeedback messageId={message.id} />
              </div>
            )}
          </div>
        </div>
      </div>
      {ctx.element}
    </>
  )
}
