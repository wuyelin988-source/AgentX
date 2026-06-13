import mascotImg from '@/assets/home-mascot.png'


export function AboutSection() {
  return (
    <section className="flex min-h-full flex-col">
      <div>
        <h3 className="text-[24px] font-bold text-[#111827] dark:text-gray-100">关于我们</h3>
        <p className="mt-1 text-[14px] text-[#9aa3b2] dark:text-white/45">产品版本与版权信息</p>
      </div>
      <div className="flex flex-1 flex-col items-center justify-center pb-10">
        <img src={mascotImg} alt="Agent X" className="h-24 w-24 rounded-[22px] object-cover shadow-[0_18px_60px_rgba(93,99,240,0.18)]" draggable={false} />
        <h4 className="mt-7 text-[32px] font-bold tracking-tight text-[#111827] dark:text-white">Agent X</h4>
        <p className="mt-3 text-[14px] text-[#697386] dark:text-white/55">版本 v0.1.0</p>
        <p className="mt-8 text-[16px] text-[#697386] dark:text-white/60">Agent X 是您身边的本地 AI 办公助手，重塑创作与协作体验。</p>
        <button className="mt-10 rounded-xl bg-[#111827] px-12 py-3 text-[14px] font-semibold text-white shadow-lg">
          检查更新
        </button>
      </div>
      <p className="pb-7 text-center text-[12px] text-[#9aa3b2]">Copyright © 2026 Agent X. All Rights Reserved.</p>
    </section>
  )
}
