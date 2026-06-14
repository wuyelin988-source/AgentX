import { resolveApiKey } from './model'

let backendUrl = "http://localhost:18721"
let backendOnline = false

export async function initApi() {
  if (window.electronAPI) {
    backendUrl = await window.electronAPI.app.getBackendUrl()
  }
  try {
    const res = await fetch(`${backendUrl}/api/health`)
    backendOnline = res.ok
  } catch {
    backendOnline = false
  }
}

export function getBackendUrl() {
  return backendUrl
}

export function isBackendOnline() {
  return backendOnline
}

export interface CronJob {
  id: string
  type: 'cron' | 'onetime'
  schedule?: string
  run_at?: string
  prompt: string
  enabled?: boolean
}

export interface DiagnosticsResponse {
  ok: boolean
  checks: Record<string, {
    ok?: boolean
    reason?: string
    message?: string
    path?: string
    count?: number
    files?: number
    jobs?: number
    builtin?: number
    user?: number
    port?: number
    endpoint?: string
    [key: string]: unknown
  }>
}

export interface BackendStartupStatus {
  ok: boolean
  running: boolean
  message: string
  backendPath?: string
  pythonCommand?: string
  pid?: number
  lastError?: string
  updatedAt: string
}

export interface BackendHealth {
  ok: boolean
  error?: string
  service?: string
  version?: string
  python?: string
  executable?: string
}

export async function apiFetch(path: string, options?: RequestInit) {
  const res = await fetch(`${backendUrl}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options?.headers,
    },
  })
  if (!res.ok) {
    const err = await res.text()
    throw new Error(err || `HTTP ${res.status}`)
  }
  return res
}

export async function listCronJobs(): Promise<CronJob[]> {
  const res = await apiFetch('/api/cron')
  const data = await res.json()
  return data.jobs || []
}

export async function createCronJob(body: Partial<CronJob>): Promise<void> {
  await apiFetch('/api/cron', { method: 'POST', body: JSON.stringify(body) })
}

export async function updateCronJob(id: string, body: Partial<CronJob>): Promise<void> {
  await apiFetch(`/api/cron/${encodeURIComponent(id)}`, { method: 'PUT', body: JSON.stringify(body) })
}

export async function deleteCronJob(id: string): Promise<void> {
  await apiFetch(`/api/cron/${encodeURIComponent(id)}`, { method: 'DELETE' })
}

export async function getCronLogs(id: string): Promise<any> {
  const res = await apiFetch(`/api/cron/${encodeURIComponent(id)}/logs`)
  return await res.json()
}

export async function getDiagnostics(): Promise<DiagnosticsResponse> {
  const res = await apiFetch('/api/diagnostics')
  return await res.json()
}

export async function getBackendStartupStatus(): Promise<BackendStartupStatus | null> {
  return await window.electronAPI?.app?.getBackendStatus?.() || null
}

export async function checkBackendHealth(): Promise<BackendHealth> {
  try {
    const res = await fetch(`${backendUrl}/api/health`)
    if (!res.ok) {
      return { ok: false, error: `HTTP ${res.status}` }
    }
    return await res.json()
  } catch (error) {
    return { ok: false, error: error instanceof Error ? error.message : 'backend health check failed' }
  }
}

export interface StreamCallbacks {
  onText?: (text: string) => void
  onAskUser?: (question: {
    question: string
    options: Array<{ label: string; description?: string; value?: string }>
    multiSelect?: boolean
    header?: string
  }) => void
  onStep?: (step: {
    step_id: string
    iteration: number
    step_type: string
    status?: 'pending' | 'running' | 'completed' | 'failed' | 'cancelled'
    title?: string
    detail?: string
    content: string
    tool?: string
    tool_result?: string
  }) => void
  onArtifacts?: (artifacts: Array<{
    type: string
    path: string
    size: number
    step_id: string
  }>) => void
  onStats?: (stats: { iterations: number; artifacts_count: number; task_id: string }) => void
  onDone: () => void
  onError: (err: string) => void
}

const MAX_RETRIES = 2;
const RETRY_DELAY = 1000;

async function fetchWithRetry(url: string, options: RequestInit, retriesLeft: number): Promise<Response> {
  try {
    return await fetch(url, options);
  } catch (err) {
    if (retriesLeft > 0) {
      await new Promise(r => setTimeout(r, RETRY_DELAY));
      return fetchWithRetry(url, options, retriesLeft - 1);
    }
    throw err;
  }
}

export async function streamChat(
  conversationId: string,
  message: string,
  modelConfig: ModelConfig,
  mode: string,
  attachments: string[] = [],
  images: string[] = [],
  taskId: string = '',
  forceSkill: string | null = null,
  history: Array<{ role: string; content: string }> = [],
  callbacks: StreamCallbacks
) {
  const { onText, onAskUser, onStep, onArtifacts, onStats, onDone, onError } = callbacks

  try {
    const apiKey = await resolveApiKey(modelConfig)

    const res = await fetchWithRetry(`${backendUrl}/api/conversations/${conversationId}/messages`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Task-Id': taskId,
      },
      body: JSON.stringify({
        content: message,
        force_skill: forceSkill,
        llm_config: {
          provider: modelConfig.provider,
          model_id: modelConfig.model_id,
          base_url: modelConfig.base_url,
          api_key: apiKey,
        },
        mode,
        attachments,
        images,
        history: history.length > 0 ? history : undefined,
      }),
    }, MAX_RETRIES)

    if (!res.ok) {
      const text = await res.text()
      throw new Error(`服务器错�?(${res.status}): ${text.slice(0, 200)}`)
    }

    const reader = res.body?.getReader()
    if (!reader) {
      onError('无法读取响应流')
      return
    }

    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          const data = line.slice(6).trim()
          if (data === '[DONE]') {
            onDone()
            return
          }
          try {
            const parsed = JSON.parse(data)
            switch (parsed.type) {
              case 'text':
                onText?.(parsed.content)
                break
              case 'final':
                onText?.(parsed.content)
                break
              case 'intent':
                onStep?.({
                  step_id: parsed.step_id || `intent-${Date.now()}`,
                  iteration: parsed.iteration || 0,
                  step_type: 'thinking',
                  status: parsed.status || 'completed',
                  title: parsed.title || '分析用户问题',
                  detail: parsed.detail,
                  content: parsed.content || parsed.title || '分析用户问题',
                })
                break
              case 'skill_selected':
                onStep?.({
                  step_id: parsed.step_id || `skill-${Date.now()}`,
                  iteration: parsed.iteration || 0,
                  step_type: 'thinking',
                  status: 'completed',
                  title: parsed.title || '选择执行流程',
                  detail: parsed.detail,
                  content: parsed.content || parsed.title || '选择执行流程',
                })
                break
              case 'tool_started':
                onStep?.({
                  step_id: parsed.step_id,
                  iteration: parsed.iteration || 0,
                  step_type: 'tool_call',
                  status: 'running',
                  title: parsed.title || `调用工具: ${parsed.tool}`,
                  detail: parsed.detail,
                  content: parsed.content || '',
                  tool: parsed.tool,
                  tool_result: parsed.tool_result,
                })
                break
              case 'tool_output':
              case 'tool_finished':
                onStep?.({
                  step_id: parsed.step_id,
                  iteration: parsed.iteration || 0,
                  step_type: 'tool_call',
                  status: parsed.status || (parsed.type === 'tool_finished' ? 'completed' : 'running'),
                  title: parsed.title || `工具 ${parsed.tool || ''} ${parsed.status === 'failed' ? '失败' : '完成'}`,
                  detail: parsed.detail,
                  content: parsed.content || '',
                  tool: parsed.tool,
                  tool_result: parsed.tool_result || parsed.output,
                })
                break
              case 'artifact':
                if (parsed.artifact) onArtifacts?.([parsed.artifact])
                break
              case 'step':
                onStep?.(parsed)
                break
              case 'artifacts':
                onArtifacts?.(parsed.artifacts)
                break
              case 'stats':
                onStats?.(parsed)
                break
              case 'ask_user':
                onAskUser?.(parsed.question)
                return
              case 'error':
                onError(parsed.error)
                break
              default:
                // 兼容旧格�? content 字段
                if (parsed.content && !parsed.type) {
                  onText?.(parsed.content)
                }
                if (parsed.error) onError(parsed.error)
                if (parsed.done) { onDone(); return }
                break
            }
          } catch {
            // skip malformed JSON
          }
        }
      }
    }
    onDone()
  } catch (err: any) {
    if (err.message?.includes('Failed to fetch') || err.message?.includes('NetworkError')) {
      onError('无法连接到后端服务，请确�?Python 后端已启�?(localhost:18721)')
    } else {
      onError(err.message || String(err))
    }
  }
}


