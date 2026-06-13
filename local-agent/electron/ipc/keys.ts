import { ipcMain, safeStorage } from 'electron'
import fs from 'fs'
import path from 'path'

export function registerKeyHandlers(agentDir: string) {
  const keysDir = path.join(agentDir, 'keys')

  ipcMain.handle('keys:save', (_e, provider: string, key: string) => {
    if (!safeStorage.isEncryptionAvailable()) {
      fs.writeFileSync(path.join(keysDir, `${provider}.txt`), key, 'utf-8')
      return true
    }
    const encrypted = safeStorage.encryptString(key)
    fs.writeFileSync(path.join(keysDir, `${provider}.enc`), encrypted)
    return true
  })

  ipcMain.handle('keys:get', (_e, provider: string) => {
    const encPath = path.join(keysDir, `${provider}.enc`)
    const txtPath = path.join(keysDir, `${provider}.txt`)
    if (fs.existsSync(encPath) && safeStorage.isEncryptionAvailable()) {
      const buffer = fs.readFileSync(encPath)
      return safeStorage.decryptString(buffer)
    }
    if (fs.existsSync(txtPath)) {
      return fs.readFileSync(txtPath, 'utf-8')
    }
    return null
  })

  ipcMain.handle('keys:delete', (_e, provider: string) => {
    const encPath = path.join(keysDir, `${provider}.enc`)
    const txtPath = path.join(keysDir, `${provider}.txt`)
    if (fs.existsSync(encPath)) fs.unlinkSync(encPath)
    if (fs.existsSync(txtPath)) fs.unlinkSync(txtPath)
    return true
  })

  ipcMain.handle('keys:has', (_e, provider: string) => {
    const encPath = path.join(keysDir, `${provider}.enc`)
    const txtPath = path.join(keysDir, `${provider}.txt`)
    return fs.existsSync(encPath) || fs.existsSync(txtPath)
  })
}
