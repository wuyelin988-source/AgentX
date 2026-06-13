
export function FeedbackSection() {
  return (
    <section className="flex min-h-full flex-col">
      <div>
        <h3 className="text-[24px] font-bold text-[#111827] dark:text-gray-100">提交反馈</h3>
        <p className="mt-1 text-[14px] text-[#9aa3b2] dark:text-white/45">
          用得不顺心、遇到麻烦，或是有好点子？都可以在这里告诉我们，我们会认真倾听，让产品更懂你
        </p>
      </div>
      <div className="mt-6 space-y-7">
        <label className="block">
          <span className="text-[14px] font-medium text-[#111827] dark:text-white">问题描述 <span className="text-red-500">*</span></span>
          <div className="mt-2 rounded border border-[#9ca3af] bg-white dark:border-white/20 dark:bg-white/5">
            <textarea
              className="h-[176px] w-full resize-none bg-transparent px-3 py-3 text-[14px] outline-none placeholder:text-[#9aa3b2]"
              placeholder="请描述您的建议，支持上传、粘贴或拖拽附件（含截图与文件）"
              maxLength={300}
            />
            <div className="flex items-center justify-between px-3 pb-3 text-[13px] text-[#6b7280]">
              <span>🔗 添加附件 0/5</span>
              <span>0/300</span>
            </div>
          </div>
        </label>
        <label className="block max-w-[260px]">
          <span className="text-[14px] font-medium text-[#111827] dark:text-white">手机号（选填）</span>
          <p className="mt-2 text-[13px] text-[#9aa3b2]">允许我们通过这个手机号向您了解详细信息，以便为您提供更好的服务</p>
          <input className="mt-3 h-9 w-full rounded border border-[#d9dce3] bg-white px-3 text-sm outline-none dark:border-white/10 dark:bg-white/5" />
        </label>
        <label className="flex items-center gap-2 text-[13px] text-[#8a8a8a]">
          <input type="checkbox" defaultChecked className="h-4 w-4 accent-[#8b5cf6]" />
          上传日志，仅用于排查问题，可能包含对话记录、设备信息等数据。
        </label>
      </div>
      <button className="mt-auto self-end rounded-lg bg-[#c4a8f5] px-12 py-3 text-[14px] font-medium text-white">
        提交
      </button>
    </section>
  )
}
