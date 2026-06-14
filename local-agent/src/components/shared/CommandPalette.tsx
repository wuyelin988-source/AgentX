import { useState, useEffect, useRef } from 'react'
import {Search, MessageSquare, FileText, Hash, Wrench, Zap} from 'lucide-react'
import { useConversationStore, useSkillsStore } from '@/stores'

interface Props {
  open: boolean
  onClose: () => void
  onOpenToolbox?: () => void
  onOpenDesktopControl?: () => void
  onOpenSettings?: () => void
  onSetMode?: (mode: 'craft' | 'plan' | 'ask' | 'research') => void
  }

export function CommandPalette({ open, onClose, onOpenToolbox, onOpenDesktopControl, onOpenSettings, onSetMode }: Props) {
  const [query, setQuery] = useState('')
  const [selectedIndex, setSelectedIndex] = useState(0)
  const inputRef = useRef<HTMLInputElement>(null)
  const conversations = useConversationStore((s) => s.conversations)
  const createConversation = useConversationStore((s) => s.createConversation)
  const selectConversation = useConversationStore((s) => s.selectConversation)
  const skills = useSkillsStore((s) => s.skills)

  useEffect(() => {
    if (open) {
      setQuery('')
      setSelectedIndex(0)
      setTimeout(() => inputRef.current?.focus(), 50)
    }
  }, [open])

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (!open) return
      if (e.ctrlKey && e.shiftKey && e.key === 'K') {
        e.preventDefault()
        onClose()
        return
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [open, onClose])

  if (!open) return null

  const lowerQuery = query.toLowerCase()
  const filteredConversations = query
    ? conversations.filter((c) => c.title.toLowerCase().includes(lowerQuery))
    : conversations.slice(0, 5)
  const filteredSkills = query
    ? skills.filter((s) => s.name.toLowerCase().includes(lowerQuery) || (s.description || '').toLowerCase().includes(lowerQuery))
    : skills.slice(0, 5)

  const modeActions = [
    { id: 'mode-craft', type: 'action' as const, label: '切换到 Max 模式', desc: '直接执行任务', action: () => { onSetMode?.('craft'); onClose() } },
    { id: 'mode-ask', type: 'action' as const, label: '切换到 Pro 模式', desc: '仅问答，不执行工具', action: () => { onSetMode?.('ask'); onClose() } },
    { id: 'mode-research', type: 'action' as const, label: '切换到 Research 模式', desc: '深度调研', action: () => { onSetMode?.('research'); onClose() } },
    { id: 'mode-plan', type: 'action' as const, label: '切换到 Plan 模式', desc: '仅制定计划', action: () => { onSetMode?.('plan'); onClose() } },
  ]

  const toolActions = [
    { id: 'open-toolbox', type: 'action' as const, label: '打开工具箱', desc: 'Ctrl+Shift+T', action: () => { onClose(); setTimeout(() => onOpenToolbox?.(), 50) } },
    { id: 'open-desktop', type: 'action' as const, label: '桌面控制', desc: 'Ctrl+Shift+D', action: () => { onClose(); setTimeout(() => onOpenDesktopControl?.(), 50) } },
    { id: 'open-settings', type: 'action' as const, label: '设置', desc: '系统配置', action: () => { onClose(); setTimeout(() => onOpenSettings?.(), 50) } },
  ]

  const items: { id: string; type: 'action' | 'conversation' | 'skill' | 'mode' | 'tool'; label: string; desc: string; action: () => void }[] = [
    { id: 'new-conv', type: 'action', label: '新建对话', desc: '创建一个空白对话', action: async () => { const c = await createConversation(); selectConversation(c.id); onClose() } },
    ...toolActions,
    ...modeActions,
    ...filteredConversations.map((c) => ({ id: `conv-${c.id}`, type: 'conversation' as const, label: c.title, desc: '对话', action: () => { selectConversation(c.id); onClose() } })),
    ...filteredSkills.map((s) => ({ id: `skill-${s.name}`, type: 'skill' as const, label: s.name, desc: (s.description || '').slice(0, 60), action: async () => { const c = await createConversation(); selectConversation(c.id); onClose() } })),
  ]

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); setSelectedIndex((i) => Math.min(i + 1, items.length - 1)) }
    if (e.key === 'ArrowUp') { e.preventDefault(); setSelectedIndex((i) => Math.max(i - 1, 0)) }
    if (e.key === 'Enter') { items[selectedIndex]?.action() }
    if (e.key === 'Escape') onClose()
  }

  return (
    <div className="fixed inset-0 z-[60] flex items-start justify-center pt-[15vh]" onClick={onClose}>
      <div className="absolute inset-0 bg-black/60" />
      <div className="relative w-[560px] bg-card border border-border rounded-xl shadow-2xl overflow-hidden z-10" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center gap-3 px-4 py-3 border-b border-border">
          <Search className="w-4 h-4 text-muted-foreground" aria-hidden />
          <label htmlFor="command-palette-search" className="sr-only">
            搜索对话与技能
          </label>
          <input
            id="command-palette-search"
            ref={inputRef}
            value={query}
            onChange={(e) => { setQuery(e.target.value); setSelectedIndex(0) }}
            onKeyDown={handleKeyDown}
            placeholder="搜索对话、技能... (Ctrl+N 新建, Esc 关闭)"
            title="搜索对话与技能"
            aria-label="搜索对话与技能"
            className="flex-1 bg-transparent text-sm outline-none placeholder:text-muted-foreground"
          />
        </div>
        <div className="max-h-[320px] overflow-y-auto p-2">
          {items.length === 0 ? (
            <div className="py-8 text-center text-sm text-muted-foreground">无匹配结果</div>
          ) : (
            items.map((item, idx) => (
              <button
                key={item.id}
                onClick={item.action}
                className={`flex items-center gap-3 w-full px-3 py-2.5 text-sm rounded-lg text-left ${
                  idx === selectedIndex ? 'bg-primary/10 text-primary' : 'hover:bg-muted'
                }`}
              >
                {item.type === 'action' && <MessageSquare className="w-4 h-4 text-primary" />}
                {item.type === 'conversation' && <Hash className="w-4 h-4 text-muted-foreground" />}
                {item.type === 'skill' && <FileText className="w-4 h-4 text-muted-foreground" />}
                {item.type === 'mode' && <Zap className="w-4 h-4 text-orange-400" />}
                {item.type === 'tool' && <Wrench className="w-4 h-4 text-blue-400" />}
                <span className="flex-1">{item.label}</span>
                <span className="text-xs text-muted-foreground">{item.desc}</span>
              </button>
            ))
          )}
        </div>
        <div className="flex gap-4 px-4 py-2 border-t border-border text-xs text-muted-foreground">
          <span>↑↓ 导航</span>
          <span>Enter 选择</span>
          <span>Esc 关闭</span>
        </div>
      </div>
    </div>
  )
}

export default CommandPalette
