import { useState } from 'react'
import { AlertTriangle, X } from 'lucide-react'

export interface UserQuestion {
  question: string
  options: Array<{
    label: string
    description?: string
    value?: string
  }>
  multiSelect?: boolean
  header?: string
}

interface AskUserQuestionDialogProps {
  open: boolean
  question: UserQuestion | null
  onAnswer: (answer: { selected: string[]; question: string }) => void
  onCancel: () => void
}

/**
 * ask_user_question 确认弹窗
 * 用户确认交互：删除前确认、多方案选择等
 *
 * SSE 事件类型: {"type": "ask_user", "question": {...}}
 * 用户选择后通过 POST /api/conversations/{id}/answer 发送回答
 */
export function AskUserQuestionDialog({ open, question, onAnswer, onCancel }: AskUserQuestionDialogProps) {
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const [hovered, setHovered] = useState<string | null>(null)

  if (!open || !question) return null

  const handleSelect = (value: string) => {
    setSelected((prev) => {
      const next = new Set(prev)
      if (question.multiSelect) {
        if (next.has(value)) {
          next.delete(value)
        } else {
          next.add(value)
        }
      } else {
        return new Set([value])
      }
      return next
    })
  }

  const handleConfirm = () => {
    if (selected.size === 0) return
    onAnswer({ selected: Array.from(selected), question: question.question })
    setSelected(new Set())
    setHovered(null)
  }

  const handleCancel = () => {
    setSelected(new Set())
    setHovered(null)
    onCancel()
  }

  const header = question.header || '需要确认'

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center">
      <div className="absolute inset-0 bg-black/50 dark:bg-black/70" onClick={handleCancel} />
      <div className="relative z-10 w-full max-w-lg rounded-2xl border border-[#ececef] bg-white p-0 shadow-2xl dark:border-white/10 dark:bg-[#1f2023]">
        {/* Header */}
        <div className="flex items-center gap-3 border-b border-[#ececef] px-6 py-4 dark:border-white/10">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-amber-50 dark:bg-amber-500/10">
            <AlertTriangle className="h-5 w-5 text-amber-500" />
          </div>
          <div className="min-w-0 flex-1">
            <h3 className="text-sm font-semibold text-[#1f1f1f] dark:text-white">{header}</h3>
            <p className="mt-0.5 text-xs text-[#707070] dark:text-white/55">
              {question.multiSelect ? '可多选' : '请选择一项'}
            </p>
          </div>
          <button
            type="button"
            onClick={handleCancel}
            className="rounded-lg p-1.5 text-[#8a8a8a] hover:bg-[#f3f3f5] hover:text-[#1f1f1f] dark:text-white/50 dark:hover:bg-white/10"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Question */}
        <div className="px-6 pt-4 pb-2">
          <p className="text-sm leading-relaxed text-[#1f1f1f] dark:text-white">{question.question}</p>
        </div>

        {/* Options */}
        <div className="space-y-2 px-6 py-3">
          {question.options.map((opt, idx) => {
            const value = opt.value || opt.label
            const isSelected = selected.has(value)
            const isHovered = hovered === value
            return (
              <button
                key={idx}
                type="button"
                onClick={() => handleSelect(value)}
                onMouseEnter={() => setHovered(value)}
                onMouseLeave={() => setHovered(null)}
                className={`flex w-full items-start gap-3 rounded-xl border px-4 py-3 text-left transition ${
                  isSelected
                    ? 'border-[#5d63f0] bg-[#5d63f0]/5 dark:border-[#5d63f0]/60 dark:bg-[#5d63f0]/10'
                    : isHovered
                      ? 'border-[#d8d8dc] bg-[#f8f8f9] dark:border-white/15 dark:bg-white/5'
                      : 'border-[#ececef] bg-white dark:border-white/10 dark:bg-transparent'
                }`}
              >
                {/* Radio/Checkbox indicator */}
                <div className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center">
                  {question.multiSelect ? (
                    <div className={`flex h-4 w-4 items-center justify-center rounded border-2 transition ${
                      isSelected
                        ? 'border-[#5d63f0] bg-[#5d63f0]'
                        : 'border-[#c8c8cc] dark:border-white/30'
                    }`}>
                      {isSelected && (
                        <svg className="h-3 w-3 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={3}>
                          <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                        </svg>
                      )}
                    </div>
                  ) : (
                    <div className={`h-4 w-4 rounded-full border-2 transition ${
                      isSelected
                        ? 'border-[#5d63f0] bg-[#5d63f0]'
                        : 'border-[#c8c8cc] dark:border-white/30'
                    }`}>
                      {isSelected && <div className="m-0.5 h-2 w-2 rounded-full bg-white" />}
                    </div>
                  )}
                </div>
                <div className="min-w-0 flex-1">
                  <span className={`text-sm font-medium ${
                    isSelected ? 'text-[#5d63f0] dark:text-[#7c81f4]' : 'text-[#1f1f1f] dark:text-white'
                  }`}>
                    {opt.label}
                  </span>
                  {opt.description && (
                    <p className="mt-0.5 text-xs text-[#707070] dark:text-white/55">{opt.description}</p>
                  )}
                </div>
              </button>
            )
          })}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end gap-3 border-t border-[#ececef] px-6 py-4 dark:border-white/10">
          <button
            type="button"
            onClick={handleCancel}
            className="rounded-xl px-4 py-2 text-sm font-medium text-[#707070] hover:bg-[#f3f3f5] dark:text-white/55 dark:hover:bg-white/8"
          >
            取消
          </button>
          <button
            type="button"
            onClick={handleConfirm}
            disabled={selected.size === 0}
            className={`rounded-xl px-4 py-2 text-sm font-medium shadow-sm transition ${
              selected.size > 0
                ? 'bg-[#5d63f0] text-white hover:bg-[#4f55d8]'
                : 'cursor-not-allowed bg-[#e5e5e5] text-[#a0a0a0] dark:bg-white/5 dark:text-white/30'
            }`}
          >
            确认
          </button>
        </div>
      </div>
    </div>
  )
}
