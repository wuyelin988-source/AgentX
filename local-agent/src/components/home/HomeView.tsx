import { Zap, Clock, LayoutGrid } from 'lucide-react'
import { cn } from '@/lib/utils'
import mascotImg from '@/assets/home-mascot.png'

interface Props {
  onQuickSend: (text: string, attachments?: string[]) => void
  onExplore?: () => void
}

const FEATURE_CARDS = [
  {
    id: 'skills',
    icon: Zap,
    title: '安装技能',
    desc: '浏览并安装技能包，扩展能力',
    borderColor: 'border-l-orange-400',
    iconColor: 'text-orange-500',
    prompt: '帮我浏览技能列表，推荐适合的技能包',
  },
  {
    id: 'office',
    icon: LayoutGrid,
    title: '写文档做PPT',
    desc: 'Word/Excel/PPT 一键生成',
    borderColor: 'border-l-blue-400',
    iconColor: 'text-blue-500',
    prompt: '帮我生成一份文档（Word/PPT/Excel），我会告诉你主题',
  },
  {
    id: 'schedule',
    icon: Clock,
    title: '定时任务',
    desc: '设好规则自动执行，不用你管',
    borderColor: 'border-l-violet-400',
    iconColor: 'text-violet-500',
    prompt: '帮我设置一个定时任务，告诉我时间和要做什么',
  },
]

export function HomeView({ onQuickSend }: Props) {
  return (
    <div className="flex-1 overflow-y-auto bg-[hsl(var(--background))]">
      <div className="max-w-[640px] mx-auto px-8 pt-[8vh] pb-4 flex flex-col items-center">
        {/* Mascot */}
        <img
          src={mascotImg}
          alt=""
          width={160}
          height={160}
          className="w-[128px] h-[128px] rounded-[28px] object-cover mb-5 select-none block shadow-sm ring-1 ring-[#ececef] dark:ring-white/10"
          draggable={false}
        />

        {/* Title */}
        <h1 className="text-[22px] font-semibold text-[#1f1f1f] dark:text-gray-100 mb-1.5 text-center tracking-tight">
          你的全能工作伙伴
        </h1>

        {/* Subtitle */}
        <p className="text-[13px] text-[#707070] dark:text-gray-400 text-center mb-5">
          随时随地召唤、7×24小时运行、本地部署、安全高效
        </p>

        {/* Feature Cards — compact 3-column quick actions */}
        <div className="w-full grid grid-cols-3 gap-2 lx-stagger-enter">
          {FEATURE_CARDS.map((card) => {
            const Icon = card.icon
            return (
              <button
                key={card.id}
                type="button"
                onClick={() => onQuickSend(card.prompt)}
                aria-label={`${card.title}：${card.desc}`}
                title={card.title}
                className={cn(
                  'lx-feature-card',
                  card.borderColor
                )}
              >
                <div className={cn('mb-1', card.iconColor)}>
                  <Icon className="w-4 h-4" />
                </div>
                <p className="text-[13px] font-medium text-gray-800 dark:text-gray-200 leading-tight">
                  {card.title}
                </p>
                <p className="text-[11px] text-gray-400 dark:text-gray-500 leading-snug">
                  {card.desc}
                </p>
              </button>
            )
          })}
        </div>
      </div>
    </div>
  )
}
