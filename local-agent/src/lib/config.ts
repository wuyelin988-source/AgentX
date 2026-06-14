/**
 * Agent X 全局配置
 * 所有可配置项集中管理，避免硬编码散落各�?
 */

export const CONFIG = {
  /** 后端 API 地址 */
  API_BASE: import.meta.env.VITE_API_BASE || 'http://127.0.0.1:18721',

  /** Ollama 默认地址 */
  OLLAMA_BASE: 'http://localhost:11434',

  /** 内置模型提供商模�?*/
  MODEL_PROVIDERS: [
    { label: 'OpenAI', baseUrl: 'https://api.openai.com/v1' },
    { label: 'DeepSeek', baseUrl: 'https://api.deepseek.com/v1' },
    { label: 'Anthropic', baseUrl: 'https://api.anthropic.com/v1' },
    { label: '腾讯混元', baseUrl: 'https://api.hunyuan.cloud.tencent.com/v1' },
    { label: '阿里通义', baseUrl: 'https://dashscope.aliyuncs.com/compatible-mode/v1' },
    { label: '智谱', baseUrl: 'https://open.bigmodel.cn/api/paas/v4' },
    { label: '月之暗面', baseUrl: 'https://api.moonshot.cn/v1' },
  ] as const,

  /** 应用配置 */
  APP: {
    NAME: 'Agent X',
    VERSION: '0.2.0',
    DATA_DIR: '.local-agent',
  },

  /** 快捷�?*/
  SHORTCUTS: {
    NEW_CHAT: 'Ctrl+N',
    COMMAND_PALETTE: 'Ctrl+Shift+K',
    TOGGLE_SIDEBAR: 'Ctrl+B',
    TAB_CHAT: 'Ctrl+1',
    TAB_TASK: 'Ctrl+2',
    TAB_SETTINGS: 'Ctrl+3',
  } as const,
} as const

export type ProviderTemplate = (typeof CONFIG.MODEL_PROVIDERS)[number]
