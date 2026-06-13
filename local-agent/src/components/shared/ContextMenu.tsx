import { useState, useEffect, useRef, useCallback } from 'react'

interface MenuItem {
  label: string
  action?: () => void
  shortcut?: string
  divider?: boolean
  disabled?: boolean
}

interface ContextMenuProps {
  x: number
  y: number
  items: MenuItem[]
  onClose: () => void
}

export function ContextMenu({ x, y, items, onClose }: ContextMenuProps) {
  const menuRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const menu = menuRef.current
    if (!menu) return
    const rect = menu.getBoundingClientRect()
    const maxX = window.innerWidth - rect.width - 8
    const maxY = window.innerHeight - rect.height - 8
    menu.style.top = `${Math.min(y, maxY)}px`
    menu.style.left = `${Math.min(x, maxX)}px`
  }, [x, y])

  useEffect(() => {
    const handleClick = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        onClose()
      }
    }
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    document.addEventListener('mousedown', handleClick)
    document.addEventListener('keydown', handleEscape)
    return () => {
      document.removeEventListener('mousedown', handleClick)
      document.removeEventListener('keydown', handleEscape)
    }
  }, [onClose])

  return (
    <div
      ref={menuRef}
      className="fixed z-[100] min-w-[180px] bg-popover border border-border rounded-lg shadow-xl py-1 animate-in fade-in-0 zoom-in-95"
    >
      {items.map((item, i) => {
        if (item.divider) {
          return <div key={i} className="h-px bg-border my-1" />
        }
        return (
          <button
            key={i}
            type="button"
            disabled={item.disabled}
            className={
              'w-full flex items-center justify-between px-3 py-1.5 text-sm transition-colors ' +
              (item.disabled
                ? 'text-muted-foreground opacity-50 cursor-not-allowed'
                : 'hover:bg-accent text-foreground')
            }
            onClick={() => {
              if (item.action && !item.disabled) {
                item.action()
                onClose()
              }
            }}
          >
            <span>{item.label}</span>
            {item.shortcut && (
              <span className="text-xs text-muted-foreground ml-4">{item.shortcut}</span>
            )}
          </button>
        )
      })}
    </div>
  )
}

export function useContextMenu() {
  const [menu, setMenu] = useState<{ x: number; y: number; items: MenuItem[] } | null>(null)

  const show = useCallback((e: React.MouseEvent, items: MenuItem[]) => {
    e.preventDefault()
    e.stopPropagation()
    setMenu({ x: e.clientX, y: e.clientY, items })
  }, [])

  const hide = useCallback(() => setMenu(null), [])

  const element = menu ? (
    <ContextMenu x={menu.x} y={menu.y} items={menu.items} onClose={hide} />
  ) : null

  return { show, hide, element }
}
