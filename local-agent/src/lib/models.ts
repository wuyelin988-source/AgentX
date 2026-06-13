/** 合并数据库模型与 Ollama 实时发现的本地模型 */
export const DEFAULT_CLOUD_MODEL_ID = 'deepseek-cloud'

export const BUILTIN_DEEPSEEK_MODEL: ModelConfig = {
  id: DEFAULT_CLOUD_MODEL_ID,
  name: 'DeepSeek V4 Pro',
  provider: 'deepseek',
  base_url: 'https://api.deepseek.com/v1',
  model_id: 'deepseek-v4-pro',
  enabled: 1,
  is_local: 0,
  sort_order: 0,
  created_at: 0,
}

/** 默认选中云端 DeepSeek V4 Pro，无则选第一个可用云端模型 */
export function pickDefaultModelId(models: ModelConfig[]): string | null {
  if (models.length === 0) return DEFAULT_CLOUD_MODEL_ID
  const enabled = models.filter((m) => m.enabled !== 0)
  const preferred = enabled.find((m) => m.id === DEFAULT_CLOUD_MODEL_ID)
  if (preferred) return preferred.id
  const cloud = enabled.find((m) => !m.is_local)
  if (cloud) return cloud.id
  return enabled[0]?.id ?? models[0]?.id ?? null
}

export function buildEffectiveModels(
  models: ModelConfig[],
  ollamaModels: string[]
): ModelConfig[] {
  const seededModels = models.some((m) => m.id === DEFAULT_CLOUD_MODEL_ID || m.model_id === 'deepseek-v4-pro')
    ? models
    : [BUILTIN_DEEPSEEK_MODEL, ...models]
  const localCfg = models.find((m) => m.is_local)
  const baseUrl = localCfg?.base_url || 'http://localhost:11434'
  const existingIds = new Set(
    seededModels.filter((m) => m.is_local).map((m) => m.model_id)
  )
  const now = Date.now()
  const dynamic: ModelConfig[] = ollamaModels
    .filter((name) => !existingIds.has(name))
    .map((name, i) => ({
      id: `ollama-live:${name}`,
      name,
      provider: 'ollama',
      base_url: baseUrl,
      model_id: name,
      enabled: 1,
      is_local: 1,
      sort_order: 100 + i,
      created_at: now,
    }))
  return [...seededModels, ...dynamic]
}
