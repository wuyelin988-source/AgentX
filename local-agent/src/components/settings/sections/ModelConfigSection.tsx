import { Check } from 'lucide-react'
import { useModelStore } from '@/stores'

export function ModelConfigSection() {
  const { models, selectedId, selectModel } = useModelStore()

  return (
    <section className="flex min-h-full flex-col">
      <div>
        <h3 className="text-[24px] font-bold text-[#111827] dark:text-gray-100">模型配置</h3>
        <p className="mt-1 text-[14px] text-[#9aa3b2] dark:text-white/45">
          管理可用模型与切换当前模型
        </p>
      </div>
      <div className="mt-6 space-y-3">
        {models.map((model) => (
          <div
            key={model.id}
            onClick={() => selectModel(model.id)}
            className={`cursor-pointer rounded-xl border p-4 transition-colors ${
              selectedId === model.id
                ? 'border-[#8b5cf6] bg-[#f3f0ff] dark:bg-[#8b5cf6]/10'
                : 'border-[#ececef] bg-white hover:border-gray-300 dark:border-white/10 dark:bg-white/5'
            }`}
          >
            <div className="flex items-center justify-between">
              <div>
                <p className="text-[15px] font-medium text-[#111827] dark:text-white">{model.name || model.id}</p>
                <p className="mt-1 text-[13px] text-[#9aa3b2]">{model.provider || '未知'}</p>
              </div>
              {selectedId === model.id && (
                <Check className="h-5 w-5 text-[#8b5cf6]" />
              )}
            </div>
          </div>
        ))}
        {models.length === 0 && (
          <p className="py-8 text-center text-[14px] text-[#9aa3b2]">暂无可用模型</p>
        )}
      </div>
    </section>
  )
}
