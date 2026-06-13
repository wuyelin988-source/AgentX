import { create } from 'zustand'
import { initApi } from '@/lib/api'
import { BUILTIN_DEEPSEEK_MODEL, pickDefaultModelId } from '@/lib/models'

const FALLBACK_BACKEND_URL = 'http://127.0.0.1:18722'

async function getBackendUrlSafe() {
  return await window.electronAPI?.app?.getBackendUrl?.() || FALLBACK_BACKEND_URL
}

interface ModelStore {
  models: ModelConfig[]
  selectedId: string | null
  ollamaModels: string[]
  loadModels: () => Promise<void>
  selectModel: (id: string) => void
  refreshOllama: () => Promise<void>
}

export const useModelStore = create<ModelStore>((set) => ({
  models: [],
  selectedId: null,
  ollamaModels: [],

  loadModels: async () => {
    for (let i = 0; i < 20; i++) {
      if (window.electronAPI) break
      await new Promise((r) => setTimeout(r, 200))
    }
    if (!window.electronAPI?.db) {
      set({ models: [BUILTIN_DEEPSEEK_MODEL], selectedId: BUILTIN_DEEPSEEK_MODEL.id })
    }
    try {
      const models = await window.electronAPI?.db?.getModelConfigs?.() || [BUILTIN_DEEPSEEK_MODEL]
      const settings = await window.electronAPI?.db?.getSettings?.() || {}
      const saved = settings.selected_model_id
      const selectedId = saved && models.some((m) => m.id === saved) ? saved : pickDefaultModelId(models)
      set({ models: models.length > 0 ? models : [BUILTIN_DEEPSEEK_MODEL], selectedId: selectedId || BUILTIN_DEEPSEEK_MODEL.id })
    } catch (e) {
      console.error('Failed to load model configs:', e)
      set({ models: [BUILTIN_DEEPSEEK_MODEL], selectedId: BUILTIN_DEEPSEEK_MODEL.id })
    }
    try {
      await initApi()
      const res = await fetch(`${await getBackendUrlSafe()}/api/models`)
      const data = await res.json()
      if (data.ollama_models) set({ ollamaModels: data.ollama_models })
    } catch {
      setTimeout(async () => {
        try {
          const res = await fetch(`${await getBackendUrlSafe()}/api/models`)
          const data = await res.json()
          if (data.ollama_models) set({ ollamaModels: data.ollama_models })
        } catch {}
      }, 3000)
    }
  },

  selectModel: (id) => {
    set({ selectedId: id })
    window.electronAPI?.db.setSetting('selected_model_id', id)
  },

  refreshOllama: async () => {
    try {
      const url = await getBackendUrlSafe()
      const res = await fetch(`${url}/api/models/ollama/refresh`)
      const data = await res.json()
      set({ ollamaModels: data.models || [] })
    } catch {}
  },
}))
