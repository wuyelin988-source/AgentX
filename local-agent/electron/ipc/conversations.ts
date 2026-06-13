/**
 * Agent X - IPC Handlers v2
 * Extended with task_steps, artifacts, skills CRUD per DEV_SPEC 7.1
 */

import { ipcMain } from 'electron'
import { getDb } from './database'

export function registerConversationHandlers() {
  // ---- Conversations ----
  ipcMain.handle('db:getConversations', () => getDb().getConversations())
  ipcMain.handle('db:getConversation', (_e: any, id: string) => getDb().getConversation(id))
  ipcMain.handle('db:createConversation', (_e: any, data: Record<string, unknown>) =>
    getDb().createConversation(data as Partial<Conversation>)
  )
  ipcMain.handle('db:updateConversation', (_e: any, id: string, data: Record<string, unknown>) =>
    getDb().updateConversation(id, data as Partial<Conversation>)
  )
  ipcMain.handle('db:deleteConversation', (_e: any, id: string) => {
    getDb().deleteConversation(id)
    return true
  })

  // ---- Messages ----
  ipcMain.handle('db:getMessages', (_e: any, conversationId: string) =>
    getDb().getMessages(conversationId)
  )
  ipcMain.handle('db:createMessage', (_e: any, data: Record<string, unknown>) =>
    getDb().createMessage(data as Partial<Message>)
  )

  // ---- Task Steps (new) ----
  ipcMain.handle('db:createTaskStep', (_e: any, data: Record<string, unknown>) =>
    getDb().createTaskStep(data as Partial<TaskStepDB>)
  )
  ipcMain.handle('db:getTaskSteps', (_e: any, conversationId: string) =>
    getDb().getTaskSteps(conversationId)
  )

  // ---- Artifacts (new) ----
  ipcMain.handle('db:createArtifact', (_e: any, data: Record<string, unknown>) =>
    getDb().createArtifact(data as Partial<ArtifactDB>)
  )
  ipcMain.handle('db:getArtifacts', (_e: any, conversationId: string) =>
    getDb().getArtifacts(conversationId)
  )

  // ---- Settings ----
  ipcMain.handle('db:getSettings', () => getDb().getSettings())
  ipcMain.handle('db:setSetting', (_e: any, key: string, value: string) => {
    getDb().setSetting(key, value)
    return true
  })

  // ---- Model Configs ----
  ipcMain.handle('db:getModelConfigs', () => getDb().getModelConfigs())
  ipcMain.handle('db:saveModelConfig', (_e: any, data: Record<string, unknown>) =>
    getDb().saveModelConfig(data as Partial<ModelConfig>)
  )
  ipcMain.handle('db:deleteModelConfig', (_e: any, id: string) => {
    getDb().deleteModelConfig(id)
    return true
  })

  // ---- Skills (new) ----
  ipcMain.handle('db:getSkills', () => getDb().getSkills())
  ipcMain.handle('db:upsertSkill', (_e: any, data: Record<string, unknown>) => {
    getDb().upsertSkill(data as Partial<SkillRecord>)
    return true
  })
  ipcMain.handle('db:deleteSkill', (_e: any, name: string) => {
    getDb().deleteSkill(name)
    return true
  })
}
