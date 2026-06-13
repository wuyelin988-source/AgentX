import { useSettingsStore } from '@/stores'

export function GeneralSection() {
  const { mode, setMode, theme, setTheme } = useSettingsStore()

  return (
    <section className="flex min-h-full flex-col">
      <div>
        <h3 className="text-[24px] font-bold text-[#111827] dark:text-gray-100">通用</h3>
        <p className="mt-1 text-[14px] text-[#9aa3b2] dark:text-white/45">
          基本设置与偏好配置
        </p>
      </div>
      <div className="mt-6 space-y-6">
        <div className="rounded-xl border border-[#ececef] bg-white p-6 dark:border-white/10 dark:bg-white/5">
          <h4 className="text-[16px] font-semibold text-[#111827] dark:text-white">主题</h4>
          <div className="mt-3 flex gap-3">
            {(['light', 'dark', 'system'] as const).map((t) => (
              <button
                key={t}
                onClick={() => setTheme(t)}
                className={`rounded-lg border px-4 py-2 text-[14px] ${theme === t ? 'border-[#8b5cf6] bg-[#f3f0ff] text-[#8b5cf6]' : 'border-[#d9dce3] text-gray-600'}`}
              >
                {t === 'light' ? '浅色' : t === 'dark' ? '深色' : '跟随系统'}
              </button>
            ))}
          </div>
        </div>
        <div className="rounded-xl border border-[#ececef] bg-white p-6 dark:border-white/10 dark:bg-white/5">
          <h4 className="text-[16px] font-semibold text-[#111827] dark:text-white">默认模式</h4>
          <div className="mt-3 flex gap-3">
            {(['craft', 'plan', 'ask', 'research'] as const).map((m) => (
              <button
                key={m}
                onClick={() => setMode(m)}
                className={`rounded-lg border px-4 py-2 text-[14px] ${mode === m ? 'border-[#8b5cf6] bg-[#f3f0ff] text-[#8b5cf6]' : 'border-[#d9dce3] text-gray-600'}`}
              >
                {m === 'craft' ? 'Craft' : m === 'plan' ? 'Plan' : m === 'ask' ? 'Ask' : 'Research'}
              </button>
            ))}
          </div>
        </div>
      </div>
    </section>
  )
}
