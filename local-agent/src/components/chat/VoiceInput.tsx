import { useState, useEffect, useCallback, useRef } from 'react'
import { Mic, MicOff } from 'lucide-react'

interface VoiceInputProps {
  onTranscript: (text: string) => void
  disabled?: boolean
}

export function VoiceInput({ onTranscript, disabled }: VoiceInputProps) {
  const [listening, setListening] = useState(false)
  const [supported, setSupported] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const recognitionRef = useRef<any>(null)

  useEffect(() => {
    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
    if (!SpeechRecognition) {
      setSupported(false)
      return
    }

    const recognition = new SpeechRecognition()
    recognition.continuous = false
    recognition.interimResults = true
    recognition.lang = 'zh-CN'

    recognition.onresult = (event: any) => {
      let transcript = ''
      for (let i = 0; i < event.results.length; i++) {
        transcript += event.results[i][0].transcript
      }
      if (event.results[event.results.length - 1].isFinal) {
        onTranscript(transcript)
        setListening(false)
      }
    }

    recognition.onerror = (event: any) => {
      if (event.error === 'no-speech') {
        setError('未检测到语音')
      } else if (event.error === 'not-allowed') {
        setError('麦克风权限被拒绝')
      } else {
        setError('语音识别错误: ' + event.error)
      }
      setListening(false)
      setTimeout(() => setError(null), 3000)
    }

    recognition.onend = () => {
      setListening(false)
    }

    recognitionRef.current = recognition

    return () => {
      recognition.abort()
    }
  }, [onTranscript])

  const toggle = useCallback(() => {
    if (disabled || !recognitionRef.current) return
    if (listening) {
      recognitionRef.current.stop()
      setListening(false)
    } else {
      setError(null)
      try {
        recognitionRef.current.start()
        setListening(true)
      } catch {
        setError('无法启动语音识别')
      }
    }
  }, [listening, disabled])

  if (!supported) return null

  return (
    <div className="relative flex items-center">
      <button
        type="button"
        onClick={toggle}
        disabled={disabled}
        className={
          'p-2 rounded-full transition-colors ' + (
            listening
              ? 'bg-red-500/10 text-red-500 hover:bg-red-500/20'
              : 'hover:bg-gray-100 dark:hover:bg-gray-800 text-gray-400 dark:text-gray-500'
          ) + (disabled ? ' opacity-30' : '')
        }
        title={listening ? '停止录音' : '语音输入'}
        aria-label={listening ? '停止录音' : '语音输入'}
      >
        {listening ? <MicOff className="w-4 h-4 animate-pulse" /> : <Mic className="w-4 h-4" />}
      </button>
      {listening && (
        <span className="ml-1.5 text-[10px] text-red-500 animate-pulse">录音中...</span>
      )}
      {error && (
        <span className="absolute -top-6 left-1/2 -translate-x-1/2 text-[10px] text-destructive whitespace-nowrap bg-destructive/10 px-1.5 py-0.5 rounded">
          {error}
        </span>
      )}
    </div>
  )
}
