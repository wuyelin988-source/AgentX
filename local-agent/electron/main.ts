import { app, BrowserWindow, dialog, ipcMain, safeStorage, shell } from 'electron'
import path from 'path'
import fs from 'fs'
import { spawn, spawnSync, ChildProcess } from 'child_process'
import { initDatabase, closeDatabase } from './ipc/database'
import { autoUpdater } from 'electron-updater'
import { registerConversationHandlers } from './ipc/conversations'
import { registerFileSystemHandlers } from './ipc/fileSystem'
import { registerKeyHandlers } from './ipc/keys'
import { createTray } from './tray'

const BACKEND_PORT = 18721
let mainWindow: BrowserWindow | null = null
let pythonProcess: ChildProcess | null = null
let keepAliveTimer: NodeJS.Timeout | null = null
let backendStartupStatus: {
  ok: boolean
  running: boolean
  message: string
  backendPath?: string
  pythonCommand?: string
  pid?: number
  lastError?: string
  updatedAt: string
} = {
  ok: false,
  running: false,
  message: 'Backend not started yet',
  updatedAt: new Date().toISOString(),
}

const isDev = !app.isPackaged
// Portable mode: AGENT_X_HOME points to USB drive, data follows app
const AGENT_DIR = process.env.AGENT_X_HOME
  ? path.resolve(process.env.AGENT_X_HOME, 'data')
  : path.join(app.getPath('home'), '.local-agent')
const isPortable = !!process.env.AGENT_X_HOME
const ELECTRON_USER_DATA = path.join(AGENT_DIR, 'electron-user-data')
const DEFAULT_WORK_DIR = path.join(AGENT_DIR, 'workspace')

app.setPath('userData', ELECTRON_USER_DATA)
app.commandLine.appendSwitch('disable-gpu-shader-disk-cache')
app.commandLine.appendSwitch('disk-cache-size', '0')

/** Safe stdout write - catches EPIPE when Electron closes pipe */
function safeLog(target: 'log' | 'error', ...args: any[]) {
  try {
    if (target === 'error') console.error(...args)
    else console.log(...args)
  } catch (e) {
    if ((e as any)?.code === 'EPIPE') return
  }
}

// ---- License validation ----
// Security: read secret from env/file, never hardcode
// Deploy via AGENTX_LICENSE_SECRET env or ~/.local-agent/license.secret
function getLicenseSecret(): string {
// 1. Environment variable (most secure)
  if (process.env.AGENTX_LICENSE_SECRET) return process.env.AGENTX_LICENSE_SECRET
// 2. Config file (varies per machine)
  try {
    const secretFile = path.join(AGENT_DIR, 'license.secret')
    if (fs.existsSync(secretFile)) {
      const secret = fs.readFileSync(secretFile, 'utf-8').trim()
      if (secret && secret.length >= 16) return secret
    }
  } catch { /* ignore */ }
// 3. Dev fallback only
  if (isDev) return 'AgentX2026DevOnly'
// 4. Production returns empty (validation fails closed)
  return ''
}

function getMachineId(): string {
  const os = require('os')
  const crypto = require('crypto')
  const raw = `${os.hostname()}${os.userInfo().username}`
  return crypto.createHash('md5').update(raw).digest('hex').substring(0, 16).toUpperCase()
}

function checkLicense(): { valid: boolean; message: string } {
  const licPath = path.join(AGENT_DIR, 'license.key')
  if (!fs.existsSync(licPath)) {
    return { valid: false, message: `No license file found.\n\nMachine ID: ${getMachineId()}\n\nContact administrator for activation.` }
  }
  try {
    const lic = JSON.parse(fs.readFileSync(licPath, 'utf-8'))
    if (!lic.machine || !lic.sig) {
      return { valid: false, message: 'Invalid license file format.' }
    }
    const crypto = require('crypto')
    const secret = getLicenseSecret()
    if (!secret) {
      return { valid: false, message: 'License system not configured. Set AGENTX_LICENSE_SECRET env var or license.secret file.' }
    }
    const expected = crypto.createHash('sha256')
      .update(`${lic.machine}${secret}${lic.name || ''}`)
      .digest('hex').substring(0, 32).toUpperCase()
    if (expected !== lic.sig) {
      return { valid: false, message: `License key is not valid for this machine.\n\nMachine ID: ${getMachineId()}\nExpected: ${lic.machine}` }
    }
    return { valid: true, message: `Licensed to ${lic.name || 'User'}` }
  } catch (e) {
    return { valid: false, message: `License file corrupted: ${(e as Error).message}` }
  }
}

function ensureAgentDir() {
  const dirs = [
    AGENT_DIR,
    path.join(AGENT_DIR, 'keys'),
    path.join(AGENT_DIR, 'skills', 'builtin'),
    path.join(AGENT_DIR, 'skills', 'community'),
    path.join(AGENT_DIR, 'skills', 'user'),
    DEFAULT_WORK_DIR,
  ]
  for (const dir of dirs) {
    if (!fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true })
  }
}

function getConfiguredWorkDir() {
  try {
    const settingsFile = path.join(AGENT_DIR, 'workdir.json')
    if (fs.existsSync(settingsFile)) {
      const parsed = JSON.parse(fs.readFileSync(settingsFile, 'utf-8'))
      if (parsed?.workDir) {
        fs.mkdirSync(parsed.workDir, { recursive: true })
        return parsed.workDir
      }
    }
  } catch {}
  fs.mkdirSync(DEFAULT_WORK_DIR, { recursive: true })
  return DEFAULT_WORK_DIR
}

function setConfiguredWorkDir(workDir: string) {
  const resolved = path.resolve(workDir)
  fs.mkdirSync(resolved, { recursive: true })
  fs.writeFileSync(path.join(AGENT_DIR, 'workdir.json'), JSON.stringify({ workDir: resolved }, null, 2))
  return resolved
}

function getAvailableDrives() {
  if (process.platform !== 'win32') return ['/']
  const drives: string[] = []
  for (let code = 65; code <= 90; code += 1) {
    const drive = `${String.fromCharCode(code)}:\\`
    if (fs.existsSync(drive)) drives.push(drive)
  }
  return drives
}

function getBackendPath(): string {
  if (isDev) {
    return path.join(__dirname, '..', 'backend', 'main.py')
  }
// Production: prefer PyInstaller exe
  const exePath = path.join(process.resourcesPath, 'agentx-backend.exe')
  if (fs.existsSync(exePath)) return exePath
// Fallback: Python source
  return path.join(process.resourcesPath, 'backend', 'main.py')
}

function getBackendCommand(): { cmd: string; args: string[]; cwd: string } {
  const backendPath = getBackendPath()
  if (backendPath.endsWith('.exe')) {
// PyInstaller exe direct launch
    return { cmd: backendPath, args: ['--port', String(BACKEND_PORT), '--agent-dir', AGENT_DIR], cwd: path.dirname(backendPath) }
  }
// Python source use venv
  const backendDir = path.dirname(backendPath)
  const venvPython = path.join(path.dirname(backendDir), '.venv', 'Scripts', 'python.exe')
  const pythonCmd = (process.platform === 'win32' && fs.existsSync(venvPython))
    ? venvPython
    : (process.platform === 'win32' ? 'python' : 'python3')
  return { cmd: pythonCmd, args: [backendPath, '--port', String(BACKEND_PORT), '--agent-dir', AGENT_DIR], cwd: backendDir }
}

function getBackendDir(): string {
  return path.dirname(getBackendPath())
}

function upsertEnvValue(envPath: string, values: Record<string, string>) {
  const lines = fs.existsSync(envPath)
    ? fs.readFileSync(envPath, 'utf-8').split(/\r?\n/)
    : []
  const seen = new Set<string>()
  const out = lines.map((line) => {
    const match = line.match(/^\s*([A-Z0-9_]+)\s*=/)
    if (!match) return line
    const key = match[1]
    if (!(key in values)) return line
    seen.add(key)
    return `${key}=${values[key]}`
  })
  for (const [key, value] of Object.entries(values)) {
    if (!seen.has(key)) out.push(`${key}=${value}`)
  }
  fs.mkdirSync(path.dirname(envPath), { recursive: true })
  fs.writeFileSync(envPath, out.join('\n').replace(/\n*$/, '\n'), 'utf-8')
}

function startPythonBackend(): Promise<void> {
  return new Promise((resolve, reject) => {
    const backendPath = getBackendPath()
    const backendInfo = getBackendCommand()
    const isExe = backendPath.endsWith('.exe')

    backendStartupStatus = {
      ok: false, running: false,
      message: isExe ? 'Starting backend...' : 'Starting Python backend...',
      backendPath, pythonCommand: backendInfo.cmd,
      updatedAt: new Date().toISOString(),
    }
    if (!fs.existsSync(backendPath)) {
      const message = `Backend entry not found: ${backendPath}`
      backendStartupStatus = { ...backendStartupStatus, message, lastError: message, updatedAt: new Date().toISOString() }
      reject(new Error(message))
      return
    }

    // PyInstaller exe mode: skip Python version/dep checks
    const cleanEnv: Record<string, string | undefined> = { ...process.env, PYTHONUNBUFFERED: '1' }
    delete cleanEnv.PYTHONHOME
    delete cleanEnv.PYTHONPATH
    if (!isExe) {
      const versionCheck = spawnSync(backendInfo.cmd, ['--version'], { timeout: 5000, encoding: 'utf-8', env: cleanEnv })
      if (versionCheck.error || versionCheck.status !== 0) {
        const msg = `Python not available: ${versionCheck.error?.message || 'exit ' + versionCheck.status}`
        backendStartupStatus = { ok: false, running: false, message: msg, pythonCommand: backendInfo.cmd, lastError: msg, updatedAt: new Date().toISOString() }
        reject(new Error(msg))
        return
      }
    }

    pythonProcess = spawn(
      backendInfo.cmd,
      backendInfo.args,
      {
        cwd: backendInfo.cwd,
        env: cleanEnv,
        stdio: ['ignore', 'pipe', 'pipe'],
      }
    )
    backendStartupStatus = {
      ...backendStartupStatus,
      running: true,
      pid: pythonProcess.pid,
      updatedAt: new Date().toISOString(),
    }

    let started = false
    const timeout = setTimeout(() => {
      if (!started) {
        started = true
        backendStartupStatus = {
          ...backendStartupStatus,
          ok: true,
          running: Boolean(pythonProcess),
          message: 'Backend starting, awaiting health check',
          updatedAt: new Date().toISOString(),
        }
        resolve()
      }
    }, 3000)

    pythonProcess.stdout?.on('error', (err) => { if ((err as any)?.code === 'EPIPE') return })
    pythonProcess.stderr?.on('error', (err) => { if ((err as any)?.code === 'EPIPE') return })
    pythonProcess.stdout?.on('data', (data: Buffer) => {
      const msg = data.toString()
      safeLog('log', '[Python]', msg)
      if (msg.includes('Uvicorn running') && !started) {
        started = true
        backendStartupStatus = {
          ...backendStartupStatus,
          ok: true,
          running: true,
          message: 'Python backend ready',
          updatedAt: new Date().toISOString(),
        }
        clearTimeout(timeout)
        resolve()
      }
    })

    pythonProcess.stderr?.on('data', (data: Buffer) => {
      const err = data.toString()
      safeLog('error', '[Python]', err)
      backendStartupStatus = {
        ...backendStartupStatus,
        lastError: err.slice(-2000),
        updatedAt: new Date().toISOString(),
      }
    })

    pythonProcess.on('error', (err) => {
      clearTimeout(timeout)
      backendStartupStatus = {
        ...backendStartupStatus,
        ok: false,
        running: false,
        message: `Python backend startup failed: ${err.message}`,
        lastError: err.message,
        updatedAt: new Date().toISOString(),
      }
      if (!started) reject(err)
    })

    pythonProcess.on('exit', (code) => {
      console.log(`Python backend exited with code ${code}`)
      backendStartupStatus = {
        ...backendStartupStatus,
        ok: false,
        running: false,
        message: `Python backend exited with code ${code}`,
        lastError: code === 0 ? undefined : `exit code ${code}`,
        updatedAt: new Date().toISOString(),
      }
// Auto restart on crash (max 3)
      if (code !== 0) {
        let retries = 0
        const attemptRestart = async () => {
          if (retries >= 3) {
            console.log('[Backend] Max restart retries reached')
            return
          }
          retries++
          console.log(`[Backend] Auto-restart attempt ${retries}/3...`)
          try {
            await restartPythonBackend()
            console.log('[Backend] Restarted successfully')
          } catch {
            console.log(`[Backend] Restart failed, will retry in 3s`)
            setTimeout(attemptRestart, 3000)
          }
        }
        setTimeout(attemptRestart, 2000)
      }
      pythonProcess = null
    })
  })
}

async function restartPythonBackend(): Promise<void> {
  if (pythonProcess) {
    const proc = pythonProcess
    pythonProcess = null
    proc.kill()
    await new Promise((resolve) => setTimeout(resolve, 700))
  }
  await startPythonBackend()
}

async function openWpsLoginWindow() {
  const loginWindow = new BrowserWindow({
    width: 1080,
    height: 760,
    title: 'Login WPS / Kingsoft Docs',
    parent: mainWindow || undefined,
    modal: false,
    show: true,
    webPreferences: {
      partition: 'persist:wps-login',
      nodeIntegration: false,
      contextIsolation: true,
    },
  })

  const loginSession = loginWindow.webContents.session
  await loginWindow.loadURL('https://www.kdocs.cn/latest')

  return await new Promise<{ ok: boolean; message: string; sidLength?: number; cookieCount?: number; syncedAt?: string }>((resolve) => {
    loginWindow.on('closed', async () => {
      try {
        const cookies = (await loginSession.cookies.get({})).filter((cookie) =>
          /(^|\.)((kdocs|wps|wpscdn|docer)\.(cn|com)|wpsmail\.net)$/i.test((cookie.domain || '').replace(/^\./, '')) ||
          /wps|kdocs|csrf|token|sid|uuid/i.test(cookie.name)
        )
        const sidCookie = cookies.find((cookie) =>
          cookie.name === 'wps_sid' || cookie.name === 'wps_sid_v2' || cookie.name === 'WPS_SID'
        )
        const uuidCookie = cookies.find((cookie) =>
          cookie.name === 'TMP_LX_UUID' || cookie.name === 'wpsua' || cookie.name === 'wps_sid_v2'
        )
        if (!sidCookie?.value) {
          resolve({
            ok: false,
            message: 'No wps_sid found in login window. Complete login first.',
          })
          return
        }
        const syncedAt = new Date().toISOString()
        const cookiePayload = cookies.map((cookie) => ({
          name: cookie.name,
          value: cookie.value,
          domain: cookie.domain,
          path: cookie.path,
          expirationDate: cookie.expirationDate,
        }))
        fs.writeFileSync(
          path.join(AGENT_DIR, 'wps_auth.json'),
          JSON.stringify({
            source: 'electron-login-window',
            syncedAt,
            cookieCount: cookiePayload.length,
            sidCookie: sidCookie.name,
            sidLength: sidCookie.value.length,
            expiresAt: sidCookie.expirationDate ? new Date(sidCookie.expirationDate * 1000).toISOString() : null,
          }, null, 2),
          'utf-8'
        )
        const envPath = path.join(getBackendDir(), '.env')
        upsertEnvValue(envPath, {
          WPS_SID: sidCookie.value,
          TMP_LX_UUID: uuidCookie?.value || sidCookie.value,
          WPS_COOKIE_JSON: Buffer.from(JSON.stringify(cookiePayload), 'utf-8').toString('base64'),
          WPS_COOKIE_SOURCE: 'electron-login-window',
          WPS_COOKIE_SYNCED_AT: syncedAt,
          WPS_API_BASE: 'https://api.wps.cn',
        })
        await restartPythonBackend()
        resolve({
          ok: true,
          message: `Synced ${cookiePayload.length} WPS/KDocs cookies, backend restarted.`,
          sidLength: sidCookie.value.length,
          cookieCount: cookiePayload.length,
          syncedAt,
        })
      } catch (error) {
        resolve({
          ok: false,
          message: error instanceof Error ? error.message : String(error),
        })
      }
    })
  })
}

function createWindow() {
  console.log('[Window] Creating main window')
  const bounds = getWindowBounds()

  mainWindow = new BrowserWindow({
    width: bounds.width,
    height: bounds.height,
    x: bounds.x,
    y: bounds.y,
    minWidth: 900,
    minHeight: 600,
    frame: false,
    titleBarStyle: 'hidden',
    backgroundColor: '#ffffff',
    show: true,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
    },
  })

  if (isDev) {
    mainWindow.loadURL('http://localhost:5173')
    mainWindow.webContents.openDevTools({ mode: 'detach' })
  } else {
    mainWindow.loadFile(path.join(__dirname, '../dist/index.html'))
  }

  mainWindow.once('ready-to-show', () => {
    console.log('[Window] Ready to show')
    mainWindow?.show()
    mainWindow?.focus()
  })

  mainWindow.webContents.on('did-fail-load', (_event, errorCode, errorDescription, validatedURL) => {
    console.error('[Window] Failed to load', errorCode, errorDescription, validatedURL)
  })

  mainWindow.on('close', (e) => {
    console.log('[Window] Close requested')
    if (mainWindow) {
      const bounds = mainWindow.getBounds()
      saveWindowBounds(bounds)
    }
    if (process.platform !== 'darwin') {
      e.preventDefault()
      mainWindow?.hide()
    }
  })

  mainWindow.on('closed', () => {
    console.log('[Window] Closed')
    mainWindow = null
  })

  mainWindow.webContents.on('render-process-gone', (_event, details) => {
    console.error('[Window] Render process gone', details)
  })

  mainWindow.webContents.on('did-finish-load', () => {
    console.log('[Window] Did finish load')
    mainWindow?.show()
    mainWindow?.focus()
  })

  setTimeout(() => {
    console.log('[Window] Force show')
    mainWindow?.show()
    mainWindow?.focus()
  }, 1000)
}

function getWindowBounds() {
  const boundsFile = path.join(AGENT_DIR, 'window-bounds.json')
  try {
    if (fs.existsSync(boundsFile)) {
      return JSON.parse(fs.readFileSync(boundsFile, 'utf-8'))
    }
  } catch {}
  return { width: 1280, height: 800, x: undefined, y: undefined }
}

function saveWindowBounds(bounds: Electron.Rectangle) {
  const boundsFile = path.join(AGENT_DIR, 'window-bounds.json')
  fs.writeFileSync(boundsFile, JSON.stringify(bounds))
}

function registerWindowHandlers() {
  ipcMain.handle('window:minimize', () => mainWindow?.minimize())
  ipcMain.handle('window:maximize', () => {
    if (mainWindow?.isMaximized()) {
      mainWindow.unmaximize()
    } else {
      mainWindow?.maximize()
    }
  })
  ipcMain.handle('window:close', () => mainWindow?.hide())
  ipcMain.handle('window:isMaximized', () => mainWindow?.isMaximized() ?? false)
  ipcMain.handle('app:getBackendUrl', () => `http://localhost:${BACKEND_PORT}`)
  ipcMain.handle('app:getBackendStatus', () => backendStartupStatus)
  ipcMain.handle('app:getAgentDir', () => AGENT_DIR)
  ipcMain.handle('app:getWorkDir', () => getConfiguredWorkDir())
  ipcMain.handle('app:setWorkDir', (_e, workDir: string) => setConfiguredWorkDir(workDir))
  ipcMain.handle('app:getDrives', () => getAvailableDrives())
  ipcMain.handle('app:selectWorkDir', async () => {
    const result = await dialog.showOpenDialog(mainWindow!, {
      title: 'Select task output directory',
      defaultPath: getConfiguredWorkDir(),
      properties: ['openDirectory', 'createDirectory'],
    })
    if (result.canceled || !result.filePaths[0]) return null
    return setConfiguredWorkDir(result.filePaths[0])
  })
  // Security: validate file path exists and is within allowed directories
  ipcMain.handle('app:openPath', (_e, filePath: string) => {
    const fs = require('fs')
    const path = require('path')
    try {
      const resolved = path.resolve(filePath)
      if (!fs.existsSync(resolved)) return null
      // Block system directories
      const blocked = ['C:\\Windows', 'C:\\Program Files', 'C:\\Program Files (x86)']
      const upper = resolved.toUpperCase()
      for (const b of blocked) {
        if (upper.startsWith(b.toUpperCase())) return null
      }
      return shell.openPath(resolved)
    } catch { return null }
  })
  // Security: validate URL scheme
  ipcMain.handle('app:openExternal', (_e, url: string) => {
    try {
      const parsed = new URL(url)
      if (!['http:', 'https:', 'mailto:'].includes(parsed.protocol)) return
      shell.openExternal(url)
    } catch { /* invalid URL, ignore */ }
  })
  ipcMain.handle('app:openWpsLogin', () => openWpsLoginWindow())
  ipcMain.handle('app:restartBackend', () => restartPythonBackend())
  ipcMain.handle('app:getLicenseStatus', () => checkLicense())
  ipcMain.handle('app:getMachineId', () => getMachineId())
  ipcMain.handle('app:isPortable', () => isPortable)
}

function setupAutoUpdater() {
  autoUpdater.autoDownload = false
  autoUpdater.autoInstallOnAppQuit = true

  autoUpdater.on('update-available', (info) => {
    console.log('[Updater] Update available:', info.version)
    if (mainWindow) {
      mainWindow.webContents.send('updater:available', {
        version: info.version,
        releaseDate: info.releaseDate,
        releaseNotes: info.releaseNotes,
      })
    }
  })

  autoUpdater.on('download-progress', (progress) => {
    if (mainWindow) {
      mainWindow.webContents.send('updater:progress', {
        percent: Math.round(progress.percent),
        transferred: progress.transferred,
        total: progress.total,
        speed: progress.bytesPerSecond,
      })
    }
  })

  autoUpdater.on('update-downloaded', (info) => {
    console.log('[Updater] Update downloaded:', info.version)
    if (mainWindow) {
      mainWindow.webContents.send('updater:downloaded', { version: info.version })
    }
  })

  autoUpdater.on('error', (err) => {
    console.error('[Updater] Error:', err.message)
  })

// Check for updates hourly
  setInterval(() => {
    if (!isDev) autoUpdater.checkForUpdates().catch(() => {})
  }, 3600 * 1000)

  ipcMain.handle('updater:download', () => autoUpdater.downloadUpdate())
  ipcMain.handle('updater:install', () => autoUpdater.quitAndInstall())
}

// Global error handler - prevent EPIPE from crashing Electron
process.on('uncaughtException', (err) => {
  if ((err as any)?.code === 'EPIPE') return
  console.error('[Uncaught]', err)
})

app.whenReady().then(async () => {
  ensureAgentDir()

  // License check — block startup if not authorized
  const lic = checkLicense()
  if (!lic.valid) {
    const { dialog } = require('electron')
    dialog.showErrorBox('Agent X — Unauthorized', lic.message)
    app.quit()
    return
  }
  console.log('[License]', lic.message)

  // Register IPC handlers first (they use getDb() which checks init)
  registerWindowHandlers()
  setupAutoUpdater()
  registerConversationHandlers()
  registerFileSystemHandlers(AGENT_DIR, getConfiguredWorkDir)
  registerKeyHandlers(AGENT_DIR)

  // Initialize SQLite database (async for sql.js WASM)
  try {
    await initDatabase(path.join(AGENT_DIR, 'agent.db'))
    console.log('[DB] SQLite database initialized')
  } catch (err) {
    console.error('[DB] Failed to initialize database:', err)
  }

  // Start Python backend
  try {
    await startPythonBackend()
  } catch (err) {
    console.error('Failed to start Python backend:', err)
  }

  createWindow()
  createTray(mainWindow, AGENT_DIR)
  keepAliveTimer = setInterval(() => {
    if (mainWindow && !mainWindow.isDestroyed()) return
  }, 1000)

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow()
    } else {
      mainWindow?.show()
    }
  })
})

app.on('window-all-closed', () => {
  console.log('[App] window-all-closed')
  if (process.platform !== 'darwin') {
    if (isDev) return
    if (!cleanedUp) {
      pythonProcess?.kill()
      closeDatabase()
      cleanedUp = true
    }
    app.quit()
  }
})

let cleanedUp = false
app.on('before-quit', () => {
  if (cleanedUp) return
  cleanedUp = true
  if (keepAliveTimer) clearInterval(keepAliveTimer)
  pythonProcess?.kill()
  closeDatabase()
})

export { mainWindow, AGENT_DIR, BACKEND_PORT }