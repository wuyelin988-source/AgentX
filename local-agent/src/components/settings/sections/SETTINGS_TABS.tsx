import { SlidersHorizontal, UserCircle, MessageCircle, Brain, Activity, Lock, Sparkles, MessageSquareText, Info, type LucideIcon } from 'lucide-react'

export interface SettingsTab {
  id: string
  label: string
  icon: LucideIcon
}

export const SETTINGS_TABS: SettingsTab[] = [
  { id: 'general', label: '通用', icon: SlidersHorizontal },
  { id: 'profile', label: '个人信息', icon: UserCircle },
  { id: 'channels', label: '频道', icon: MessageCircle },
  { id: 'memory', label: '记忆', icon: Brain },
  { id: 'diagnostics', label: '诊断', icon: Activity },
  { id: 'privacy', label: '数据与隐私', icon: Lock },
  { id: 'points', label: '灵点详情', icon: Sparkles },
  { id: 'feedback', label: '提交反馈', icon: MessageSquareText },
  { id: 'about', label: '关于我们', icon: Info },
]