import { create } from 'zustand'

const FALLBACK_BACKEND_URL = 'http://127.0.0.1:18722'

async function getBackendUrlSafe() {
  return await window.electronAPI?.app?.getBackendUrl?.() || FALLBACK_BACKEND_URL
}

interface TaskPanelStore {
  steps: TaskStep[]
  artifacts: Artifact[]
  currentTaskId: string | null
  previewFile: Artifact | null
  ws: WebSocket | null
  connect: (taskId: string) => Promise<void>
  disconnect: () => void
  setPreview: (file: Artifact | null) => void
  clear: () => void
}

export const useTaskPanelStore = create<TaskPanelStore>((set, get) => ({
  steps: [],
  artifacts: [],
  currentTaskId: null,
  previewFile: null,
  ws: null,

  connect: async (taskId) => {
    get().disconnect()
    const url = await getBackendUrlSafe()
    const wsUrl = url.replace('http', 'ws') + `/ws/${taskId}`
    try {
      const ws = new WebSocket(wsUrl)
      ws.onmessage = (event) => {
        const msg = JSON.parse(event.data)
        if (msg.type === 'step_update') {
          const step = msg.data as TaskStep
          set((s) => {
            const idx = s.steps.findIndex((st) => st.stepId === step.stepId)
            const steps = [...s.steps]
            if (idx >= 0) steps[idx] = step
            else steps.push(step)
            const artifacts = [...s.artifacts]
            if (step.artifacts) {
              for (const a of step.artifacts) {
                if (!artifacts.find((x) => x.path === a.path)) artifacts.push(a)
              }
            }
            return { steps, artifacts }
          })
        } else if (msg.type === 'task_complete') {
          if (msg.data.allArtifacts) set({ artifacts: msg.data.allArtifacts })
        } else if (msg.type === 'error') {
          const taskId = get().currentTaskId || 'unknown'
          set((s) => ({
            steps: [...s.steps, { taskId, stepId: `err_${Date.now()}`, type: 'error', status: 'failed' as const, title: msg.data?.message || '任务出错', timestamp: Date.now() }],
          }))
        }
      }
      ws.onerror = () => get().disconnect()
      set({ ws, currentTaskId: taskId, steps: [], artifacts: [] })
    } catch {
      set({ currentTaskId: taskId, steps: [], artifacts: [] })
    }
  },

  disconnect: () => { get().ws?.close(); set({ ws: null }) },
  setPreview: (file) => set({ previewFile: file }),
  clear: () => set({ steps: [], artifacts: [], currentTaskId: null, previewFile: null }),
}))