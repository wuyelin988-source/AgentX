import { Lock, Folder } from 'lucide-react'
import { useSettingsStore } from '@/stores'

export function DataPrivacySection() {
  return (
    <section className="flex min-h-full flex-col">
      <div>
        <h3 className="text-[24px] font-bold text-[#111827] dark:text-gray-100">数据与隐私</h3>
        <p className="mt-1 text-[14px] text-[#9aa3b2] dark:text-white/45">
          管理您的数据存储与隐私偏好
        </p>
      </div>
      <div className="mt-6 space-y-4">
        <div className="rounded-xl border border-[#ececef] bg-white p-6 dark:border-white/10 dark:bg-white/5">
          <div className="flex items-center gap-3">
            <Lock className="h-5 w-5 text-[#8b5cf6]" />
            <h4 className="text-[16px] font-semibold text-[#111827] dark:text-white">本地优先</h4>
          </div>
          <p className="mt-3 text-[14px] text-[#6b7280] dark:text-white/55">
            Agent X 所有数据均存储在本地设备，不会上传至云端服务器。对话记录、模型配置、偏好设置均保存在本地数据库中。
          </p>
        </div>
        <div className="rounded-xl border border-[#ececef] bg-white p-6 dark:border-white/10 dark:bg-white/5">
          <div className="flex items-center gap-3">
            <Folder className="h-5 w-5 text-[#8b5cf6]" />
            <h4 className="text-[16px] font-semibold text-[#111827] dark:text-white">工作目录</h4>
          </div>
          <p className="mt-3 text-[14px] text-[#6b7280] dark:text-white/55">
            当前工作目录：{useSettingsStore.getState().workDir || '(未设置)'}
          </p>
        </div>
      </div>
    </section>
  )
}
