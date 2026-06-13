import { useState } from 'react'
import { Key, Eye, EyeOff } from 'lucide-react'

export function ApiKeySection() {
  const [, setKeys] = useState<Record<string, string>>({})
  const [visible, setVisible] = useState<Record<string, boolean>>({})

  return (
    <section className="flex min-h-full flex-col">
      <div>
        <h3 className="text-[24px] font-bold text-[#111827] dark:text-gray-100">API Key</h3>
        <p className="mt-1 text-[14px] text-[#9aa3b2] dark:text-white/45">
          管理您的 AI 模型 API Key，数据仅存储在本地
        </p>
      </div>
      <div className="mt-6 space-y-4">
        <div className="rounded-xl border border-[#ececef] bg-white p-6 dark:border-white/10 dark:bg-white/5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Key className="h-5 w-5 text-[#8b5cf6]" />
              <span className="text-[14px] font-medium text-[#111827] dark:text-white">OpenAI API Key</span>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={() => setVisible(v => ({ ...v, openai: !v.openai }))}
                className="rounded p-1.5 text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800"
              >
                {visible.openai ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>
          <input
            type={visible.openai ? 'text' : 'password'}
            className="mt-3 w-full rounded-lg border border-[#d9dce3] bg-transparent px-3 py-2 text-[14px] outline-none focus:border-[#8b5cf6] dark:border-white/10"
            placeholder="sk-..."
            onChange={(e) => setKeys(k => ({ ...k, openai: e.target.value }))}
          />
        </div>
      </div>
    </section>
  )
}
