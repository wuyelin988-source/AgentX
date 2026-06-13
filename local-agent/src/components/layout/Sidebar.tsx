import {
  Wrench,
  Plus,
  Zap,
  Clock,
  Settings,
  Layers,
  MessageCircle,
  Trash2,
  ChevronDown,
  ChevronRight,
  ArrowUpRight,
  Sparkles,
  UserCircle,
  LogOut,
  Check,
  Search,
  X,
} from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useConversationStore } from '@/stores'
import { groupConversationsByDate, cn, formatTime } from '@/lib/utils'
import mascotImg from '@/assets/home-mascot.png'

interface SidebarProps {
  onSettings?: () => void
  onSkillMarket?: () => void
  onCron?: () => void
  onToolbox?: () => void
}

const NAV_ITEMS = [
  { id: 'skills', label: '技能', icon: Zap, action: 'skills' as const },
  { id: 'schedule', label: '定时任务', icon: Clock, action: 'cron' as const },
  { id: 'market', label: '灵感市集', icon: Layers, action: 'market' as const },
  { id: 'channel', label: '频道', icon: MessageCircle, action: 'noop' as const },
  { id: 'toolbox', label: '工具箱', icon: Wrench, action: 'toolbox' as const },
]

export function Sidebar({ onSettings, onSkillMarket, onCron, onToolbox }: SidebarProps) {
  const createConversation = useConversationStore((s) => s.createConversation)
  const conversations = useConversationStore((s) => s.conversations)
  const currentId = useConversationStore((s) => s.currentId)
  const selectConversation = useConversationStore((s) => s.selectConversation)
  const deleteConversation = useConversationStore((s) => s.deleteConversation)

  const [historyOpen, setHistoryOpen] = useState(false)
  const [hoverConvId, setHoverConvId] = useState<string | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [accountOpen, setAccountOpen] = useState(false)
  const [deleteConfirmId, setDeleteConfirmId] = useState<string | null>(null)
  const accountRef = useRef<HTMLDivElement>(null)

  const filteredConversations = searchQuery
    ? conversations.filter((c) => c.title.toLowerCase().includes(searchQuery.toLowerCase()))
    : conversations
  const groups = groupConversationsByDate(filteredConversations)

  const handleNav = (action: (typeof NAV_ITEMS)[number]['action']) => {
    if (action === 'skills') onSkillMarket?.()
    if (action === 'market') onSkillMarket?.()
    if (action === 'cron') onCron?.()
    if (action === 'toolbox') onToolbox?.()
  }

  useEffect(() => {
    const onClick = (e: MouseEvent) => {
      if (accountRef.current && !accountRef.current.contains(e.target as Node)) {
        setAccountOpen(false)
      }
    }
    document.addEventListener('mousedown', onClick)
    return () => document.removeEventListener('mousedown', onClick)
  }, [])

  return (
    <aside className="relative flex flex-col h-full w-[220px] min-w-[220px] bg-[hsl(var(--sidebar-bg))] shrink-0 select-none">
      {/* Logo + Brand */}
      <div className="flex items-center gap-2 px-4 pt-5 pb-4">
        <img src={mascotImg} alt="Agent X" className="w-8 h-8 rounded-lg object-cover" draggable={false} />
        <span className="font-semibold text-gray-900 dark:text-gray-100 text-[15px] tracking-tight">Agent X</span>
      </div>

      {/* New Chat Button */}
      <div className="px-3 pb-3">
        <button
          type="button"
          onClick={() => { void createConversation() }}
          className="w-full flex items-center justify-center gap-2 py-2.5 rounded-xl text-[13px] font-medium text-gray-800 dark:text-gray-200 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 shadow-sm hover:shadow hover:border-gray-300 dark:hover:border-gray-600 transition-all active:scale-[0.98]"
        >
          <Plus className="w-4 h-4" />
          开启新会话
        </button>
      </div>

      {/* Nav Items — with right arrows (LingXi style) */}
      <nav className="px-2 space-y-0.5 mb-1">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => handleNav(item.action)}
              className="w-full flex items-center gap-2.5 px-3 py-[7px] rounded-lg text-[13px] text-gray-600 dark:text-gray-400 hover:bg-[hsl(var(--sidebar-hover))] hover:text-gray-900 dark:hover:text-gray-200 transition-colors"
            >
              <Icon className="w-4 h-4 opacity-50" />
              <span className="flex-1 text-left">{item.label}</span>
              <ArrowUpRight className="w-3 h-3 opacity-30" />
            </button>
          )
        })}
      </nav>

      {/* Divider */}
      <div className="mx-3 border-t border-gray-200/50 dark:border-gray-700/50 my-1" />

      {/* "历史会话" entry — click to expand */}
      <div className="px-2">
        <button
          type="button"
          onClick={() => setHistoryOpen(!historyOpen)}
          className="w-full flex items-center gap-2.5 px-3 py-[7px] rounded-lg text-[13px] text-gray-600 dark:text-gray-400 hover:bg-[hsl(var(--sidebar-hover))] hover:text-gray-900 dark:hover:text-gray-200 transition-colors"
        >
          {historyOpen ? <ChevronDown className="w-3.5 h-3.5 opacity-40" /> : <ChevronRight className="w-3.5 h-3.5 opacity-40" />}
          <span className="flex-1 text-left">历史会话</span>
          <ArrowUpRight className="w-3 h-3 opacity-30" />
        </button>
      </div>

      {/* Conversation search — visible when history is expanded */}
      {/* History panel — flex column to fill remaining space */}
      {historyOpen && (
        <div className="flex flex-col flex-1 min-h-0 overflow-hidden">
        <div className="px-3 pt-2 pb-1 shrink-0">
          <div className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-gray-50 dark:bg-gray-800/50 border border-gray-100 dark:border-gray-700/50">
            <Search className="w-3 h-3 text-gray-400 shrink-0" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="搜索对话..."
              className="flex-1 bg-transparent text-xs outline-none text-gray-600 dark:text-gray-400 placeholder-gray-300 dark:placeholder-gray-600"
            />
            {searchQuery && (
              <button
                type="button"
                onClick={() => setSearchQuery('')}
                className="p-0.5 rounded text-gray-300 hover:text-gray-500 dark:text-gray-600 dark:hover:text-gray-400"
              >
                <X className="w-2.5 h-2.5" />
              </button>
            )}
          </div>
        </div>

      {/* Conversation History */}
        <div className="flex-1 overflow-y-auto px-1 min-h-0 mt-1">
          <div className="space-y-0.5 pb-2">
            {groups.map((group) => (
              <div key={group.label}>
                <div className="px-3 py-1 text-[10px] font-medium text-gray-400 dark:text-gray-500">
                  {group.label}
                </div>
                {group.items.map((conv) => (
                  <div
                    key={conv.id}
                    className={cn(
                      'lx-conv-item group relative flex items-center gap-2 px-2.5 py-[7px] mx-1',
                      currentId === conv.id && 'active'
                    )}
                    onClick={() => selectConversation(conv.id)}
                    onMouseEnter={() => setHoverConvId(conv.id)}
                    onMouseLeave={() => setHoverConvId(null)}
                  >
                    <Sparkles className="w-3.5 h-3.5 text-gray-300 dark:text-gray-600 shrink-0" />
                    <span className={cn(
                      'flex-1 truncate text-[13px]',
                      currentId === conv.id
                        ? 'text-gray-900 dark:text-gray-100 font-medium'
                        : 'text-gray-600 dark:text-gray-400'
                    )}>
                      {conv.title}
                    </span>
                    <span className="text-[10px] text-gray-300 dark:text-gray-600 shrink-0">
                      {formatTime(conv.updated_at)}
                    </span>
                    <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation()
                          setDeleteConfirmId(conv.id)
                        }}
                        className={cn(
                          "p-0.5 rounded transition-colors shrink-0",
                          hoverConvId === conv.id
                            ? "text-gray-400 hover:text-red-500 dark:text-gray-500 dark:hover:text-red-400"
                            : "text-transparent hover:text-gray-400"
                        )}
                        title="删除对话"
                        aria-label="删除对话"
                      >
                        <Trash2 className="w-3 h-3" />
                      </button>
                    {deleteConfirmId === conv.id && (
                      <div
                        className="absolute right-1 top-full mt-1 z-50 bg-white dark:bg-gray-800 shadow-lg rounded-lg p-3 border border-gray-200 dark:border-gray-700 w-48"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <p className="text-xs text-gray-700 dark:text-gray-300 mb-2">确定删除这条对话吗？</p>
                        <div className="flex gap-2">
                          <button
                            onClick={(e) => {
                              e.stopPropagation()
                              void deleteConversation(conv.id)
                              setDeleteConfirmId(null)
                            }}
                            className="flex-1 text-xs bg-red-500 text-white rounded px-2 py-1 hover:bg-red-600 transition-colors"
                          >
                            删除
                          </button>
                          <button
                            onClick={(e) => {
                              e.stopPropagation()
                              setDeleteConfirmId(null)
                            }}
                            className="flex-1 text-xs bg-gray-100 dark:bg-gray-700 text-gray-600 dark:text-gray-400 rounded px-2 py-1 hover:bg-gray-200 transition-colors"
                          >
                            取消
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            ))}
            {conversations.length === 0 && (
              <div className="px-3 py-6 text-center text-[12px] text-gray-300 dark:text-gray-600">
                暂无对话记录
              </div>
            )}
          </div>
        </div>
        </div>
      )}

      {/* Spacer if history closed */}
      {!historyOpen && <div className="flex-1" />}

      {/* Bottom: User info + Settings — LingXi style */}
      <div ref={accountRef} className="relative shrink-0 px-3 py-3 border-t border-gray-200/50 dark:border-gray-700/50">
        {accountOpen && (
          <div className="absolute bottom-[58px] left-3 z-40 w-[272px] rounded-xl border border-gray-100 bg-white p-2 shadow-[0_12px_40px_rgba(15,23,42,0.14)] dark:border-gray-800 dark:bg-gray-900">
            <div className="mb-1 flex items-center justify-between px-2 py-1.5 text-[12px] text-gray-500 dark:text-gray-400">
              <span>切换账号</span>
              <button
                type="button"
                className="flex items-center gap-1 rounded-md px-1.5 py-0.5 hover:bg-gray-50 dark:hover:bg-white/8"
                title="退出本地账号"
                aria-label="退出本地账号"
              >
                <LogOut className="h-3.5 w-3.5" />
                退出账号
              </button>
            </div>

            <button
              type="button"
              className="flex w-full items-center gap-3 rounded-lg bg-[#f4f1ff] px-2.5 py-2.5 text-left dark:bg-violet-500/10"
            >
              <div className="relative h-9 w-9 shrink-0">
                <div className="flex h-9 w-9 items-center justify-center overflow-hidden rounded-full bg-gray-100 ring-2 ring-[#6f5cff] dark:bg-gray-800">
                  <UserCircle className="h-7 w-7 text-gray-500 dark:text-gray-300" />
                </div>
                <span className="absolute -bottom-0.5 -right-0.5 rounded-full bg-[#6f5cff] px-1 text-[9px] leading-3 text-white">正</span>
              </div>
              <div className="min-w-0 flex-1">
                <p className="truncate text-[14px] font-medium text-gray-900 dark:text-gray-100">本地用户</p>
                <p className="truncate text-[12px] text-gray-500 dark:text-gray-400">Agent X 本地桌面端</p>
              </div>
              <Check className="h-4 w-4 shrink-0 text-[#6f5cff]" />
            </button>

            <button
              type="button"
              className="mt-2 flex w-full items-center gap-3 rounded-lg px-2.5 py-2 text-left hover:bg-gray-50 dark:hover:bg-white/8"
              title="登录其他账号"
              aria-label="登录其他账号"
            >
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-dashed border-gray-300 text-gray-500 dark:border-gray-700 dark:text-gray-400">
                <Plus className="h-4 w-4" />
              </span>
              <span className="text-[13px] text-gray-700 dark:text-gray-300">登录其他账号</span>
            </button>
          </div>
        )}

        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={() => setAccountOpen((v) => !v)}
            className="flex min-w-0 flex-1 items-center gap-2 rounded-lg text-left hover:bg-[hsl(var(--sidebar-hover))]"
            title="切换账号"
            aria-label="切换账号"
          >
            <div className="w-7 h-7 rounded-full bg-gray-200 dark:bg-gray-700 flex items-center justify-center shrink-0 overflow-hidden">
              <UserCircle className="w-5 h-5 text-gray-500 dark:text-gray-300" />
            </div>
            <div className="min-w-0 flex-1">
              <p className="truncate text-[12px] font-medium text-gray-700 dark:text-gray-300">本地用户</p>
            </div>
          </button>
          <div className="flex h-7 shrink-0 items-center gap-1 rounded-full bg-white px-2 text-[12px] text-gray-700 shadow-sm ring-1 ring-gray-200/70 dark:bg-gray-800 dark:text-gray-300 dark:ring-gray-700">
            <Sparkles className="h-3.5 w-3.5 text-gray-500 dark:text-gray-400" />
            <span>617</span>
          </div>
          <button
            type="button"
            onClick={onSettings}
            className="p-1.5 rounded-lg text-gray-400 dark:text-gray-500 hover:bg-[hsl(var(--sidebar-hover))] hover:text-gray-700 dark:hover:text-gray-300 transition-colors"
            title="设置"
            aria-label="打开设置"
          >
            <Settings className="w-4 h-4" />
          </button>
        </div>
      </div>
    </aside>
  )
}
