import { ThumbsUp, ThumbsDown } from 'lucide-react'
import { cn } from '@/lib/utils'
import { useFeedbackStore } from '@/stores/feedback'

interface MessageFeedbackProps {
  messageId: string
}

export function MessageFeedback({ messageId }: MessageFeedbackProps) {
  const feedback = useFeedbackStore((s) => s.get(messageId))
  const setFeedback = useFeedbackStore((s) => s.set)

  if (messageId === 'streaming') return null

  return (
    <div className="flex items-center gap-1 mt-2 pt-1">
      <button
        type="button"
        onClick={() => setFeedback(messageId, feedback === 'up' ? null : 'up')}
        className={cn(
          'p-1.5 rounded-md transition-colors',
          feedback === 'up'
            ? 'text-primary bg-primary/10'
            : 'text-muted-foreground hover:text-foreground hover:bg-muted'
        )}
        title="有帮助"
        aria-label="点赞，回答有帮助"
      >
        <ThumbsUp className="w-3.5 h-3.5" aria-hidden />
      </button>
      <button
        type="button"
        onClick={() => setFeedback(messageId, feedback === 'down' ? null : 'down')}
        className={cn(
          'p-1.5 rounded-md transition-colors',
          feedback === 'down'
            ? 'text-destructive bg-destructive/10'
            : 'text-muted-foreground hover:text-foreground hover:bg-muted'
        )}
        title="需改进"
        aria-label="点踩，回答需改进"
      >
        <ThumbsDown className="w-3.5 h-3.5" aria-hidden />
      </button>
    </div>
  )
}
