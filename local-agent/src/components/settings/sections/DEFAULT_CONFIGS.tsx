export const DEFAULT_CONFIGS: Record<string, { name: string; base_url: string; model_id: string; api_provider: string }> = {
  openai: { name: 'OpenAI', base_url: 'https://api.openai.com/v1', model_id: 'gpt-4o', api_provider: 'openai' },
  deepseek: { name: 'DeepSeek', base_url: 'https://api.deepseek.com/v1', model_id: 'deepseek-v4-pro', api_provider: 'openai' },
  anthropic: { name: 'Anthropic', base_url: 'https://api.anthropic.com/v1', model_id: 'claude-sonnet-4-6', api_provider: 'anthropic' },
  hunyuan: { name: '混元', base_url: 'https://api.hunyuan.cloud.tencent.com/v1', model_id: 'hunyuan-turbo', api_provider: 'openai' },
  qwen: { name: '通义千问', base_url: 'https://dashscope.aliyuncs.com/compatible-mode/v1', model_id: 'qwen-max', api_provider: 'openai' },
  glm: { name: '智谱 GLM', base_url: 'https://open.bigmodel.cn/api/paas/v4', model_id: 'glm-4-plus', api_provider: 'openai' },
  kimi: { name: 'Kimi', base_url: 'https://api.moonshot.cn/v1', model_id: 'moonshot-v1-8k', api_provider: 'openai' },
}

export type SettingsTab = 'general' | 'profile' | 'channels' | 'memory' | 'diagnostics' | 'privacy' | 'points' | 'feedback' | 'about'
