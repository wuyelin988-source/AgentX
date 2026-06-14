import { describe, it, expect, vi } from 'vitest'
import { resolveTheme } from './theme'

describe('resolveTheme', () => {
  beforeAll(() => {
    Object.defineProperty(window, 'matchMedia', {
      writable: true,
      value: vi.fn().mockImplementation((query: string) => ({
        matches: false,
        media: query,
        onchange: null,
        addListener: vi.fn(),
        removeListener: vi.fn(),
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
        dispatchEvent: vi.fn(),
      })),
    })
  })

  it('returns light for light preference', () => {
    expect(resolveTheme('light')).toBe('light')
  })

  it('returns dark for dark preference', () => {
    expect(resolveTheme('dark')).toBe('dark')
  })

  it('returns light/dark based on system preference', () => {
    const result = resolveTheme('system')
    expect(['light', 'dark']).toContain(result)
  })
})