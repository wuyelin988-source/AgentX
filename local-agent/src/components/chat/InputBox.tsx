import { useState, useRef, DragEvent, useEffect, ClipboardEvent } from 'react'
import {ChevronDown, ChevronRight, ArrowUp, Paperclip, X, FileUp, Wrench, Search, Check, ImageIcon} from 'lucide-react'
import { cn } from '@/lib/utils'
import { VoiceInput } from '@/components/chat/VoiceInput'
import { useSettingsStore, useSkillsStore } from '@/stores'

interface ImageAttachment {
  dataUrl: string
  name: string
}

interface InputBoxProps {
  onSend: (message: string, attachments: string[], images: string[]) => void
  disabled?: boolean
  variant?: 'home' | 'chat'
  onSkillMarket?: () => void
}

export function InputBox({ onSend, disabled, variant = 'home', onSkillMarket }: InputBoxProps) {
  const [text, setText] = useState('')
  const [attachments, setAttachments] = useState<string[]>([])
  const [images, setImages] = useState<ImageAttachment[]>([])
  const [dragOver, setDragOver] = useState(false)
  const [skillOpen, setSkillOpen] = useState(false)
  const [modeOpen, setModeOpen] = useState(false)
  const [skillSearch, setSkillSearch] = useState('')
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const skillRef = useRef<HTMLDivElement>(null)
  const modeRef = useRef<HTMLDivElement>(null)
  const mode = useSettingsStore((s) => s.mode)
  const setMode = useSettingsStore((s) => s.setMode)
  const pendingSkill = useSettingsStore((s) => s.pendingSkill)
  const setPendingSkill = useSettingsStore((s) => s.setPendingSkill)
  const skills = useSkillsStore((s) => s.skills)

  const modeLabel = mode === 'craft' ? 'Max 模式' : mode === 'research' ? 'Research 模式' : 'Pro 模式'

  useEffect(() => {
    if (pendingSkill) {
      const prefix = `[${pendingSkill}] `
      setText((t) => {
        const stripped = t.replace(/^\[[^\]]+\]\s*/, '')
        return prefix + stripped
      })
      setPendingSkill(null)
      textareaRef.current?.focus()
    }
  }, [pendingSkill, setPendingSkill])

  useEffect(() => {
    const onClick = (e: MouseEvent) => {
      if (skillRef.current && !skillRef.current.contains(e.target as Node)) setSkillOpen(false)
      if (modeRef.current && !modeRef.current.contains(e.target as Node)) setModeOpen(false)
    }
    document.addEventListener('mousedown', onClick)
    return () => document.removeEventListener('mousedown', onClick)
  }, [])

  const applySkill = (name: string) => {
    const prefix = `[${name}] `
    setText((t) => {
      const stripped = t.replace(/^\[[^\]]+\]\s*/, '')
      return stripped.trim() ? prefix + stripped : prefix
    })
    setSkillOpen(false)
    textareaRef.current?.focus()
  }

  const handleSend = () => {
    if (!text.trim() && attachments.length === 0 && images.length === 0) return
    const imageDataUrls = images.map((img) => img.dataUrl)
    void Promise.resolve(onSend(text.trim(), attachments, imageDataUrls)).catch((error) => {
      console.error('Failed to send message:', error)
    })
    setText('')
    setAttachments([])
    setImages([])
    if (textareaRef.current) textareaRef.current.style.height = 'auto'
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  // ─── 图片粘贴 (Ctrl+V) ──────────────────────────────

  const handlePaste = (e: ClipboardEvent<HTMLTextAreaElement>) => {
    const items = e.clipboardData?.items
    if (!items) return
    for (const item of Array.from(items)) {
      if (item.type.startsWith('image/')) {
        e.preventDefault()
        const file = item.getAsFile()
        if (!file) continue
        const reader = new FileReader()
        reader.onload = () => {
          const dataUrl = reader.result as string
          setImages((prev) => [...prev, { dataUrl, name: `paste-${Date.now()}.png` }])
        }
        reader.readAsDataURL(file)
      }
    }
  }

  // ─── 拖拽 ──────────────────────────────────────────

  const handleDrop = async (e: DragEvent) => {
    e.preventDefault()
    setDragOver(false)
    for (const file of Array.from(e.dataTransfer.files)) {
      // 图片文件
      if (file.type.startsWith('image/')) {
        const reader = new FileReader()
        reader.onload = () => {
          const dataUrl = reader.result as string
          setImages((prev) => [...prev, { dataUrl, name: file.name || `drop-${Date.now()}.png` }])
        }
        reader.readAsDataURL(file)
        continue
      }
      // 普通文件
      const filePath = (file as File & { path?: string }).path
      if (filePath && window.electronAPI) {
        const dest = await window.electronAPI.fs.copyToWorkspace(filePath)
        if (dest && !attachments.includes(dest)) setAttachments((prev) => [...prev, dest])
      } else if (file.size < 500000) {
        // 浏览器模式fallback: 小文件读取文本内容作为附件
        const reader = new FileReader()
        const text = await new Promise<string>((resolve) => {
          reader.onload = () => resolve(reader.result as string)
          reader.onerror = () => resolve('')
          reader.readAsText(file)
        })
        if (text.trim()) {
          const encoded = btoa(unescape(encodeURIComponent(text)))
          const dataUrl = `data:text/plain;base64,${encoded}`
          if (!attachments.includes(dataUrl)) setAttachments((prev) => [...prev, dataUrl])
        }
      }
    }
  }

  const handleDragOver = (e: DragEvent) => { e.preventDefault(); setDragOver(true) }
  const handleDragLeave = () => setDragOver(false)

  // ─── 文件选择 ──────────────────────────────────────

  const handleFileSelect = async () => {
    if (!window.electronAPI) {
      const input = document.createElement('input')
      input.type = 'file'
      input.multiple = true
      input.onchange = () => {
        for (const file of Array.from(input.files || [])) {
          if (file.type.startsWith('image/')) {
            const reader = new FileReader()
            reader.onload = () => {
              const dataUrl = reader.result as string
              setImages((prev) => [...prev, { dataUrl, name: file.name }])
            }
            reader.readAsDataURL(file)
          } else if (file.size < 500000) {
            const reader = new FileReader()
            reader.onload = () => {
              const text = reader.result as string
              if (text.trim()) {
                const encoded = btoa(unescape(encodeURIComponent(text)))
                const dataUrl = `data:text/plain;base64,${encoded}`
                setAttachments((prev) => [...prev, dataUrl])
              }
            }
            reader.readAsText(file)
          }
        }
      }
      input.click()
      return
    }
    const files = await window.electronAPI.fs.selectFiles()
    if (files && files.length > 0) {
      const newAttachments = [...attachments]
      for (const f of files) {
        // 检测是否为图片
        const ext = f.split('.').pop()?.toLowerCase() || ''
        if (['png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp'].includes(ext)) {
          try {
            const content = await window.electronAPI.fs.readFile(f)
            setImages((prev) => [...prev, { dataUrl: `data:image/${ext === 'jpg' ? 'jpeg' : ext};base64,${btoa(content)}`, name: f.split(/[/\\]/).pop() || 'image.png' }])
          } catch { /* ignore */ }
        } else {
          const dest = await window.electronAPI.fs.copyToWorkspace(f)
          if (dest && !newAttachments.includes(dest)) newAttachments.push(dest)
        }
      }
      setAttachments(newAttachments)
    }
  }

  const removeAttachment = (index: number) => {
    setAttachments((prev) => prev.filter((_, i) => i !== index))
  }

  const removeImage = (index: number) => {
    setImages((prev) => prev.filter((_, i) => i !== index))
  }

  const canSend = text.trim().length > 0 || attachments.length > 0 || images.length > 0

  // ─── 技能列表 ──────────────────────────────────────

  const allSkills = [
    ...skills.filter((s) => s.source === 'builtin').map((s) => ({ ...s, source: 'builtin' })),
    ...skills.filter((s) => s.source === 'user').map((s) => ({ ...s, source: 'user' })),
  ]
  const accessibleSkills = allSkills.filter((s) => {
    const name = (s.name || '').toLowerCase()
    if (name.includes('wps') || name.includes('dbsheet') || name === 'silo-weight-report') return false
    return true
  })
  const visibleSkills = skillSearch
    ? accessibleSkills.filter((s) => (s.name || '').toLowerCase().includes(skillSearch.toLowerCase()) || (s.description || '').toLowerCase().includes(skillSearch.toLowerCase()))
    : accessibleSkills

  return (
    <div
      className={cn(
        'relative w-full transition-all duration-200',
        variant === 'home' ? 'max-w-[560px]' : 'max-w-full',
      )}
    >
      {/* 拖拽覆盖层 */}
      {dragOver && (
        <div className="absolute inset-0 z-20 flex items-center justify-center rounded-2xl border-2 border-dashed border-[#2f6fdd] bg-[#eff3ff]/70 dark:bg-blue-900/30 backdrop-blur-sm">
          <span className="text-sm font-medium text-[#2f6fdd]">释放以添加文件或图片</span>
        </div>
      )}

      <div
        className={cn(
          'lx-input-wrapper rounded-2xl border border-[#d9dde3] bg-white dark:border-white/10 dark:bg-gray-900 transition-shadow',
          dragOver && 'ring-2 ring-[#2f6fdd]/30',
        )}
        onDrop={handleDrop}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
      >
        {/* ─── 附件 + 图片预览行 ─── */}
        {(attachments.length > 0 || images.length > 0) && (
          <div className="flex flex-wrap gap-2 px-4 pt-3 pb-0">
            {attachments.map((att, i) => (
              <div key={`att-${i}`} className="flex items-center gap-1.5 rounded-lg bg-gray-50 dark:bg-gray-800 px-2.5 py-1.5 text-xs text-gray-600 dark:text-gray-300 border border-gray-100 dark:border-gray-700">
                <FileUp className="w-3.5 h-3.5 text-gray-400" />
                <span className="max-w-[120px] truncate">{att.split(/[/\\]/).pop()}</span>
                <button type="button" onClick={() => removeAttachment(i)} className="text-gray-400 hover:text-red-500">
                  <X className="w-3 h-3" />
                </button>
              </div>
            ))}
            {images.map((img, i) => (
              <div key={`img-${i}`} className="relative group flex-shrink-0">
                <img
                  src={img.dataUrl}
                  alt={img.name}
                  className="w-16 h-16 object-cover rounded-lg border border-gray-200 dark:border-gray-700"
                />
                <button
                  type="button"
                  onClick={() => removeImage(i)}
                  className="absolute -top-1.5 -right-1.5 w-5 h-5 rounded-full bg-red-500 text-white flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity"
                >
                  <X className="w-3 h-3" />
                </button>
              </div>
            ))}
          </div>
        )}

        {/* ─── 输入区 ─── */}
        <textarea
          ref={textareaRef}
          value={text}
          onChange={(e) => {
            setText(e.target.value)
            if (textareaRef.current) {
              textareaRef.current.style.height = 'auto'
              textareaRef.current.style.height = Math.min(textareaRef.current.scrollHeight, 200) + 'px'
            }
          }}
          onKeyDown={handleKeyDown}
          onPaste={handlePaste}
          placeholder={
            variant === 'home'
              ? '输入问题，或粘贴图片分析...'
              : '输入消息，或粘贴图片分析... (Enter 发送，Shift+Enter 换行)'
          }
          rows={1}
          disabled={disabled}
          className="w-full resize-none bg-transparent px-4 py-3 text-[14px] leading-relaxed text-[#111827] placeholder:text-[#8a8a8a] outline-none dark:text-white dark:placeholder:text-gray-500 disabled:opacity-50"
        />

        {/* ─── 底部工具栏 ─── */}
        <div className="flex items-center justify-between px-3 pb-2.5">
          <div className="flex items-center gap-1">
            {/* 文件/图片按钮 */}
            <button
              type="button"
              onClick={handleFileSelect}
              className="w-7 h-7 rounded-lg flex items-center justify-center text-gray-400 hover:text-gray-600 dark:hover:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors"
              title="添加文件或图片"
              aria-label="添加文件或图片"
            >
              <Paperclip className="w-3.5 h-3.5" />
            </button>

            {/* 模式选择器 */}
            <div ref={modeRef} className="relative">
              <button
                type="button"
                onClick={() => setModeOpen(!modeOpen)}
                className="flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-[12px] font-medium text-[#697386] hover:bg-gray-50 dark:hover:bg-gray-800"
              >
                {modeLabel}
                <ChevronDown className={cn('w-3 h-3 transition-transform', modeOpen && 'rotate-180')} />
              </button>
              {modeOpen && (
                <div className="absolute bottom-full left-0 z-30 mb-1.5 w-[160px] overflow-hidden rounded-xl border border-[#ececef] bg-white shadow-xl dark:border-white/10 dark:bg-gray-900">
                  {(['craft', 'plan', 'ask'] as const).map((m) => (
                    <button
                      key={m}
                      type="button"
                      onClick={() => { setMode(m); setModeOpen(false) }}
                      className={cn(
                        'flex w-full items-center gap-2 px-3 py-2.5 text-[13px] hover:bg-[#f3f3f5] dark:hover:bg-white/8',
                        mode === m ? 'text-[#2f6fdd] font-medium' : 'text-[#111827] dark:text-white',
                      )}
                    >
                      {mode === m && <Check className="w-3.5 h-3.5" />}
                      <span className={mode !== m ? 'ml-[22px]' : ''}>{m === 'craft' ? 'Max 模式' : m === 'plan' ? 'Plan 模式' : 'Ask 模式'}</span>
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* 技能选择器 */}
            <div ref={skillRef} className="relative">
              <button
                type="button"
                onClick={() => setSkillOpen(!skillOpen)}
                className="flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-[12px] font-medium text-[#697386] hover:bg-gray-50 dark:hover:bg-gray-800"
              >
                <Wrench className="w-3.5 h-3.5" />
                技能
              </button>
              {skillOpen && (
                <div className="absolute bottom-full left-0 z-30 mb-2 w-[318px] overflow-hidden rounded-xl border border-[#ececef] bg-white shadow-2xl dark:border-white/10 dark:bg-gray-900">
                  <div className="p-3 pb-2">
                    <div className="flex h-9 items-center gap-2 rounded-lg border border-[#2f6fdd] px-2.5">
                      <Search className="h-4 w-4 text-[#697386]" />
                      <input
                        value={skillSearch}
                        onChange={(e) => setSkillSearch(e.target.value)}
                        placeholder="搜索技能"
                        className="min-w-0 flex-1 bg-transparent text-[13px] outline-none placeholder:text-[#8a8a8a]"
                      />
                    </div>
                  </div>
                  <div className="max-h-[258px] overflow-y-auto px-2 pb-2">
                    {visibleSkills.map((item, index) => (
                      <button
                        key={`${item.source}-${item.name}-${index}`}
                        type="button"
                        onClick={() => applySkill(item.name)}
                        className="flex w-full items-start gap-2 rounded-lg px-2 py-2 text-left hover:bg-[#f3f3f5] dark:hover:bg-white/8"
                      >
                        <Wrench className="mt-0.5 h-4 w-4 shrink-0 text-[#8a8a8a]" />
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-[14px] font-medium text-[#111827] dark:text-white">{item.name}</span>
                          <span className="mt-0.5 block truncate text-[12px] text-[#8a8a8a]">{item.description}</span>
                        </span>
                        <span className={cn(
                          'mt-0.5 shrink-0 rounded px-1.5 py-0.5 text-[11px]',
                          item.source === 'user' ? 'bg-orange-50 text-orange-600' : 'bg-blue-50 text-blue-600'
                        )}>
                          {item.source}
                        </span>
                      </button>
                    ))}
                    {visibleSkills.length === 0 && (
                      <div className="px-3 py-6 text-center text-[13px] text-[#8a8a8a]">暂无匹配技能</div>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={() => { setSkillOpen(false); onSkillMarket?.() }}
                    className="flex w-full items-center justify-between border-t border-[#ececef] px-4 py-3 text-left text-[14px] text-[#111827] hover:bg-[#f8f8f9] dark:border-white/10 dark:text-white dark:hover:bg-white/8"
                  >
                    管理技能
                    <ChevronRight className="h-4 w-4 text-[#8a8a8a]" />
                  </button>
                </div>
              )}
            </div>
          </div>

          {/* 右侧：图片计数 + 语音 + 发送 */}
          <div className="flex items-center gap-1.5">
            {images.length > 0 && (
              <span className="flex items-center gap-1 text-[11px] text-orange-500 font-medium px-2 py-1 rounded bg-orange-50 dark:bg-orange-900/20">
                <ImageIcon className="w-3 h-3" />
                {images.length} 张图片
              </span>
            )}
            <VoiceInput onTranscript={(t) => setText((prev) => prev + t)} />
            <button
              type="button"
              onClick={handleSend}
              disabled={!canSend || disabled}
              className="lx-send-btn"
              title="发送"
              aria-label="发送消息"
            >
              <ArrowUp className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}