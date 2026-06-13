import { create } from 'zustand'
import { applyTheme } from '@/lib/theme'


interface SettingsStore {
  mode: 'craft' | 'plan' | 'ask' | 'research'
  theme: 'light' | 'dark' | 'system'
  workDir: string
  sidebarCollapsed: boolean
  taskPanelCollapsed: boolean
  pendingSkill: string | null
  load: () => Promise<void>
  setMode: (mode: 'craft' | 'plan' | 'ask' | 'research') => void
  setTheme: (theme: 'light' | 'dark' | 'system') => void
  toggleTheme: () => void
  toggleSidebar: () => void
  toggleTaskPanel: () => void
  setWorkDir: (workDir: string) => Promise<void>
  setPendingSkill: (name: string | null) => void
}

export const useSettingsStore = create<SettingsStore>((set, get) => ({
  mode: 'craft',
  theme: 'system',
  workDir: '',
  sidebarCollapsed: false,
  taskPanelCollapsed: true,
  pendingSkill: null,

  load: async () => {
    if (!window.electronAPI?.db) return
    const settings = await window.electronAPI.db.getSettings()
    const workDir = await window.electronAPI?.app?.getWorkDir?.() || settings.task_output_dir || 'E:\\AgentX\\workspace'
    const theme = (settings.theme as 'light' | 'dark' | 'system') || 'system'
    set({
      mode: (settings.mode as 'craft' | 'plan' | 'ask' | 'research') || 'craft',
      theme,
      workDir,
      sidebarCollapsed: settings.sidebar_collapsed === 'true',
      taskPanelCollapsed: settings.task_panel_collapsed === 'true',
    })
    applyTheme(theme)
  },

  setMode: (mode) => { set({ mode }); window.electronAPI?.db.setSetting('mode', mode) },
  setTheme: (theme) => { set({ theme }); applyTheme(theme); window.electronAPI?.db.setSetting('theme', theme) },
  toggleTheme: () => { const order: Array<'light' | 'dark' | 'system'> = ['light', 'dark', 'system']; get().setTheme(order[(order.indexOf(get().theme) + 1) % order.length]) },
  toggleSidebar: () => { const next = !get().sidebarCollapsed; set({ sidebarCollapsed: next }); window.electronAPI?.db.setSetting('sidebar_collapsed', String(next)) },
  toggleTaskPanel: () => { const next = !get().taskPanelCollapsed; set({ taskPanelCollapsed: next }); window.electronAPI?.db.setSetting('task_panel_collapsed', String(next)) },
  setWorkDir: async (workDir) => { const saved = await window.electronAPI?.app?.setWorkDir?.(workDir) || workDir; set({ workDir: saved }); window.electronAPI?.db?.setSetting('task_output_dir', saved) },
  setPendingSkill: (name) => set({ pendingSkill: name }),
}))
