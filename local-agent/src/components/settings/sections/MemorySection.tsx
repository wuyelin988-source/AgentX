import { useState, useEffect } from 'react'
import { Trash2,  } from 'lucide-react'
import { getBackendUrl } from '@/lib/api'

export function MemorySection() {
  const [profile, setProfile] = useState('')
  const [memoryDir, setMemoryDir] = useState('')
  const [files, setFiles] = useState<Array<{ path: string; size: number; is_user_profile?: boolean }>>([])
  const [selectedMemory, setSelectedMemory] = useState<{ path: string; content: string } | null>(null)
  const [status, setStatus] = useState('')
  const [saving, setSaving] = useState(false)

  const loadMemory = async () => {
    try {
      const res = await fetch(`${getBackendUrl()}/api/memory`)
      const data = await res.json()
      setProfile(data.user_profile || '')
      setMemoryDir(data.dir || '')
      setFiles(data.files || [])
    } catch (error) {
      setStatus(error instanceof Error ? error.message : '读取记忆失败')
    }
  }

  useEffect(() => {
    void loadMemory()
  }, [])

  const saveProfile = async () => {
    setSaving(true)
    setStatus('正在保存 USER.md...')
    try {
      const res = await fetch(`${getBackendUrl()}/api/memory/user`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ content: profile }),
      })
      if (!res.ok) {
        const text = await res.text()
        throw new Error(text || '保存失败')
      }
      setStatus('已保存用户画像，后续对话会自动读取。')
      await loadMemory()
    } catch (error) {
      setStatus(error instanceof Error ? error.message : '保存记忆失败')
    } finally {
      setSaving(false)
    }
  }

  const openMemoryFile = async (path: string) => {
    try {
      const res = await fetch(`${getBackendUrl()}/api/memory/file/${encodeURIComponent(path)}`)
      const data = await res.json()
      if (!res.ok) throw new Error(data?.detail || '读取记忆文件失败')
      setSelectedMemory({ path: data.path, content: data.content })
    } catch (error) {
      setStatus(error instanceof Error ? error.message : '读取记忆文件失败')
    }
  }

  const deleteMemoryFile = async (path: string) => {
    try {
      const res = await fetch(`${getBackendUrl()}/api/memory/file/${encodeURIComponent(path)}`, { method: 'DELETE' })
      const data = await res.json().catch(() => null)
      if (!res.ok) throw new Error(data?.detail || '删除记忆失败')
      setSelectedMemory(null)
      setStatus('已删除记忆文件，并清理索引。')
      await loadMemory()
    } catch (error) {
      setStatus(error instanceof Error ? error.message : '删除记忆失败')
    }
  }

  return (
    <section className="max-w-[820px] space-y-5">
      <div>
        <h3 className="text-[24px] font-bold text-[#111827] dark:text-gray-100">记忆</h3>
        <p className="mt-1 text-[14px] text-[#9aa3b2] dark:text-white/45">
          管理 Agent X 的本地用户画像和长期记忆文件
        </p>
      </div>

      <div className="rounded-2xl border border-[#ececef] bg-white p-5 dark:border-white/10 dark:bg-white/5">
        <div className="mb-3 flex items-center justify-between gap-3">
          <div>
            <h4 className="text-[15px] font-semibold text-[#111827] dark:text-white">USER.md 用户画像</h4>
            <p className="mt-1 text-[13px] text-[#8a8a8a] dark:text-white/45">
              结构化偏好文件，会在执行任务时自动注入上下文。
            </p>
          </div>
          <button
            type="button"
            onClick={saveProfile}
            disabled={saving}
            className="rounded-lg bg-[#8b5cf6] px-4 py-2 text-[13px] font-medium text-white transition hover:bg-[#7c3aed] disabled:opacity-50"
          >
            {saving ? '保存中...' : '保存'}
          </button>
        </div>
        <textarea
          aria-label="USER.md 用户画像内容"
          placeholder="编辑 USER.md 用户画像"
          value={profile}
          onChange={(event) => setProfile(event.target.value)}
          spellCheck={false}
          className="h-[260px] w-full resize-none rounded-xl border border-[#ececef] bg-[#fbfbfc] px-3 py-3 font-mono text-[13px] leading-6 text-[#374151] outline-none focus:border-[#8b5cf6] dark:border-white/10 dark:bg-white/5 dark:text-white/80"
        />
      </div>

      <div className="rounded-2xl border border-[#ececef] bg-white p-5 dark:border-white/10 dark:bg-white/5">
        <h4 className="text-[15px] font-semibold text-[#111827] dark:text-white">记忆文件</h4>
        <p className="mt-1 break-all text-[13px] text-[#8a8a8a] dark:text-white/45">
          目录：{memoryDir || '加载中...'}
        </p>
        <div className="mt-4 max-h-[180px] overflow-y-auto rounded-xl border border-[#ececef] dark:border-white/10">
          {files.length === 0 ? (
            <div className="px-4 py-6 text-center text-[13px] text-[#8a8a8a]">暂无记忆文件</div>
          ) : (
            files.slice(0, 80).map((file) => (
              <div key={file.path} className="flex items-center justify-between gap-3 border-b border-[#f0f1f3] px-4 py-2.5 text-[13px] last:border-b-0 dark:border-white/10">
                <button type="button" onClick={() => openMemoryFile(file.path)} className="min-w-0 truncate text-left text-[#374151] hover:text-[#8b5cf6] dark:text-white/75">
                  {file.path}
                </button>
                <div className="flex shrink-0 items-center gap-2">
                  <span className="text-[#8a8a8a]">{file.size}B</span>
                  {!file.is_user_profile && (
                    <button type="button" onClick={() => deleteMemoryFile(file.path)} className="rounded-md p-1 text-red-500 hover:bg-red-50 dark:hover:bg-red-500/10" aria-label="删除记忆文件">
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      {selectedMemory && (
        <div className="rounded-2xl border border-[#ececef] bg-white p-5 dark:border-white/10 dark:bg-white/5">
          <h4 className="text-[15px] font-semibold text-[#111827] dark:text-white">{selectedMemory.path}</h4>
          <pre className="mt-3 max-h-[260px] overflow-auto whitespace-pre-wrap rounded-xl bg-[#111827] p-3 text-[12px] leading-5 text-white">
            {selectedMemory.content}
          </pre>
        </div>
      )}

      {status && (
        <div className="rounded-xl border border-[#ececef] bg-[#f8f8f9] px-4 py-3 text-[13px] text-[#697386] dark:border-white/10 dark:bg-white/5 dark:text-white/60">
          {status}
        </div>
      )}
    </section>
  )
}