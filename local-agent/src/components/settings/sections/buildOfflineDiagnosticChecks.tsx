import {type BackendHealth, type BackendStartupStatus, type DiagnosticsResponse} from '@/lib/api'

export function buildOfflineDiagnosticChecks(
  startup: BackendStartupStatus | null,
  health: BackendHealth | null,
  error: string
): DiagnosticsResponse['checks'] {
  const backendOk = Boolean(health?.ok)
  return {
    backend: {
      ok: backendOk,
      port: 18722,
      reason: backendOk ? undefined : 'backend_unreachable',
      message: health?.error || error || startup?.message || '后端健康检查失败',
    },
    python: {
      ok: Boolean(startup?.ok || startup?.running),
      executable: startup?.pythonCommand,
      message: startup?.lastError || startup?.message,
    },
    workspace: { ok: false, message: '后端离线，暂无法读取工作目录状态' },
    skills: { ok: false, message: '后端离线，暂无法读取技能状态' },
    memory: { ok: false, message: '后端离线，暂无法读取记忆状态' },
    cron: { ok: false, message: '后端离线，暂无法读取定时任务状态' },
    wps: { ok: false, message: '后端离线，暂无法检测 WPS 登录态' },
    browser: { ok: false, message: '后端离线，暂无法检测浏览器 runtime' },
  }
}