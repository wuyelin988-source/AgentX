/// <reference types="vite/client" />

interface ElectronAPI {
  window: {
    minimize: () => Promise<void>
    maximize: () => Promise<void>
    close: () => Promise<void>
    isMaximized: () => Promise<boolean>
  }
  app: {
    getBackendUrl: () => Promise<string>
    getBackendStatus: () => Promise<{ ok: boolean; running: boolean; message: string; backendPath?: string; pythonCommand?: string; pid?: number; lastError?: string; updatedAt: string }>
    getAgentDir: () => Promise<string>
    getWorkDir: () => Promise<string>
    setWorkDir: (workDir: string) => Promise<string>
    getDrives: () => Promise<string[]>
    selectWorkDir: () => Promise<string | null>
    openPath: (filePath: string) => Promise<string>
    openExternal: (url: string) => Promise<void>
    openWpsLogin: () => Promise<{ ok: boolean; message: string; sidLength?: number }>
    restartBackend: () => Promise<void>
  }
  db: {
    getConversations: () => Promise<Conversation[]>
    getConversation: (id: string) => Promise<Conversation | undefined>
    createConversation: (data: Partial<Conversation>) => Promise<Conversation>
    updateConversation: (id: string, data: Partial<Conversation>) => Promise<Conversation>
    deleteConversation: (id: string) => Promise<boolean>
    getMessages: (conversationId: string) => Promise<Message[]>
    createMessage: (data: Partial<Message>) => Promise<Message>
    getSettings: () => Promise<Record<string, string>>
    setSetting: (key: string, value: string) => Promise<boolean>
    getSkills: () => Promise<unknown[]>
    upsertSkill: (data: Record<string, unknown>) => Promise<boolean>
    deleteSkill: (name: string) => Promise<boolean>
    getModelConfigs: () => Promise<ModelConfig[]>
    saveModelConfig: (data: Partial<ModelConfig>) => Promise<ModelConfig>
    deleteModelConfig: (id: string) => Promise<boolean>
  }
  keys: {
    save: (provider: string, key: string) => Promise<boolean>
    get: (provider: string) => Promise<string | null>
    delete: (provider: string) => Promise<boolean>
    has: (provider: string) => Promise<boolean>
  }
  fs: {
    readFile: (filePath: string) => Promise<string>
    writeFile: (filePath: string, content: string) => Promise<boolean>
    selectFiles: () => Promise<string[]>
    copyToWorkspace: (sourcePath: string) => Promise<string>
    artifactHistory: (filePath: string) => Promise<{name: string; path: string; size: number; mtime: number}[]>
    restoreArtifact: (historyPath: string, targetPath: string) => Promise<boolean>
    listDir: (dirPath?: string) => Promise<{ name: string; path: string; isDirectory: boolean }[]>
  }
}

interface Window {
  electronAPI: ElectronAPI
}

interface Conversation {
  id: string
  title: string
  model_id: string
  model_name: string
  mode: 'craft' | 'plan' | 'ask' | 'research'
  created_at: number
  updated_at: number
}

interface Message {
  id: string
  conversation_id: string
  role: 'user' | 'assistant' | 'system'
  content: string
  tokens_used: number
  created_at: number
}

interface ModelConfig {
  id: string
  name: string
  provider: string
  base_url: string
  model_id: string
  api_key?: string
  enabled: number
  is_local: number
  sort_order: number
  created_at: number
}

interface TaskStep {
  taskId: string
  stepId: string
  type: string
  status: 'pending' | 'running' | 'completed' | 'failed' | 'cancelled'
  title: string
  detail?: string
  content?: string
  tool?: string
  tool_result?: string
  arguments?: Record<string, unknown>
  artifacts?: Artifact[]
  panelRelevant?: boolean
  error?: string
  duration?: number
  timestamp: number
}

interface Artifact {
  name: string
  path: string
  type: string
  size: string | number
  preview?: string
  url?: string
  step_id?: string
  taskId?: string
  stepId?: string
}
