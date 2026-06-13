
export function PointsSection() {
  return (
    <section className="space-y-4">
      <div>
        <h3 className="text-[24px] font-bold text-[#111827] dark:text-gray-100">灵点详情</h3>
        <p className="mt-1 text-[14px] text-[#9aa3b2] dark:text-white/45">
          本地版本不消耗云端灵点
        </p>
      </div>
      <div className="rounded-xl border border-[#ececef] bg-white p-6 text-[14px] text-[#6b7280] dark:border-white/10 dark:bg-white/5 dark:text-white/55">
        Agent X 当前使用本地模型或自配置 API Key，暂无灵点计费。
      </div>
    </section>
  )
}
