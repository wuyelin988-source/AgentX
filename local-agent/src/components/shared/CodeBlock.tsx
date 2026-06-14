import { useState, useCallback } from 'react'
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter'
import { oneDark } from 'react-syntax-highlighter/dist/esm/styles/prism'
import { Copy, Check } from 'lucide-react'
import { cn } from '@/lib/utils'

interface CodeBlockProps {
  language: string
  code: string
}

export function CodeBlock({ language, code }: CodeBlockProps) {
  const [copied, setCopied] = useState(false)

  const copy = useCallback(() => {
    navigator.clipboard.writeText(code)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }, [code])

  return (
    <div className="lx-code-enter relative group my-2.5 rounded-xl overflow-hidden border border-gray-200/80 dark:border-gray-700/60 shadow-[0_1px_4px_rgba(0,0,0,0.06)] hover:shadow-[0_2px_10px_rgba(0,0,0,0.1)] transition-shadow duration-200">
      {/* Header bar with language label + copy button */}
      <div className="flex items-center justify-between px-4 py-1.5 bg-gradient-to-r from-[#f8f9fa] to-[#f0f1f3] dark:from-gray-800/80 dark:to-gray-800/50 border-b border-gray-100 dark:border-gray-700/50">
        <span className="text-[11px] font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">{language}</span>
        <button
          type="button"
          onClick={copy}
          title="复制代码"
          aria-label="复制代码到剪贴板"
          className={cn(
            "lx-press flex items-center gap-1.5 px-2.5 py-0.5 rounded-md text-[11px] text-gray-400 hover:text-gray-600 dark:hover:text-gray-300 hover:bg-gray-200/60 dark:hover:bg-white/10 transition-all duration-150",
            copied && "lx-copy-success text-green-600 dark:text-green-400"
          )}
        >
          {copied ? <Check className="w-3 h-3" aria-hidden /> : <Copy className="w-3 h-3" aria-hidden />}
          <span>{copied ? '已复制' : '复制'}</span>
        </button>
      </div>
      <SyntaxHighlighter
        language={language}
        style={oneDark}
        className="code-syntax-block !text-[12.5px] !leading-[1.6]"
        customStyle={{
          margin: 0,
          borderRadius: 0,
          background: '#1e1e2e',
        }}
      >
        {code}
      </SyntaxHighlighter>
    </div>
  )
}

export default CodeBlock
