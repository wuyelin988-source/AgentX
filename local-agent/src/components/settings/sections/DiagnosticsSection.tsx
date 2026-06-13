import { useState, useEffect } from 'react'
import { Check, Info, ClipboardCopy,  } from 'lucide-react'
import { buildOfflineDiagnosticChecks } from './buildOfflineDiagnosticChecks'
import { formatDiagnosticDetail } from './formatDiagnosticDetail'
import { diagnosticSuggestion } from './diagnosticSuggestion'
import {checkBackendHealth, getBackendStartupStatus, getDiagnostics, type BackendHealth, type BackendStartupStatus, type DiagnosticsResponse} from '@/lib/api'

export function DiagnosticsSection() {
  const [diagnostics, setDiagnostics] = useState<DiagnosticsResponse | null>(null)
  const [backendStatus, setBackendStatus] = useState<BackendStartupStatus | null>(null)
  const [backendHealth, setBackendHealth] = useState<BackendHealth | null>(null)
  const [diagnosticsError, setDiagnosticsError] = useState('')
  const [status, setStatus] = useState('')
  const [loading, setLoading] = useState(false)
  const [copied, setCopied] = useState(false)

  const loadDiagnostics = async () => {
    setLoading(true)
    setStatus('正在检查系统状态...')
    setDiagnosticsError('')
    try {
      const startup = await getBackendStartupStatus()
      setBackendStatus(startup)

      const health = await checkBackendHealth()
      setBackendHealth(health)
      if (!health.ok) {
        setDiagnostics(null)
        setDiagnosticsError(health.error || '后端健康检查失败')
        setStatus('后端暂不可用，已展示本地启动信息和处理建议。')
        return
      }

      const data = await getDiagnostics()
      setDiagnostics(data)
      setStatus(data.ok ? '系统核心能力正常。' : '部分能力需要处理，请查看下方详情。')
    } catch (error) {
      setDiagnostics(null)
      const message = error instanceof Error ? error.message : '读取系统诊断失败'
      setDiagnosticsError(message)
      setStatus(message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadDiagnostics()
  }, [])

  const checks = diagnostics?.checks || buildOfflineDiagnosticChecks(backendStatus, backendHealth, diagnosticsError)
  const order = ['backend', 'python', 'workspace', 'skills', 'memory', 'cron', 'wps', 'browser']
  const labels: Record<string, string> = {
    backend: '后端服务',
    python: 'Python 环境',
    workspace: '工作目录',
    skills: '技能系统',
    memory: '记忆系统',
    cron: '定时任务',
    wps: 'WPS 登录态',
    browser: '浏览器自动化',
  }

  const copyReport = async () => {
    const report = JSON.stringify({
      backendStartup: backendStatus,
      backendHealth,
      diagnostics,
      diagnosticsError,
      copiedAt: new Date().toISOString(),
    }, null, 2)
    try {
      await navigator.clipboard.writeText(report)
      setCopied(true)
      setTimeout(() => setCopied(false), 1800)
    } catch (error) {
      setStatus(error instanceof Error ? `复制失败：${error.message}` : '复制失败，请手动截图诊断信息。')
    }
  }

  return (
    <section className="max-w-[860px] space-y-5">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h3 className="text-[24px] font-bold text-[#111827] dark:text-gray-100">系统诊断</h3>
          <p className="mt-1 text-[14px] text-[#9aa3b2] dark:text-white/45">
            一键检查 Agent X 的本地后端、浏览器、WPS、记忆、技能和定时任务状态。
          </p>
        </div>
        <button
          type="button"
          onClick={loadDiagnostics}
          disabled={loading}
          className="rounded-lg bg-[#5d63f0] px-4 py-2 text-[13px] font-medium text-white transition hover:bg-[#4f55d8] disabled:opacity-50"
        >
          {loading ? '检查中...' : '重新检查'}
        </button>
        <button
          type="button"
          onClick={copyReport}
          disabled={!diagnostics && !backendStatus && !diagnosticsError}
          className="rounded-lg border border-[#e5e7eb] bg-white px-4 py-2 text-[13px] font-medium text-[#374151] transition hover:bg-[#f8f8f9] disabled:opacity-50 dark:border-white/10 dark:bg-white/10 dark:text-white"
        >
          <span className="inline-flex items-center gap-1.5">
            <ClipboardCopy className="h-3.5 w-3.5" />
            {copied ? '已复制' : '复制报告'}
          </span>
        </button>
      </div>

      {backendStatus && (
        <div className="rounded-2xl border border-[#ececef] bg-white p-4 dark:border-white/10 dark:bg-white/5">
          <div className="flex items-start justify-between gap-3">
            <div>
              <div className="text-[15px] font-semibold text-[#111827] dark:text-white">启动状态</div>
              <div className="mt-1 text-[12px] text-[#8a8a8a] dark:text-white/45">
                {backendStatus.message} · {backendStatus.updatedAt}
              </div>
              <div className="mt-1 break-all text-[12px] text-[#8a8a8a] dark:text-white/45">
                Python：{backendStatus.pythonCommand || '未知'} · Backend：{backendStatus.backendPath || '未知'}
              </div>
            </div>
            <span className={`rounded-full px-2 py-0.5 text-[11px] ${
              backendStatus.ok ? 'bg-emerald-50 text-emerald-600 dark:bg-emerald-500/10 dark:text-emerald-300' : 'bg-amber-50 text-amber-600 dark:bg-amber-500/10 dark:text-amber-300'
            }`}>
              {backendStatus.ok ? '已启动' : '需确认'}
            </span>
          </div>
          {backendStatus.lastError && (
            <pre className="mt-3 max-h-28 overflow-auto whitespace-pre-wrap rounded-xl bg-[#111827] p-3 text-[11px] leading-5 text-white">
              {backendStatus.lastError}
            </pre>
          )}
        </div>
      )}

      <div className={`rounded-2xl border px-5 py-4 ${
        diagnostics?.ok
          ? 'border-emerald-100 bg-emerald-50 text-emerald-700 dark:border-emerald-500/20 dark:bg-emerald-500/10 dark:text-emerald-200'
          : 'border-amber-100 bg-amber-50 text-amber-700 dark:border-amber-500/20 dark:bg-amber-500/10 dark:text-amber-200'
      }`}>
        <div className="flex items-center gap-2 text-[15px] font-semibold">
          {diagnostics?.ok ? <Check className="h-4 w-4" /> : <Info className="h-4 w-4" />}
          {status || '等待诊断结果'}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3">
        {order.map((key) => {
          const check = checks[key] || {}
          const ok = Boolean(check.ok)
          const detail = formatDiagnosticDetail(key, check)
          return (
            <div key={key} className="rounded-2xl border border-[#ececef] bg-white p-4 dark:border-white/10 dark:bg-white/5">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="text-[15px] font-semibold text-[#111827] dark:text-white">{labels[key]}</div>
                  <div className="mt-1 text-[12px] text-[#8a8a8a] dark:text-white/45">{detail}</div>
                </div>
                <span className={`rounded-full px-2 py-0.5 text-[11px] ${
                  ok ? 'bg-emerald-50 text-emerald-600 dark:bg-emerald-500/10 dark:text-emerald-300' : 'bg-amber-50 text-amber-600 dark:bg-amber-500/10 dark:text-amber-300'
                }`}>
                  {ok ? '正常' : '需处理'}
                </span>
              </div>
              {(check.reason || check.message) && (
                <div className="mt-3 rounded-xl bg-[#f8f8f9] px-3 py-2 text-[12px] text-[#697386] dark:bg-white/5 dark:text-white/55">
                  {check.reason ? `原因：${check.reason}` : ''}
                  {check.reason && check.message ? ' · ' : ''}
                  {check.message ? `说明：${check.message}` : ''}
                </div>
              )}
              {!ok && (
                <div className="mt-2 text-[12px] text-[#8a8a8a] dark:text-white/45">
                  建议：{diagnosticSuggestion(key, check)}
                </div>
              )}
            </div>
          )
        })}
      </div>
    </section>
  )
}