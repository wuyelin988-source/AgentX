import React, { Suspense, useEffect, useState } from 'react'
import { TitleBar } from '@/components/layout/TitleBar'
import { Sidebar } from '@/components/layout/Sidebar'
import { ChatArea } from '@/components/chat/ChatArea'
import { TaskPanel } from '@/components/task-panel/TaskPanel'
    const SettingsDialog = React.lazy(() => import('@/components/settings/SettingsDialog'))
    const CommandPalette = React.lazy(() => import('@/components/shared/CommandPalette'))
    const SkillMarket = React.lazy(() => import('@/components/shared/SkillMarket'))
    const CronDialog = React.lazy(() => import('@/components/shared/CronDialog'))
    const ShortcutsCheatsheet = React.lazy(() => import('@/components/shared/ShortcutsCheatsheet'))
    const DesktopControl = React.lazy(() => import('@/components/desktop/DesktopControl'))
    const ToolPanelDialog = React.lazy(() => import('@/components/tools/ToolPanelDialog'))
import {
  useConversationStore,
  useModelStore,
  useSettingsStore,
  useSkillsStore,
  useTaskPanelStore,
} from '@/stores'
import { initApi } from '@/lib/api'
import { applyTheme, watchSystemTheme } from '@/lib/theme'
import {FolderOpen, Monitor} from 'lucide-react'
import { ErrorBoundary } from '@/components/shared/ErrorBoundary'
import { cn } from '@/lib/utils'

export default function App() {
  const loadConversations = useConversationStore((s) => s.loadConversations)
  const loadModels = useModelStore((s) => s.loadModels)
  const loadSettings = useSettingsStore((s) => s.load)
  const loadSkills = useSkillsStore((s) => s.load)
  const theme = useSettingsStore((s) => s.theme)
  const setMode = useSettingsStore((s) => s.setMode)
  const streaming = useConversationStore((s) => s.streaming)
  const steps = useTaskPanelStore((s) => s.steps)
  const artifacts = useTaskPanelStore((s) => s.artifacts)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [commandOpen, setCommandOpen] = useState(false)
  const [skillMarketOpen, setSkillMarketOpen] = useState(false)
  const [cronOpen, setCronOpen] = useState(false)
  const [shortcutsOpen, setShortcutsOpen] = useState(false)
  const [desktopControlOpen, setDesktopControlOpen] = useState(false)
  const [toolboxOpen, setToolboxOpen] = useState(false)
  const [taskPanelTab, setTaskPanelTab] = useState<'files' | 'artifacts' | null>(null)

  useEffect(() => {
    initApi().then(async () => {
      await loadSettings()
      applyTheme(useSettingsStore.getState().theme)
      loadModels()
      await loadConversations()
      // 自动恢复上次活跃的对话
      const store = useConversationStore.getState()
      if (!store.currentId && store.conversations.length > 0) {
        const lastConvId = localStorage.getItem('agentx_last_conv_id')
        const targetId = lastConvId && store.conversations.some(c => c.id === lastConvId)
          ? lastConvId : store.conversations[0].id
        await useConversationStore.getState().selectConversation(targetId)
      }
      loadSkills()
    })

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.ctrlKey && e.key === 'n') {
        e.preventDefault()
        useConversationStore.getState().createConversation()
      }
      if (e.ctrlKey && e.shiftKey && e.key === 'K') {
        e.preventDefault()
        setCommandOpen((v) => !v)
      }
      if (e.ctrlKey && e.key === '/') {
        e.preventDefault()
        setShortcutsOpen((v) => !v)
      }
      if (e.ctrlKey && e.shiftKey && e.key === 'D') {
        e.preventDefault()
        setDesktopControlOpen((v) => !v)
      }
      if (e.ctrlKey && e.shiftKey && e.key === 'T') {
        e.preventDefault()
        setToolboxOpen((v) => !v)
      }
      if (e.ctrlKey && e.key === 'b') {
        e.preventDefault()
        setTaskPanelTab((v) => v ? null : 'artifacts')
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [])

  useEffect(() => {
    return watchSystemTheme(() => {
      if (useSettingsStore.getState().theme === 'system') {
        applyTheme('system')
      }
    })
  }, [])

  useEffect(() => {
    applyTheme(theme)
  }, [theme])

  const taskPanelOpen = taskPanelTab !== null
  const hasArtifactContent = artifacts.length > 0
  // 只有生成文件产物时才自动弹出，搜索/对话不占屏幕
  const hasRichTaskContent = hasArtifactContent || steps.some((step) =>
    Boolean(step.artifacts?.length)
  )
  const hasTaskContent = hasRichTaskContent

  useEffect(() => {
    if (hasTaskContent && taskPanelTab === null && streaming) {
      setTaskPanelTab('artifacts')
    }
  }, [hasTaskContent, streaming, taskPanelTab])

  return (
    <Suspense fallback={null}>
    <div className="flex flex-col h-screen overflow-hidden bg-white dark:bg-gray-950 text-foreground">
      <TitleBar />

      {/* Floating task panel toggle icons — LingXi style: always visible before window controls */}
      <div className="absolute top-0 right-[108px] z-50 flex items-center h-9 gap-0.5 pr-1">
        <button
          type="button"
          onClick={() => setTaskPanelTab(taskPanelTab === 'files' ? null : 'files')}
          className={cn(
            'relative h-7 w-7 rounded-lg flex items-center justify-center transition-all duration-150',
            taskPanelTab === 'files'
              ? 'bg-white dark:bg-gray-800 shadow-sm text-gray-600 dark:text-gray-300'
              : 'text-gray-400 dark:text-gray-500 hover:bg-black/5 dark:hover:bg-white/10 hover:text-gray-600 dark:hover:text-gray-300'
          )}
          title="任务"
          aria-label="打开任务面板"
        >
          <FolderOpen className="w-3.5 h-3.5" />
          {steps.length > 0 && (
            <span className="absolute right-1 top-1 h-1.5 w-1.5 rounded-full bg-[#5d63f0]" />
          )}
        </button>
        <button
          type="button"
          onClick={() => setTaskPanelTab(taskPanelTab === 'artifacts' ? null : 'artifacts')}
          className={cn(
            'relative h-7 w-7 rounded-lg flex items-center justify-center transition-all duration-150',
            taskPanelTab === 'artifacts'
              ? 'bg-white dark:bg-gray-800 shadow-sm text-gray-600 dark:text-gray-300'
              : 'text-gray-400 dark:text-gray-500 hover:bg-black/5 dark:hover:bg-white/10 hover:text-gray-600 dark:hover:text-gray-300'
          )}
          title="产物"
          aria-label="打开产物面板"
        >
          <Monitor className="w-3.5 h-3.5" />
          {artifacts.length > 0 && (
            <span className="absolute right-1 top-1 h-1.5 w-1.5 rounded-full bg-[#5d63f0]" />
          )}
        </button>
      </div>

      <SettingsDialog open={settingsOpen} onClose={() => setSettingsOpen(false)} />
      <CommandPalette 
            open={commandOpen} 
            onClose={() => setCommandOpen(false)}
            onOpenToolbox={() => setToolboxOpen(true)}
            onOpenDesktopControl={() => setDesktopControlOpen(true)}
            onOpenSettings={() => setSettingsOpen(true)}
            onSetMode={setMode}
          />
      <ErrorBoundary fallback={<div className="fixed inset-0 z-50 flex items-center justify-center bg-black/45"><div className="rounded-2xl bg-white p-8 shadow-2xl text-center"><h3 className="text-lg font-bold text-gray-800">技能页加载失败</h3><p className="mt-2 text-sm text-gray-500">请检查控制台错误日志</p><button className="mt-4 rounded-lg bg-blue-500 px-4 py-2 text-sm text-white" onClick={() => setSkillMarketOpen(false)}>关闭</button></div></div>}>
            <SkillMarket open={skillMarketOpen} onClose={() => setSkillMarketOpen(false)} />
          </ErrorBoundary>
      <CronDialog open={cronOpen} onClose={() => setCronOpen(false)} />
      <ShortcutsCheatsheet open={shortcutsOpen} onClose={() => setShortcutsOpen(false)} />
      <DesktopControl open={desktopControlOpen} onClose={() => setDesktopControlOpen(false)} />
      <ErrorBoundary fallback={<div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/20"><div className="rounded-2xl bg-white p-8 shadow-2xl text-center"><h3 className="text-lg font-bold text-gray-800">工具箱加载失败</h3><p className="mt-2 text-sm text-gray-500">请检查控制台错误日志</p><button className="mt-4 rounded-lg bg-blue-500 px-4 py-2 text-sm text-white" onClick={() => setToolboxOpen(false)}>关闭</button></div></div>}>
        <ToolPanelDialog open={toolboxOpen} onClose={() => setToolboxOpen(false)} />
      </ErrorBoundary>

      <div className="flex flex-1 min-h-0 pt-9">
        <ErrorBoundary fallback={<div className="w-64 p-4 text-sm text-gray-400">侧栏加载失败</div>}>
          <Sidebar
          onSettings={() => setSettingsOpen(true)}
          onSkillMarket={() => setSkillMarketOpen(true)}
          onCron={() => setCronOpen(true)}
          onToolbox={() => setToolboxOpen(true)}
        />
        </ErrorBoundary>

        <main className="flex-1 h-full flex flex-col min-w-0 relative">
          <ErrorBoundary fallback={<div className="flex-1 flex items-center justify-center text-gray-400">聊天区加载失败</div>}>
            <ChatArea
            onSettings={() => setSettingsOpen(true)}
            onSkillMarket={() => setSkillMarketOpen(true)}
            />
          </ErrorBoundary>

          {/* Right drawer task panel — LingXi style: absolute overlay, rounded card, shadow */}
          {taskPanelOpen && (
            <div
              className="lx-task-drawer absolute top-0 right-0 h-full w-[400px] z-30 pointer-events-auto"
            >
              <ErrorBoundary fallback={<div className="w-[400px] h-full p-4 text-sm text-gray-400">任务面板加载失败</div>}>
                  <TaskPanel
                initialTab={taskPanelTab}
                onClose={() => setTaskPanelTab(null)}
                />
              </ErrorBoundary>
            </div>
          )}
        </main>
      </div>
    </div>
    </Suspense>
  )
}