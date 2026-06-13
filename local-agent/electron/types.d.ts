declare module 'sql.js' {
  export interface Database {
    run(sql: string, params?: any[]): void
    exec(sql: string, params?: any[]): Array<{ columns: string[], values: any[][] }>
    close(): void
    export(): any
    prepare(sql: string): any
  }
  export default function initSqlJs(config?: any): Promise<{ Database: new (data?: any) => Database }>
}

interface Conversation {
  id: string
  title: string
  model_id: string
  model_name: string
  mode: 'craft' | 'plan' | 'ask'
  created_at: number
  updated_at: number
}

interface Message {
  id: string
  conversation_id: string
  role: 'user' | 'assistant' | 'system'
  content: string
  tokens_used: number
  created_at: number
}

interface ModelConfig {
  id: string
  name: string
  provider: string
  base_url: string
  model_id: string
  api_key?: string
  enabled: number
  is_local: number
  sort_order: number
  created_at: number
}

interface TaskStepDB {
  id?: string
  conversation_id: string
  iteration: number
  step_type: string
  content?: string
  tool?: string
  tool_result?: string
  arguments?: string
  created_at?: number
}

interface ArtifactDB {
  id?: string
  conversation_id: string
  step_id?: string
  task_id?: string
  name?: string
  path?: string
  type?: string
  size?: number
  created_at?: number
}

interface SkillRecord {
  name: string
  display_name?: string
  description?: string
  source?: string
  enabled?: number
  installed_at?: number
}