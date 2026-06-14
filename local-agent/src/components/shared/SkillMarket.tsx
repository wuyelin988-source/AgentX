import { useEffect, useRef, useState } from 'react'
import {Check, Search, Package, Star, X, Upload, ToggleLeft, ToggleRight, Box, FileDown, WandSparkles, MoreHorizontal, Play, Trash2, Maximize2, Minimize2, Cloud} from 'lucide-react'
import { useSettingsStore, useSkillsStore } from '@/stores'

interface SkillMarketProps {
  open: boolean
  onClose: () => void
}

export function SkillMarket({ open, onClose }: SkillMarketProps) {
  const { skills, builtinTools, load, installSkill, deleteSkill } = useSkillsStore()
  const setPendingSkill = useSettingsStore((s) => s.setPendingSkill)
  const [search, setSearch] = useState('')
  const [tab, setTab] = useState<'all' | 'builtin' | 'installed'>('all')
  const [addOpen, setAddOpen] = useState(false)
  const [notice, setNotice] = useState('')
  const [fullscreen, setFullscreen] = useState(false)
  const addRef = useRef<HTMLDivElement>(null)
  const [, setCloudStatus] = useState<any>(null)

  useEffect(() => {
    if (open) { void load(); checkCloudStatus() }
  }, [open, load])

  useEffect(() => {
    const onClick = (event: MouseEvent) => {
      if (addRef.current && !addRef.current.contains(event.target as Node)) {
        setAddOpen(false)
      }
    }
    document.addEventListener('mousedown', onClick)
    return () => document.removeEventListener('mousedown', onClick)
  }, [])

  const checkCloudStatus = async () => {
    try {
      const url = await window.electronAPI?.app?.getBackendUrl?.() || 'http://127.0.0.1:18722'
      const res = await fetch(`${url}/api/skills/cloud/status`)
      const data = await res.json()
      setCloudStatus(data)
    } catch { setCloudStatus(null) }
  }

  const handleCloudSync = async (name: string) => {
    try {
      const url = await window.electronAPI?.app?.getBackendUrl?.() || 'http://127.0.0.1:18722'
      const res = await fetch(`${url}/api/skills/upload`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, source: 'user' }),
      })
      const data = await res.json()
      if (data.ok) {
        setNotice(`技能 ${name} 已同步到云端`)
        checkCloudStatus()
      } else {
        setNotice(data.error || '同步失败')
      }
    } catch {
      setNotice('云同步服务不可用，请检查网络配置')
    }
  }

  if (!open) return null

  const handleUpload = async () => {
    setAddOpen(false)
    try {
      const files = await window.electronAPI.fs.selectFiles()
      if (!files.length) {
        setNotice('')
        return
      }
      for (const file of files) {
        await installSkill(file)
      }
      setNotice(`已安装 ${files.length} 个技能包。可在“用户安装”中查看，并用 [skillName] 触发。`)
      setTab('installed')
    } catch (error) {
      setNotice(error instanceof Error ? error.message : '上传入口打开失败，请确认桌面端文件权限。')
    }
  }

  const handleGenerate = () => {
    setAddOpen(false)
    setNotice('“通过 Agent X 生成”会进入 skill_creator 引导：描述你的业务流程后生成 SKILL.md。')
  }

  const handleGithub = () => {
    setAddOpen(false)
    setNotice('“从 GitHub 导入”需要粘贴仓库地址；后续会校验仓库根目录或子目录中的 SKILL.md。')
  }

  const handleDeleteSkill = async (name: string, source: string) => {
    if (source === 'builtin') {
      setNotice('内置技能是 Agent X 基础能力，不能删除。')
      return
    }
    try {
      await deleteSkill(name)
      setNotice(`已移除技能：${name}`)
      await load()
    } catch (error) {
      setNotice(error instanceof Error ? error.message : '删除技能失败')
    }
  }

  const handleUseSkill = (name: string) => {
    setPendingSkill(name)
    setNotice(`已选择技能：${name}`)
    onClose()
  }

  const filteredBuiltinTools = builtinTools.filter((s) =>
    String(s.name).toLowerCase().includes(search.toLowerCase()) ||
    String(s.description).toLowerCase().includes(search.toLowerCase())
  )

  const filteredSkills = skills.filter((s) =>
    String(s.name).toLowerCase().includes(search.toLowerCase()) ||
    String(s.description).toLowerCase().includes(search.toLowerCase())
  )
  const installedSkills = filteredSkills.filter((skill) => skill.source !== 'builtin')

  const allItems = [
    ...filteredBuiltinTools.map((tool) => ({
      name: tool.name,
      description: tool.description,
      source: tool.source,
      installed: true,
    })),
    ...filteredSkills.map((skill) => ({
      name: skill.name,
      description: skill.description,
      source: skill.source,
      installed: true,
    })),
  ]
  const builtinItems = allItems.filter((item) => item.source === 'builtin')
  const installedItems = installedSkills.map((skill) => ({
    name: skill.name,
    description: skill.description,
    source: skill.source,
    installed: true,
  }))
  const visibleItems = tab === 'builtin'
    ? builtinItems
    : tab === 'installed'
      ? installedItems
      : allItems

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div className="absolute inset-0 bg-black/45 dark:bg-black/70" onClick={onClose} />
      <div className={`relative z-10 flex flex-col overflow-hidden border border-[#ececef] bg-white text-[#1f1f1f] shadow-2xl dark:border-white/10 dark:bg-[#1f2023] dark:text-white ${
        fullscreen
          ? 'h-[calc(100vh-28px)] w-[calc(100vw-28px)] rounded-2xl'
          : 'h-[760px] max-h-[90vh] w-[1080px] max-w-[94vw] rounded-2xl'
      }`}>
        <header className="flex shrink-0 flex-col gap-1 border-b border-[#ececef] px-5 pb-3 pt-4 dark:border-white/10">
          <div className="flex items-start justify-between gap-2">
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <Package className="h-4 w-4 text-[#5d63f0]" />
                <h2 className="text-lg font-bold">技能</h2>
              </div>
              <p className="mt-0.5 text-xs text-[#707070] dark:text-white/55">
                为 Agent X 提供预封装且可重复的最佳实践与工具
              </p>
            </div>
            <div className="flex shrink-0 items-center gap-1">
              <button
                type="button"
                className="rounded-lg p-1.5 text-[#8a8a8a] hover:bg-[#f3f3f5] hover:text-[#535353] dark:text-white/50 dark:hover:bg-white/10"
                onClick={() => setFullscreen((value) => !value)}
                aria-label={fullscreen ? '还原技能窗口' : '全屏技能窗口'}
                title={fullscreen ? '还原' : '全屏'}
              >
                {fullscreen ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
              </button>
              <button
                type="button"
                className="rounded-lg p-1.5 text-[#8a8a8a] hover:bg-[#f3f3f5] hover:text-[#535353] dark:text-white/50 dark:hover:bg-white/10"
                onClick={onClose}
                aria-label="关闭"
                title="关闭"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          </div>
        </header>

        <div className="flex shrink-0 items-center gap-3 border-b border-[#ececef] px-5 py-3 dark:border-white/10">
          <div className="flex min-w-0 flex-1 items-center gap-2 rounded-xl border border-[#ececef] bg-[#f8f8f9] px-3 py-2 dark:border-white/10 dark:bg-white/5">
            <Search className="h-3.5 w-3.5 text-[#8a8a8a]" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="搜索技能..."
              className="min-w-0 flex-1 bg-transparent text-sm outline-none placeholder:text-[#8a8a8a]"
            />
          </div>
          <div ref={addRef} className="relative">
            <button
              type="button"
              onClick={() => setAddOpen((v) => !v)}
              className="flex items-center gap-1.5 rounded-xl bg-[#5d63f0] px-3 py-2 text-xs font-medium text-white shadow-sm hover:bg-[#4f55d8]"
            >
              <Upload className="h-3.5 w-3.5" />
              添加技能
            </button>
            {addOpen && (
              <div className="absolute right-0 top-[calc(100%+8px)] z-20 w-[224px] overflow-hidden rounded-xl border border-[#ececef] bg-white p-2 shadow-[0_14px_40px_rgba(15,23,42,0.16)] dark:border-white/10 dark:bg-[#26272b]">
                <AddSkillItem
                  icon={Upload}
                  title="上传技能"
                  desc="上传 zip 包，必须含 SKILL.md 文件"
                  onClick={handleUpload}
                />
                <AddSkillItem
                  icon={WandSparkles}
                  title="通过 Agent X 生成"
                  desc="描述业务流程，自动生成 SKILL.md"
                  onClick={handleGenerate}
                />
                <AddSkillItem
                  icon={FileDown}
                  title="从 GitHub 导入"
                  desc="粘贴一个仓库链接以开始"
                  onClick={handleGithub}
                />
              </div>
            )}
          </div>
        </div>

        {notice && (
          <div className="mx-5 mt-3 rounded-xl border border-[#ececef] bg-[#f8f8f9] px-3 py-2 text-xs text-[#697386] dark:border-white/10 dark:bg-white/5 dark:text-white/60">
            {notice}
          </div>
        )}

        <div className="flex gap-1 px-5 pt-3">
          {(['all', 'builtin', 'installed'] as const).map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setTab(t)}
              className={`rounded-lg px-3 py-1.5 text-xs transition ${
                tab === t
                  ? 'bg-[#f3f3f5] text-[#1f1f1f] dark:bg-white/10 dark:text-white'
                  : 'text-[#707070] hover:bg-[#f8f8f9] dark:text-white/55 dark:hover:bg-white/8'
              }`}
            >
              {t === 'all' ? `全部 (${allItems.length})` :
               t === 'builtin' ? `内置 (${builtinItems.length})` :
               `用户安装 (${installedItems.length})`}
            </button>
          ))}
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto p-5">
          {visibleItems.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-12 text-center">
              <Star className="mb-3 h-8 w-8 text-[#8a8a8a]" />
              <p className="text-sm text-[#707070] dark:text-white/55">暂无匹配技能</p>
            </div>
          ) : (
            <div className={`grid gap-3 ${fullscreen ? 'grid-cols-3' : 'grid-cols-2'}`}>
              {visibleItems.map((item) => (
                <SkillCard
                  key={`${item.source}-${item.name}`}
                  name={item.name}
                  description={item.description}
                  source={item.source}
                  installed={item.installed}
                  onDelete={() => handleDeleteSkill(item.name, item.source)}
                  onUse={() => handleUseSkill(item.name)}
                  onCloudSync={handleCloudSync}
                />
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

interface AddSkillItemProps {
  icon: typeof Box
  title: string
  desc: string
  onClick: () => void
}

function AddSkillItem({ icon: Icon, title, desc, onClick }: AddSkillItemProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="flex w-full items-center gap-3 rounded-lg px-2 py-2.5 text-left hover:bg-[#f3f3f5] dark:hover:bg-white/8"
    >
      <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#f3f3f5] text-[#8a8a8a] dark:bg-white/10 dark:text-white/55">
        <Icon className="h-4 w-4" />
      </span>
      <span className="min-w-0">
        <span className="block text-[14px] font-medium text-[#111827] dark:text-white">{title}</span>
        <span className="mt-0.5 block truncate text-[12px] text-[#8a8a8a] dark:text-white/45">{desc}</span>
      </span>
    </button>
  )
}

interface SkillCardProps {
  name: string
  description: string
  source: string
  installed?: boolean
  onDelete: () => void
  onUse: () => void
  onCloudSync?: (name: string) => void
}

function SkillCard({ name, description, source, installed, onDelete, onUse, onCloudSync }: SkillCardProps) {
  const [menuOpen, setMenuOpen] = useState(false)

  return (
    <div className="group relative flex min-h-[116px] cursor-pointer flex-col rounded-xl border border-[#ececef] bg-white p-4 shadow-sm transition hover:border-[#d8d8dc] dark:border-white/10 dark:bg-white/5 dark:hover:border-white/20">
      <div className="flex items-start justify-between gap-3">
        <span className="min-w-0 truncate text-sm font-semibold text-[#1f1f1f] dark:text-white">{name}</span>
        <div className="flex shrink-0 items-center gap-1">
          {installed ? (
            <ToggleRight className="h-6 w-10 text-emerald-500" />
          ) : (
            <ToggleLeft className="h-6 w-10 text-[#8a8a8a]" />
          )}
          <button
            type="button"
            onClick={(event) => {
              event.stopPropagation()
              setMenuOpen((v) => !v)
            }}
            className="rounded-lg p-1 text-[#707070] transition hover:bg-[#f3f3f5] hover:text-[#1f1f1f] dark:text-white/50 dark:hover:bg-white/10"
            aria-label="技能菜单"
            title="技能菜单"
          >
            <MoreHorizontal className="h-4 w-4" />
          </button>
        </div>
      </div>
      {menuOpen && (
        <div className="absolute right-3 top-10 z-10 w-[122px] overflow-hidden rounded-xl border border-[#ececef] bg-white p-1.5 shadow-[0_14px_40px_rgba(15,23,42,0.16)] dark:border-white/10 dark:bg-[#26272b]">
          <button
            type="button"
            onClick={(event) => {
              event.stopPropagation()
              setMenuOpen(false)
              onUse()
            }}
            className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-[13px] text-[#1f1f1f] hover:bg-[#f3f3f5] dark:text-white dark:hover:bg-white/8"
          >
            <Play className="h-3.5 w-3.5" />
            立即使用
          </button>
          {source !== 'builtin' && (
            <button
              type="button"
              onClick={(event) => {
                event.stopPropagation()
                setMenuOpen(false)
                onCloudSync?.(name)
              }}
              className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-[13px] text-[#5d63f0] hover:bg-[#5d63f0]/5 dark:hover:bg-[#5d63f0]/10"
            >
              <Cloud className="h-3.5 w-3.5" />
              同步到云端
            </button>
          )}
          <button
            type="button"
            onClick={(event) => {
              event.stopPropagation()
              setMenuOpen(false)
              onDelete()
            }}
            className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-[13px] text-red-600 hover:bg-red-50 dark:hover:bg-red-500/10"
          >
            <Trash2 className="h-3.5 w-3.5" />
            移除
          </button>
        </div>
      )}
      <p className="mt-2 line-clamp-3 text-xs leading-relaxed text-[#707070] dark:text-white/55">{description}</p>
      <div className="mt-auto flex items-center justify-between pt-3">
        <span className="rounded-full bg-[#f3f3f5] px-2 py-0.5 text-[10px] text-[#707070] dark:bg-white/10 dark:text-white/55">
          {source === 'builtin' ? '内置' : source}
        </span>
        {installed && (
          <span className="flex items-center gap-0.5 rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] text-emerald-600 dark:bg-emerald-500/10 dark:text-emerald-300">
            <Check className="h-2.5 w-2.5" />
            已启用
          </span>
        )}
      </div>
    </div>
  )
}

export default SkillMarket
