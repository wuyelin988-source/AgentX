
export function SettingRow({ title, desc, enabled }: { title: string; desc: string; enabled?: boolean }) {
  return (
    <div className="flex items-center border-b border-[#f0f1f3] px-4 py-3 last:border-b-0 dark:border-white/10">
      <div className="min-w-0 flex-1">
        <span className="text-[14px] text-[#111827] dark:text-white">{title}</span>
        <span className="ml-2 text-[13px] text-[#9aa3b2]">{desc}</span>
      </div>
      <span className={`relative h-[18px] w-[32px] rounded-full ${enabled ? 'bg-[#2f6fdd]' : 'bg-[#dedfe3]'}`}>
        <span className={`absolute top-[2px] h-[14px] w-[14px] rounded-full bg-white transition ${enabled ? 'left-[16px]' : 'left-[2px]'}`} />
      </span>
    </div>
  )
}