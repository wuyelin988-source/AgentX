import { Monitor, Cloud, Plus } from 'lucide-react'
import { useModelStore } from '@/stores'
import { buildEffectiveModels } from '@/lib/models'
import { cn } from '@/lib/utils'

/**
 * Standalone model selector — currently unused in the main layout.
 * Model selection is now integrated into InputBox (LingXi style).
 * Kept as a reusable component for potential future use.
 */
export function ModelSelector({ onManageModels }: { onManageModels?: () => void }) {
  const models = useModelStore((s) => s.models)
  const ollamaModels = useModelStore((s) => s.ollamaModels)
  const selectedId = useModelStore((s) => s.selectedId)
  const selectModel = useModelStore((s) => s.selectModel)

  const effective = buildEffectiveModels(models, ollamaModels)
  if (effective.length === 0) return null

  const localModels = effective.filter((m) => m.is_local)
  const cloudModels = effective.filter((m) => !m.is_local)

  return (
    <div className="flex items-center gap-1 flex-wrap justify-end max-w-[60%]">
      {localModels.map((m) => (
        <button
          key={m.id}
          type="button"
          onClick={() => selectModel(m.id)}
          title="选择本地模型"
          className={cn(
            'flex items-center gap-1 px-2.5 py-1 text-xs rounded-full border transition-all duration-200',
            selectedId === m.id
              ? 'bg-orange-50 dark:bg-orange-900/20 border-orange-200 dark:border-orange-700/40 text-orange-600 dark:text-orange-400 font-medium'
              : 'border-gray-200 dark:border-gray-700 text-gray-500 dark:text-gray-400 hover:bg-gray-50 dark:hover:bg-gray-800 hover:border-gray-300 dark:hover:border-gray-600'
          )}
        >
          <Monitor className="w-3 h-3" aria-hidden />
          <span className="max-w-[100px] truncate">{m.name}</span>
        </button>
      ))}
      {cloudModels.map((m) => (
        <button
          key={m.id}
          type="button"
          onClick={() => selectModel(m.id)}
          title="选择云端模型"
          className={cn(
            'flex items-center gap-1 px-2.5 py-1 text-xs rounded-full border transition-all duration-200',
            selectedId === m.id
              ? 'bg-orange-50 dark:bg-orange-900/20 border-orange-200 dark:border-orange-700/40 text-orange-600 dark:text-orange-400 font-medium'
              : 'border-gray-200 dark:border-gray-700 text-gray-500 dark:text-gray-400 hover:bg-gray-50 dark:hover:bg-gray-800 hover:border-gray-300 dark:hover:border-gray-600'
          )}
        >
          <Cloud className="w-3 h-3" aria-hidden />
          <span className="max-w-[100px] truncate">{m.name}</span>
        </button>
      ))}
      <button
        type="button"
        onClick={onManageModels}
        title="管理模型"
        aria-label="管理模型"
        className="flex items-center gap-1 px-2 py-1 text-xs text-gray-300 dark:text-gray-600 hover:text-orange-500 dark:hover:text-orange-400 rounded-full hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors"
      >
        <Plus className="w-3 h-3" aria-hidden />
      </button>
    </div>
  )
}
