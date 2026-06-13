const KEY_LOOKUP: Record<string, string[]> = {
  openai: ['openai'],
  deepseek: ['deepseek', 'openai'],
  anthropic: ['anthropic'],
  hunyuan: ['hunyuan', 'openai'],
  qwen: ['qwen', 'openai'],
  glm: ['glm', 'openai'],
  kimi: ['kimi', 'openai'],
}

/** 解析模型 API Key：本地模型无 Key，云端从安全存储读取 */
export async function resolveApiKey(model: ModelConfig): Promise<string> {
  if (model.is_local) return ''
  if (model.api_key) return model.api_key
  const providers = KEY_LOOKUP[model.provider] || [model.provider]
  for (const p of providers) {
    const key = await window.electronAPI?.keys.get(p)
    if (key) return key
  }
  return ''
}
