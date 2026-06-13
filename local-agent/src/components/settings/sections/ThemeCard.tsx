import { ThemeMock } from './ThemeMock'

export function ThemeCard({
  label,
  selected,
  onClick,
  mode,
}: {
  label: string
  selected: boolean
  onClick: () => void
  mode: 'light' | 'dark' | 'system'
}) {
  return (
    <button type="button" onClick={onClick} className="text-center">
      <div className={`h-[112px] overflow-hidden rounded-xl border-2 ${selected ? 'border-[#7c3cff]' : 'border-transparent'} bg-[#f3f3f5] shadow-sm`}>
        {mode === 'light' && <ThemeMock light />}
        {mode === 'dark' && <ThemeMock dark />}
        {mode === 'system' && (
          <div className="flex h-full">
            <div className="w-1/2"><ThemeMock light /></div>
            <div className="w-1/2"><ThemeMock dark /></div>
          </div>
        )}
      </div>
      <p className={`mt-2 text-[13px] ${selected ? 'text-[#7c3cff]' : 'text-[#697386]'}`}>{label}</p>
    </button>
  )
}
