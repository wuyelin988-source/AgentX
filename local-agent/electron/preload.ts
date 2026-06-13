/**
 * Agent X - Preload Script v2
 * Extended IPC bridge for task_steps, artifacts, skills per DEV_SPEC 7.1
 */

import { contextBridge, ipcRenderer } from 'electron'

contextBridge.exposeInMainWorld('electronAPI', {
  // ---- Database ----
  db: {
    // Conversations
    getConversations: () => ipcRenderer.invoke('db:getConversations'),
    getConversation: (id: string) => ipcRenderer.invoke('db:getConversation', id),
    createConversation: (data: Record<string, unknown>) =>
      ipcRenderer.invoke('db:createConversation', data),
    updateConversation: (id: string, data: Record<string, unknown>) =>
      ipcRenderer.invoke('db:updateConversation', id, data),
    deleteConversation: (id: string) => ipcRenderer.invoke('db:deleteConversation', id),

    // Messages
    getMessages: (conversationId: string) =>
      ipcRenderer.invoke('db:getMessages', conversationId),
    createMessage: (data: Record<string, unknown>) =>
      ipcRenderer.invoke('db:createMessage', data),

    // Task Steps (new)
    createTaskStep: (data: Record<string, unknown>) =>
      ipcRenderer.invoke('db:createTaskStep', data),
    getTaskSteps: (conversationId: string) =>
      ipcRenderer.invoke('db:getTaskSteps', conversationId),

    // Artifacts (new)
    createArtifact: (data: Record<string, unknown>) =>
      ipcRenderer.invoke('db:createArtifact', data),
    getArtifacts: (conversationId: string) =>
      ipcRenderer.invoke('db:getArtifacts', conversationId),

    // Settings
    getSettings: () => ipcRenderer.invoke('db:getSettings'),
    setSetting: (key: string, value: string) =>
      ipcRenderer.invoke('db:setSetting', key, value),

    // Model Configs
    getModelConfigs: () => ipcRenderer.invoke('db:getModelConfigs'),
    saveModelConfig: (data: Record<string, unknown>) =>
      ipcRenderer.invoke('db:saveModelConfig', data),
    deleteModelConfig: (id: string) => ipcRenderer.invoke('db:deleteModelConfig', id),

    // Skills (new)
    getSkills: () => ipcRenderer.invoke('db:getSkills'),
    upsertSkill: (data: Record<string, unknown>) =>
      ipcRenderer.invoke('db:upsertSkill', data),
    deleteSkill: (name: string) => ipcRenderer.invoke('db:deleteSkill', name),
  },

  // ---- File System ----
  fs: {
    selectFiles: () => ipcRenderer.invoke('fs:selectFiles'),
    copyToWorkspace: (sourcePath: string) =>
      ipcRenderer.invoke('fs:copyToWorkspace', sourcePath),
    readFile: (filePath: string) =>
      ipcRenderer.invoke('fs:readFile', filePath),
    writeFile: (filePath: string, content: string) =>
      ipcRenderer.invoke('fs:writeFile', filePath, content),
    artifactHistory: (filePath: string) =>
      ipcRenderer.invoke('fs:artifactHistory', filePath),
    restoreArtifact: (historyFilePath: string, targetPath: string) =>
      ipcRenderer.invoke('fs:restoreArtifact', historyFilePath, targetPath),
    listDir: (dirPath?: string) =>
      ipcRenderer.invoke('fs:listDir', dirPath),
  },

  // ---- API Keys ----
  keys: {
    save: (provider: string, key: string) =>
      ipcRenderer.invoke('keys:save', provider, key),
    get: (provider: string) =>
      ipcRenderer.invoke('keys:get', provider),
    delete: (provider: string) =>
      ipcRenderer.invoke('keys:delete', provider),
    has: (provider: string) =>
      ipcRenderer.invoke('keys:has', provider),
  },

  // ---- Window ----
  window: {
    minimize: () => ipcRenderer.invoke('window:minimize'),
    maximize: () => ipcRenderer.invoke('window:maximize'),
    close: () => ipcRenderer.invoke('window:close'),
    isMaximized: () => ipcRenderer.invoke('window:isMaximized'),
  },

  // ---- App ----
  app: {
    getBackendUrl: () => ipcRenderer.invoke('app:getBackendUrl'),
    getBackendStatus: () => ipcRenderer.invoke('app:getBackendStatus'),
    getAgentDir: () => ipcRenderer.invoke('app:getAgentDir'),
    getWorkDir: () => ipcRenderer.invoke('app:getWorkDir'),
    setWorkDir: (workDir: string) => ipcRenderer.invoke('app:setWorkDir', workDir),
    getDrives: () => ipcRenderer.invoke('app:getDrives'),
    selectWorkDir: () => ipcRenderer.invoke('app:selectWorkDir'),
    openPath: (filePath: string) => ipcRenderer.invoke('app:openPath', filePath),
    openExternal: (url: string) => ipcRenderer.invoke('app:openExternal', url),
    openWpsLogin: () => ipcRenderer.invoke('app:openWpsLogin'),
    restartBackend: () => ipcRenderer.invoke('app:restartBackend'),
  },

  // ---- Auto Updater ----
  updater: {
    onAvailable: (callback: (info: { version: string; releaseDate?: string; releaseNotes?: string }) => void) => {
      const handler = (_event: any, info: any) => callback(info)
      ipcRenderer.on('updater:available', handler)
      return () => ipcRenderer.removeListener('updater:available', handler)
    },
    onProgress: (callback: (progress: { percent: number; transferred: number; total: number; speed: number }) => void) => {
      const handler = (_event: any, data: any) => callback(data)
      ipcRenderer.on('updater:progress', handler)
      return () => ipcRenderer.removeListener('updater:progress', handler)
    },
    onDownloaded: (callback: (info: { version: string }) => void) => {
      const handler = (_event: any, info: any) => callback(info)
      ipcRenderer.on('updater:downloaded', handler)
      return () => ipcRenderer.removeListener('updater:downloaded', handler)
    },
    downloadUpdate: () => ipcRenderer.invoke('updater:download'),
    installAndRestart: () => ipcRenderer.invoke('updater:install'),
  },
})
