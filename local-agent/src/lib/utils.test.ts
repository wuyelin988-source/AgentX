import { describe, it, expect } from 'vitest'
import { cn, formatFileSize, formatTime } from './utils'

describe('cn', () => {
  it('merges class names', () => {
    expect(cn('a', 'b')).toBe('a b')
  })

  it('handles conditional classes', () => {
    expect(cn('base', false && 'hidden', 'visible')).toBe('base visible')
  })

  it('handles undefined values', () => {
    expect(cn('a', undefined, 'b')).toBe('a b')
  })

  it('uses tailwind-merge to resolve conflicts', () => {
    expect(cn('px-2', 'px-4')).toBe('px-4')
  })
})

describe('formatFileSize', () => {
  it('formats bytes', () => {
    expect(formatFileSize(500)).toBe('500B')
  })

  it('formats KB', () => {
    expect(formatFileSize(2048)).toBe('2.0KB')
  })

  it('formats MB', () => {
    expect(formatFileSize(1048576)).toBe('1.0MB')
  })
})

describe('formatTime', () => {
  it('shows just now for recent timestamps', () => {
    expect(formatTime(Date.now())).toBe('刚刚')
  })

  it('shows minutes ago', () => {
    expect(formatTime(Date.now() - 120000)).toBe('2 分钟前')
  })
})