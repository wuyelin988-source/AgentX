import { create } from 'zustand'

type FeedbackValue = 'up' | 'down' | null

interface FeedbackStore {
  map: Record<string, FeedbackValue>
  load: () => Promise<void>
  get: (messageId: string) => FeedbackValue
  set: (messageId: string, value: FeedbackValue) => Promise<void>
}

export const useFeedbackStore = create<FeedbackStore>((set, get) => ({
  map: {},

  load: async () => {
    if (!window.electronAPI) return
    const settings = await window.electronAPI.db.getSettings()
    try {
      const map = JSON.parse(settings.message_feedback || '{}')
      set({ map })
    } catch {
      set({ map: {} })
    }
  },

  get: (messageId) => get().map[messageId] ?? null,

  set: async (messageId, value) => {
    const map = { ...get().map }
    if (value === null) delete map[messageId]
    else map[messageId] = value
    set({ map })
    await window.electronAPI?.db.setSetting('message_feedback', JSON.stringify(map))
  },
}))
