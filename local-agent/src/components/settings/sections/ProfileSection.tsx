import { UserCircle,  } from 'lucide-react'

export function ProfileSection() {
  return (
    <section className="space-y-5">
      <div>
        <h3 className="text-[24px] font-bold text-[#111827] dark:text-gray-100">个人信息</h3>
        <p className="mt-1 text-[14px] text-[#9aa3b2] dark:text-white/45">
          查看与管理当前登录账号
        </p>
      </div>
      <div className="flex h-[196px] flex-col items-center justify-center rounded-xl border border-[#ececef] bg-white dark:border-white/10 dark:bg-white/5">
        <div className="flex h-[72px] w-[72px] items-center justify-center rounded-full bg-[#f3f3f5] text-[#707070] shadow-sm dark:bg-white/10 dark:text-white/65">
          <UserCircle className="h-10 w-10" />
        </div>
        <p className="mt-4 text-[18px] font-semibold text-[#111827] dark:text-white">Agent X 本地用户</p>
        <p className="mt-1 text-[13px] text-[#9aa3b2] dark:text-white/45">用户 ID：local-agent</p>
      </div>
      <button className="mx-auto block rounded-md bg-[#8b5cf6] px-10 py-2.5 text-[14px] font-medium text-white hover:bg-[#7c3aed]">
        退出登录
      </button>
    </section>
  )
}
