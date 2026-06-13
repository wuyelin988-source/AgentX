import { type DiagnosticsResponse } from '@/lib/api'

export function diagnosticSuggestion(key: string, check: DiagnosticsResponse['checks'][string]) {
  if (key === 'wps') return '在“频道 > WPS 协作”里点击“登录/刷新”，完成后重新检查。'
  if (key === 'browser') {
    if (!check.endpoint) return '确认已安装 Chrome/Edge，或设置 AGENTX_CHROME_PATH。'
    if (!check.ffmpeg) return '安装 ffmpeg 后可启用 browser.record_video() 视频编码；当前仅支持保存 JPEG 帧序列。'
    return '浏览器 runtime 与视频编码均可用。'
  }
  if (key === 'workspace') return '在“数据与隐私”里重新选择可写的工作目录。'
  if (key === 'skills') return '检查技能目录是否存在 SKILL.md，或重新安装技能包。'
  if (key === 'memory') return '确认本地数据目录可写，必要时重启应用重新生成 USER.md。'
  if (key === 'python') return '安装 Python 3.11+ 并确认 python 命令可用。'
  if (key === 'backend') return '复制诊断报告后重启应用；若仍失败，检查 Python 后端日志。'
  return check.message ? String(check.message) : '请复制诊断报告并重启应用后再试。'
}