
export function ThemeMock({ light, dark }: { light?: boolean; dark?: boolean }) {
  return (
    <div className={`h-full p-4 ${dark ? 'bg-[#1f2937]' : light ? 'bg-[#f3f4f6]' : ''}`}>
      <div className={`mb-2 h-2 w-16 rounded ${dark ? 'bg-slate-500' : 'bg-slate-300'}`} />
      <div className={`mb-2 h-2 w-24 rounded ${dark ? 'bg-slate-500' : 'bg-slate-300'}`} />
      <div className={`h-2 w-14 rounded ${dark ? 'bg-slate-500' : 'bg-slate-300'}`} />
    </div>
  )
}
