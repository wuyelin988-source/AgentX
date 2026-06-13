import { create } from 'zustand'
import { getBackendUrl } from '@/lib/api'

interface SkillItem {
  name: string
  description: string
  source: string
}

interface SkillsStore {
  skills: SkillItem[]
  builtinTools: SkillItem[]
  loading: boolean
  error: string | null
  load: () => Promise<void>
  installSkill: (sourcePath: string) => Promise<void>
  deleteSkill: (name: string) => Promise<void>
}

export const useSkillsStore = create<SkillsStore>((set) => ({
  skills: [],
  builtinTools: [],
  loading: false,
  error: null,
  load: async () => {
    set({ loading: true, error: null })
    try {
      const url = getBackendUrl()
      const res = await fetch(`${url}/api/skills`)
      const data = await res.json()
      set({
        skills: (data.skills || []).map((s: any) => ({ name: String(s.name ?? ''), description: String(s.description ?? ''), source: s.source || 'file' })),
        builtinTools: (data.builtin_tools || []).map((t: any) => ({ name: String(t.name ?? ''), description: String(t.description ?? ''), source: 'builtin' })),
        loading: false,
      })
    } catch (e: any) {
      set({ skills: [], builtinTools: [], loading: false, error: e.message || '加载技能失败' })
    }
  },
  installSkill: async (sourcePath) => {
    set({ error: null })
    const url = getBackendUrl()
    const res = await fetch(`${url}/api/skills/install`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ source_path: sourcePath, target_source: 'user' }),
    })
    if (!res.ok) {
      const detail = (await res.json().catch(() => null))?.detail || '安装技能失败'
      set({ error: detail })
      throw new Error(detail)
    }
    await useSkillsStore.getState().load()
  },
  deleteSkill: async (name) => {
    set({ error: null })
    const url = getBackendUrl()
    const res = await fetch(`${url}/api/skills/${encodeURIComponent(name)}`, { method: 'DELETE' })
    if (!res.ok) {
      const detail = (await res.json().catch(() => null))?.detail || '删除技能失败'
      set({ error: detail })
      throw new Error(detail)
    }
    await window.electronAPI?.db?.deleteSkill?.(name)
    set((state) => ({ skills: state.skills.filter((skill) => skill.name !== name) }))
  },
}))
