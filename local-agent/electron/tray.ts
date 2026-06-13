import { Tray, Menu, BrowserWindow, nativeImage } from 'electron'
import path from 'path'

let appTray: Tray | null = null

export function createTray(mainWindow: BrowserWindow | null, _agentDir: string) {
  const iconPath = path.join(__dirname, '../resources/icon.png')

  try {
    appTray = new Tray(nativeImage.createFromPath(iconPath))
  } catch {
    appTray = new Tray(nativeImage.createEmpty())
  }

  const contextMenu = Menu.buildFromTemplate([
    {
      label: '显示窗口',
      click: () => {
        mainWindow?.show()
        mainWindow?.focus()
      },
    },
    { type: 'separator' },
    {
      label: '退出',
      click: () => {
        mainWindow?.destroy()
        process.exit(0)
      },
    },
  ])

  appTray.setToolTip('Agent X')
  appTray.setContextMenu(contextMenu)
  appTray.on('double-click', () => {
    mainWindow?.show()
    mainWindow?.focus()
  })
}