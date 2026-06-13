import { type DiagnosticsResponse } from '@/lib/api'

export function formatDiagnosticDetail(key: string, check: DiagnosticsResponse['checks'][string]) {
  if (!check) return '暂无数据'
  if (key === 'backend') return `端口：${check.port ?? '未知'}`
  if (key === 'python') return `版本：${check.version ?? '未知'} · ${check.executable ?? '未知'}`
  if (key === 'workspace') return `路径：${check.path ?? '未知'}`
  if (key === 'skills') return `总数：${check.count ?? 0} · 内置：${check.builtin ?? 0} · 用户：${check.user ?? 0}`
  if (key === 'memory') return `文件：${check.files ?? 0} · 目录：${check.dir ?? '未知'}`
  if (key === 'cron') return `任务数：${check.jobs ?? 0}`
  if (key === 'wps') return check.ok ? '登录态有效' : '需要登录/刷新 WPS'
  if (key === 'browser') {
    const parts: string[] = []
    if (check.endpoint) parts.push(`CDP：${check.endpoint}`)
    else parts.push('未启动浏览器 runtime')
    if (check.ffmpeg) parts.push(`ffmpeg：${String(check.ffmpeg_path || '已安装')}`)
    else parts.push('ffmpeg：未安装（录屏仅保存帧序列）')
    return parts.join(' · ')
  }
  return check.ok ? '正常' : '需处理'
}