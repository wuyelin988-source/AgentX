import { useState, useCallback } from 'react'
import { getBackendUrl } from '@/lib/api'
import { cn } from '@/lib/utils'
import { Search, Globe, DollarSign, Scale, Heart, Receipt, Newspaper, Loader2, Clock, ChevronDown, ChevronUp } from 'lucide-react'

const CATEGORIES = [
  { id: 'internet', label: '通用', icon: Globe },
  { id: 'finance', label: '财经', icon: DollarSign },
  { id: 'law', label: '法律', icon: Scale },
  { id: 'medical', label: '医学', icon: Heart },
  { id: 'tax', label: '税务', icon: Receipt },
  { id: 'news_center', label: '中央新闻', icon: Newspaper },
]

const TIME_RANGES = [
  { id: 'all', label: '不限' },
  { id: 'past_day', label: '24小时' },
  { id: 'past_week', label: '一周' },
  { id: 'past_month', label: '一月' },
  { id: 'past_year', label: '一年' },
]

interface SearchResult {
  title?: string
  url?: string
  snippet?: string
  content?: string
  source?: string
}

export function SearchPanel() {
  const [query, setQuery] = useState('')
  const [category, setCategory] = useState('internet')
  const [timeRange, setTimeRange] = useState('all')
  const [loading, setLoading] = useState(false)
  const [results, setResults] = useState<SearchResult[]>([])
  const [showAdvanced, setShowAdvanced] = useState(false)

  const handleSearch = useCallback(async () => {
    if (!query.trim()) return
    setLoading(true)
    setResults([])
    try {
      const res = await fetch(`${getBackendUrl()}/api/search`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          queries: [query],
          category,
          time_range: timeRange,
        }),
      })
      const data = await res.json()
      setResults(data.results || data.data || [])
    } catch (e: any) {
      setResults([{ title: '搜索失败', content: e.message }])
    }
    setLoading(false)
  }, [query, category, timeRange])

  const activeCategory = CATEGORIES.find(c => c.id === category)!

  return (
    <div className="space-y-3">
      {/* Search Input */}
      <div className="flex gap-2">
        <div className="flex-1 relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
          <input
            type="text" value={query} onChange={e => setQuery(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && handleSearch()}
            placeholder="搜索..."
            className="w-full pl-9 pr-3 py-2.5 text-sm border rounded-lg bg-transparent focus:border-[#5d63f0] focus:ring-1 focus:ring-[#5d63f0] outline-none"
          />
        </div>
        <button onClick={handleSearch} disabled={loading || !query.trim()}
          className="px-4 py-2.5 rounded-lg text-sm font-medium text-white bg-[#5d63f0] hover:bg-[#4f54d4] disabled:opacity-50 flex items-center gap-1.5">
          {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
          搜索
        </button>
      </div>

      {/* Category Tabs */}
      <div className="flex gap-1 flex-wrap">
        {CATEGORIES.map(cat => {
          const Icon = cat.icon
          return (
            <button key={cat.id} onClick={() => setCategory(cat.id)}
              className={cn(
                'flex items-center gap-1 px-2.5 py-1 rounded-md text-xs font-medium transition-all',
                category === cat.id
                  ? 'bg-[#5d63f0] text-white'
                  : 'bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-400'
              )}>
              <Icon className="w-3 h-3" />
              {cat.label}
            </button>
          )
        })}
      </div>

      {/* Advanced Options */}
      <button onClick={() => setShowAdvanced(!showAdvanced)}
        className="flex items-center gap-1 text-xs text-gray-400 hover:text-gray-600">
        {showAdvanced ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
        高级选项
      </button>
      {showAdvanced && (
        <div className="flex items-center gap-2">
          <Clock className="w-3 h-3 text-gray-400" />
          <span className="text-xs text-gray-400">时间范围:</span>
          <div className="flex gap-1">
            {TIME_RANGES.map(tr => (
              <button key={tr.id} onClick={() => setTimeRange(tr.id)}
                className={cn(
                  'px-2 py-0.5 rounded text-xs',
                  timeRange === tr.id
                    ? 'bg-[#5d63f0]/10 text-[#5d63f0] font-medium'
                    : 'text-gray-400 hover:text-gray-600'
                )}>
                {tr.label}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Loading */}
      {loading && (
        <div className="flex items-center gap-2 text-sm text-gray-400 py-4 justify-center">
          <Loader2 className="w-4 h-4 animate-spin" />
          在 {activeCategory.label} 频道搜索中...
        </div>
      )}

      {/* Results */}
      {!loading && results.length > 0 && (
        <div className="space-y-2">
          <div className="text-xs text-gray-400">{results.length} 条结果</div>
          {results.map((r, i) => (
            <div key={i} className="bg-gray-50 dark:bg-gray-800 rounded-lg p-3 space-y-1.5 hover:bg-gray-100 dark:hover:bg-gray-750 transition-colors">
              {r.title && (
                <div className="text-sm font-medium">
                  {r.url ? (
                    <a href={r.url} target="_blank" rel="noopener noreferrer" className="text-[#5d63f0] hover:underline">{r.title}</a>
                  ) : r.title}
                </div>
              )}
              {(r.snippet || r.content) && (
                <p className="text-xs text-gray-500 line-clamp-3">{r.snippet || r.content}</p>
              )}
              {r.url && (
                <div className="text-[10px] text-gray-400 truncate">{r.url}</div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
