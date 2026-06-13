import { ipcMain, dialog } from 'electron'
import fs from 'fs'
import path from 'path'

export function registerFileSystemHandlers(agentDir: string, getWorkDir?: () => string) {
  const defaultWorkspaceDir = path.join(agentDir, 'workspace')
  const workspaceDir = () => getWorkDir?.() || defaultWorkspaceDir
  ipcMain.handle('fs:artifactHistory', (_e, filePath: string) => {
    const ext = path.extname(filePath)
    const base = path.basename(filePath, ext)
    const historyDir = path.join(path.dirname(filePath), '.artifact-history')
    if (!fs.existsSync(historyDir)) return []
    return fs.readdirSync(historyDir)
      .filter((f) => f.startsWith(base))
      .map((f) => {
        const stat = fs.statSync(path.join(historyDir, f))
        return { name: f, path: path.join(historyDir, f), size: stat.size, mtime: stat.mtimeMs }
      })
      .sort((a, b) => b.mtime - a.mtime)
  })

  ipcMain.handle('fs:restoreArtifact', (_e, historyFilePath: string, targetPath: string) => {
    const targetExt = path.extname(targetPath)
    const targetBase = path.basename(targetPath, targetExt)
    // Backup current version first
    if (fs.existsSync(targetPath)) {
      const historyDir = path.join(path.dirname(targetPath), '.artifact-history')
      fs.mkdirSync(historyDir, { recursive: true })
      const ts = new Date().toISOString().replace(/[:.]/g, '-')
      fs.copyFileSync(targetPath, path.join(historyDir, `${targetBase}.${ts}${targetExt}`))
    }
    fs.copyFileSync(historyFilePath, targetPath)
    return true
  })
  ipcMain.handle('fs:readFile', (_e, filePath: string) => {
    return fs.readFileSync(filePath, 'utf-8')
  })

  ipcMain.handle('fs:writeFile', (_e, filePath: string, content: string) => {
    const historyDir = path.join(path.dirname(filePath), '.artifact-history')
    const ext = path.extname(filePath)
    const base = path.basename(filePath, ext)
    // Backup previous version before overwriting
    if (fs.existsSync(filePath)) {
      fs.mkdirSync(historyDir, { recursive: true })
      const ts = new Date().toISOString().replace(/[:.]/g, '-')
      const backup = path.join(historyDir, `${base}.${ts}${ext}`)
      fs.copyFileSync(filePath, backup)
    }
    fs.mkdirSync(path.dirname(filePath), { recursive: true })
    fs.writeFileSync(filePath, content, 'utf-8')
    return true
  })

  ipcMain.handle('fs:selectFiles', async () => {
    const result = await dialog.showOpenDialog({
      properties: ['openFile', 'multiSelections'],
      filters: [
        { name: 'All Files', extensions: ['*'] },
        { name: 'Documents', extensions: ['pdf', 'docx', 'xlsx', 'pptx', 'txt', 'md'] },
      ],
    })
    return result.canceled ? [] : result.filePaths
  })

  ipcMain.handle('fs:copyToWorkspace', (_e, sourcePath: string) => {
    const fileName = path.basename(sourcePath)
    const destPath = path.join(workspaceDir(), fileName)
    fs.mkdirSync(workspaceDir(), { recursive: true })
    fs.copyFileSync(sourcePath, destPath)
    return destPath
  })

  ipcMain.handle('fs:listDir', (_e, dirPath?: string) => {
    const target = path.resolve(dirPath || workspaceDir())
    const root = path.resolve(workspaceDir())
    const inWorkspace =
      target === root ||
      target.toLowerCase().startsWith(root.toLowerCase() + path.sep)
    if (!inWorkspace) throw new Error('路径不在工作区内')
    if (!fs.existsSync(target)) return []
    return fs.readdirSync(target, { withFileTypes: true }).map((entry) => ({
      name: entry.name,
      path: path.join(target, entry.name),
      isDirectory: entry.isDirectory(),
    }))
  })
}
