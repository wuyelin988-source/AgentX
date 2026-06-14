import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { ErrorBoundary } from './ErrorBoundary'

describe('ErrorBoundary', () => {
  const GoodComponent = () => <div>正常渲染</div>

  const BadComponent = () => {
    throw new Error('测试错误')
    return <div>不会渲染</div>
  }

  it('renders children when no error', () => {
    render(
      <ErrorBoundary>
        <GoodComponent />
      </ErrorBoundary>
    )
    expect(screen.getByText('正常渲染')).toBeInTheDocument()
  })

  it('renders fallback when child throws', () => {
    const fallbackText = '出错了'
    render(
      <ErrorBoundary fallback={<div>{fallbackText}</div>}>
        <BadComponent />
      </ErrorBoundary>
    )
    expect(screen.getByText(fallbackText)).toBeInTheDocument()
  })

  it('renders default error UI when no fallback provided', () => {
    render(
      <ErrorBoundary>
        <BadComponent />
      </ErrorBoundary>
    )
    expect(screen.getByText('组件渲染异常')).toBeInTheDocument()
    expect(screen.getByText('测试错误')).toBeInTheDocument()
    expect(screen.getByText('重试')).toBeInTheDocument()
  })

  it('calls onError when child throws', () => {
    const onError = vi.fn()
    render(
      <ErrorBoundary onError={onError}>
        <BadComponent />
      </ErrorBoundary>
    )
    expect(onError).toHaveBeenCalledTimes(1)
    expect(onError).toHaveBeenCalledWith(expect.any(Error), expect.any(Object))
  })
})