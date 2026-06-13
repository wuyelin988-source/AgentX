import { MessageCircle } from 'lucide-react'

export function ChannelsSection() {
  return (
    <section className="flex min-h-full flex-col">
      <div>
        <h3 className="text-[24px] font-bold text-[#111827] dark:text-gray-100">频道</h3>
        <p className="mt-1 text-[14px] text-[#9aa3b2] dark:text-white/45">
          管理 WPS 协作频道与消息推送
        </p>
      </div>
      <div className="mt-6 space-y-6">
        <div className="rounded-xl border border-[#ececef] bg-white p-6 dark:border-white/10 dark:bg-white/5">
          <div className="flex items-center gap-3">
            <MessageCircle className="h-5 w-5 text-[#8b5cf6]" />
            <h4 className="text-[16px] font-semibold text-[#111827] dark:text-white">协作频道</h4>
          </div>
          <p className="mt-3 text-[14px] text-[#6b7280] dark:text-white/55">
            连接 WPS 协作，接收团队消息与文件更新通知。本地版本暂未集成协作频道功能。
          </p>
          <button
            className="mt-4 rounded-lg bg-[#c4a8f5] px-6 py-2 text-[14px] font-medium text-white disabled:opacity-50"
            disabled
          >
            即将推出
          </button>
        </div>
      </div>
    </section>
  )
}
