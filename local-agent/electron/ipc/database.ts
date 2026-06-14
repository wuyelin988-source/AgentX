/**
 * Agent X - SQLite Database Layer v2
 * Uses sql.js (pure WASM SQLite) — no native compilation needed
 * 7 tables per DEV_SPEC 7.1: conversations, messages, task_steps, artifacts,
 *   model_configs, skills, settings
 */
import { app, safeStorage } from 'electron'
import initSqlJs, { Database as SqlJsDatabase } from 'sql.js'
import fs from 'fs'
import path from 'path'
import { v4 as uuidv4 } from 'uuid'

// API Key DPAPI 加密（对标 keys.ts，但不走独立文件，存 SQLite 里）
function encryptApiKey(plain: string): string | null {
  if (!plain) return null
  if (safeStorage.isEncryptionAvailable()) {
    const buf = safeStorage.encryptString(plain)
    return Buffer.from(buf).toString('base64')
  }
  // 加密不可用时 base64 编码（非安全，但至少不裸存）
  return Buffer.from(plain, 'utf-8').toString('base64')
}

function decryptApiKey(encrypted: string | null): string {
  if (!encrypted) return ''
  try {
    const buf = Buffer.from(encrypted, 'base64')
    if (safeStorage.isEncryptionAvailable()) {
      return safeStorage.decryptString(buf)
    }
    // 加密不可用时的降级解码
    return buf.toString('utf-8')
  } catch {
    return '' // 解密失败返回空
  }
}

let db: SqlJsDatabase | null = null
let dbPath = ''

// ============================================================
// Schema — DEV_SPEC 7.1
// ============================================================

const SCHEMA_SQL = `
CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    title TEXT,
    model_id TEXT,
    model_name TEXT,
    mode TEXT DEFAULT 'craft',
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT,
    tokens_used INTEGER DEFAULT 0,
    created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS task_steps (
    id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    message_id TEXT,
    step_index INTEGER NOT NULL,
    type TEXT,
    status TEXT,
    title TEXT,
    detail TEXT,
    duration_ms INTEGER,
    created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS artifacts (
    id TEXT PRIMARY KEY,
    step_id TEXT,
    name TEXT,
    file_path TEXT,
    type TEXT,
    size_bytes INTEGER DEFAULT 0,
    created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS model_configs (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    provider TEXT NOT NULL,
    base_url TEXT,
    model_id TEXT NOT NULL,
    api_key_encrypted TEXT,
    enabled INTEGER DEFAULT 1,
    is_local INTEGER DEFAULT 0,
    sort_order INTEGER DEFAULT 0,
    created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS skills (
    name TEXT PRIMARY KEY,
    source TEXT,
    version TEXT,
    enabled INTEGER DEFAULT 1,
    installed_at INTEGER
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
);

CREATE INDEX IF NOT EXISTS idx_messages_conv ON messages(conversation_id, created_at);
CREATE INDEX IF NOT EXISTS idx_task_steps_conv ON task_steps(conversation_id);
CREATE INDEX IF NOT EXISTS idx_artifacts_step ON artifacts(step_id);
CREATE INDEX IF NOT EXISTS idx_conversations_updated ON conversations(updated_at);

-- Migration tracking
CREATE TABLE IF NOT EXISTS _db_migrations (
    version INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
`

// ============================================================
// Init
// ============================================================

export async function initDatabase(dbFilePath: string) {
  // Ensure .db extension
  dbPath = dbFilePath.replace(/\.json$/i, '.db')
  if (!dbPath.endsWith('.db')) dbPath += '.db'

  // Resolve sql.js WASM file location
  // Use app.getAppPath() for reliable project root in both dev & production
  const appPath = app.getAppPath()
  const candidates = [
    path.join(process.cwd(), 'node_modules', 'sql.js', 'dist'), // dev: launched from repo root
    path.join(__dirname, '..', '..', 'node_modules', 'sql.js', 'dist'), // dev: dist-electron -> repo root
    path.join(appPath, 'node_modules', 'sql.js', 'dist'),      // dev: project root
    path.join(process.resourcesPath || '', 'node_modules', 'sql.js', 'dist'),  // prod: asar unpacked
    path.join(app.getPath('userData'), 'sql.js', 'dist'),       // fallback: userData copy
  ]
  let sqlJsRoot: string = candidates[candidates.length - 1]
  for (const candidate of candidates) {
    if (fs.existsSync(candidate)) {
      sqlJsRoot = candidate
      break
    }
  }

  const SQL = await initSqlJs({
    locateFile: (file: string) => path.join(sqlJsRoot, file)
  })

  // Load existing DB or create new
  if (fs.existsSync(dbPath)) {
    const buffer = fs.readFileSync(dbPath)
    db = new SQL.Database(buffer)
  } else {
    db = new SQL.Database()
  }

  db!.run(SCHEMA_SQL)

  // ===== Database Migration System =====
  const DB_VERSION = 1;
  const currentVersion = db!.exec("SELECT COALESCE(MAX(version), 0) FROM _db_migrations");
  const appliedVersion = currentVersion.length > 0 && currentVersion[0].values.length > 0
    ? (currentVersion[0].values[0][0] as number)
    : 0;

  if (appliedVersion < DB_VERSION) {
    const migrations: Array<{ version: number; name: string; sql: string[] }> = [
      // v1: Initial schema (applied via SCHEMA_SQL)
    ];

    for (const m of migrations) {
      if (m.version > appliedVersion) {
        try {
          for (const sql of m.sql) {
            db!.run(sql);
          }
          db!.run(
            "INSERT INTO _db_migrations (version, name) VALUES (?, ?)",
            [m.version, m.name]
          );
          console.log("[DB] Migration v" + m.version + ": " + m.name + " applied");
        } catch (err) {
          console.error("[DB] Migration v" + m.version + " failed:", err);
          throw err;
        }
      }
    }

    db!.exec("PRAGMA user_version = " + DB_VERSION);
  }

  // Migrate from legacy agent.json if exists and SQLite is fresh
  const legacyJsonPath = dbFilePath.replace(/\.db$/i, '.json').replace(/\.db$/, '.json')
  const convCountResult = db!.exec('SELECT COUNT(*) FROM conversations')
  const convCount = convCountResult.length > 0 && convCountResult[0].values.length > 0
    ? (convCountResult[0].values[0][0] as number)
    : 0
  if (fs.existsSync(legacyJsonPath) && convCount === 0) {
    try {
      const legacyData = JSON.parse(fs.readFileSync(legacyJsonPath, 'utf-8'))
      if (legacyData.conversations && (Array.isArray(legacyData.conversations) ? legacyData.conversations.length > 0 : Object.keys(legacyData.conversations).length > 0)) {
        const convList = Array.isArray(legacyData.conversations)
          ? legacyData.conversations
          : Object.values(legacyData.conversations)
        for (const conv of convList) {
          db!.run(
            'INSERT OR IGNORE INTO conversations (id, title, model_id, model_name, mode, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)',
            [conv.id, conv.title, conv.model_id || 'ollama-default', conv.model_name || 'DeepSeek-R1:8b', conv.mode || 'craft', conv.created_at || Date.now(), conv.updated_at || Date.now()]
          )
          if (conv.messages) {
            for (const msg of conv.messages) {
              db!.run(
                'INSERT OR IGNORE INTO messages (id, conversation_id, role, content, tokens_used, created_at) VALUES (?, ?, ?, ?, ?, ?)',
                [msg.id, conv.id, msg.role, msg.content, msg.tokens_used || 0, msg.created_at || Date.now()]
              )
            }
          }
        }
        console.log(`[DB] Migrated ${legacyData.conversations.length} conversations from agent.json`)
      }
      if (legacyData.settings) {
        for (const [key, value] of Object.entries(legacyData.settings)) {
          db!.run('INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)', [key, String(value)])
        }
      }
      // Backup legacy file
      fs.renameSync(legacyJsonPath, legacyJsonPath + '.bak')
      console.log('[DB] Legacy agent.json backed up as agent.json.bak')
    } catch (err) {
      console.error('[DB] Failed to migrate agent.json:', err)
    }
  }

  // Seed default model configs if empty
  try {
  const countResult = db!.exec('SELECT COUNT(*) FROM model_configs')
  const count = countResult.length > 0 && countResult[0].values.length > 0
    ? (countResult[0].values[0][0] as number)
    : 0

  if (count === 0) {
    const now = Date.now()
    const insertModel = 'INSERT INTO model_configs (id, name, provider, base_url, model_id, enabled, is_local, sort_order, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)'
    const configs = [
      ['deepseek-cloud', 'DeepSeek V4 Pro (云端)', 'deepseek', 'https://api.deepseek.com/v1', 'deepseek-v4-pro', 1, 0, 0, now],
      ['ollama-default', 'DeepSeek-R1:8b (本地)', 'ollama', 'http://localhost:11434', 'deepseek-r1:8b', 1, 1, 1, now],
      ['qwen-cloud', '通义千问 (云端)', 'qwen', 'https://dashscope.aliyuncs.com/compatible-mode/v1', 'qwen-plus', 1, 0, 2, now],
      ['glm-cloud', 'GLM-4 (云端)', 'glm', 'https://open.bigmodel.cn/api/paas/v4', 'glm-4', 0, 0, 3, now],
      ['kimi-cloud', 'Kimi (云端)', 'kimi', 'https://api.moonshot.cn/v1', 'moonshot-v1-8k', 0, 0, 4, now],
      ['gemini-cloud', 'Gemini (云端)', 'gemini', 'https://generativelanguage.googleapis.com/v1beta/openai', 'gemini-2.0-flash', 0, 0, 5, now],
      ['anthropic-cloud', 'Claude (云端)', 'anthropic', 'https://api.anthropic.com/v1', 'claude-3.5-sonnet-20241022', 0, 0, 6, now],
    ]
    for (const c of configs) db!.run(insertModel, c)
    save()
  } else {
    // 升级旧版 DeepSeek 配置：deepseek-chat → deepseek-v4-pro
    db!.run(
      `UPDATE model_configs SET name = ?, model_id = ? WHERE id = 'deepseek-cloud' AND model_id IN ('deepseek-chat', 'deepseek-reasoner')`,
      ['DeepSeek V4 Pro (云端)', 'deepseek-v4-pro']
    )
    db!.run(`UPDATE model_configs SET sort_order = 0 WHERE id = 'deepseek-cloud'`)
    db!.run(`UPDATE model_configs SET sort_order = 1 WHERE id = 'ollama-default'`)
    save()
  }
  } catch (seedErr) {
    console.error('[DB] Failed to seed model configs:', seedErr)
  }

  // 迁移：把 model_configs.json 中的明文 api_key 加密搬进 SQLite
  try {
    const jsonPath = path.join(path.dirname(dbPath), 'model_configs.json')
    if (fs.existsSync(jsonPath)) {
      const jsonConfigs = JSON.parse(fs.readFileSync(jsonPath, 'utf-8'))
      if (Array.isArray(jsonConfigs) && jsonConfigs.length > 0) {
        let migrated = 0
        for (const jc of jsonConfigs) {
          if (jc.api_key && jc.id) {
            const encrypted = encryptApiKey(jc.api_key)
            if (encrypted) {
              db!.run('UPDATE model_configs SET api_key_encrypted = ? WHERE id = ?', [encrypted, jc.id])
              migrated++
            }
          }
        }
        if (migrated > 0) {
          const cleaned = jsonConfigs.map((jc: any) => {
            const { api_key, ...rest } = jc
            return rest
          })
          fs.writeFileSync(jsonPath, JSON.stringify(cleaned, null, 2), 'utf-8')
          save()
          console.log(`[DB] Migrated ${migrated} plaintext API keys to DPAPI-encrypted storage`)
        }
      }
    }
  } catch (migErr) {
    console.error('[DB] Failed to migrate API keys from model_configs.json:', migErr)
  }
}

/** Persist database to disk */
export function save() {
  if (!db || !dbPath) return
  const data = db.export()
  const buffer = Buffer.from(data)
  fs.writeFileSync(dbPath, buffer)
}

/** Close database */
export function closeDatabase() {
  save()
  db?.close()
  db = null
}

// ============================================================
// Helpers
// ============================================================

function ensureDb(): SqlJsDatabase {
  if (!db) throw new Error('Database not initialized. Call initDatabase() first.')
  return db
}

function rowsToObjects<T>(results: any[], columns: string[]): T[] {
  return results.map(row => {
    const obj: any = {}
    columns.forEach((col, i) => { obj[col] = row[i] })
    return obj as T
  })
}

function rowToObject<T>(results: any[], columns: string[]): T | undefined {
  if (results.length === 0) return undefined
  const obj: any = {}
  columns.forEach((col, i) => { obj[col] = results[0][i] })
  return obj as T
}

// ============================================================
// Public API
// ============================================================

export function getDb() {
  const d = ensureDb()

  return {
    // ---- Conversations ----
    getConversations: (): Conversation[] => {
      const results = d.exec('SELECT * FROM conversations ORDER BY updated_at DESC')
      if (results.length === 0) return []
      return rowsToObjects<Conversation>(results[0].values, results[0].columns)
    },

    getConversation: (id: string): Conversation | undefined => {
      const stmt = d.prepare('SELECT * FROM conversations WHERE id = ?')
      const row = stmt.getAsObject([id]) as Conversation | undefined
      stmt.free()
      return row || undefined
    },

    createConversation: (data: Partial<Conversation>): Conversation => {
      const id = uuidv4()
      const now = Date.now()
      const conv: Conversation = {
        id,
        title: (data.title as string) || '新对话',
        model_id: (data.model_id as string) || 'ollama-default',
        model_name: (data.model_name as string) || 'DeepSeek-R1:8b',
        mode: (data.mode as Conversation['mode']) || 'craft',
        created_at: now,
        updated_at: now,
      }
      d.run(
        'INSERT INTO conversations (id, title, model_id, model_name, mode, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)',
        [conv.id, conv.title, conv.model_id, conv.model_name, conv.mode, conv.created_at, conv.updated_at]
      )
      save()
      return conv
    },

    updateConversation: (id: string, updates: Partial<Conversation>): Conversation | undefined => {
      const existing = d.exec('SELECT * FROM conversations WHERE id = ?', [id])
      if (existing.length === 0) return undefined
      const cols = existing[0].columns
      const row = existing[0].values[0]
      const old: any = {}
      cols.forEach((c: string, i: number) => { old[c] = row[i] })

      const merged = {
        ...old,
        ...updates,
        updated_at: Date.now(),
      }
      d.run(
        'UPDATE conversations SET title=?, model_id=?, model_name=?, mode=?, updated_at=? WHERE id=?',
        [merged.title, merged.model_id, merged.model_name, merged.mode, merged.updated_at, id]
      )
      save()
      return merged as Conversation
    },

    deleteConversation: (id: string): void => {
      d.run('DELETE FROM messages WHERE conversation_id = ?', [id])
      d.run('DELETE FROM task_steps WHERE conversation_id = ?', [id])
      d.run('DELETE FROM conversations WHERE id = ?', [id])
      save()
    },

    // ---- Messages ----
    getMessages: (conversationId: string): Message[] => {
      const results = d.exec('SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at ASC', [conversationId])
      if (results.length === 0) return []
      return rowsToObjects<Message>(results[0].values, results[0].columns)
    },

    createMessage: (data: Partial<Message>): Message => {
      const id = uuidv4()
      const now = Date.now()
      const msg: Message = {
        id,
        conversation_id: data.conversation_id as string,
        role: data.role as Message['role'],
        content: (data.content as string) || '',
        tokens_used: (data.tokens_used as number) || 0,
        created_at: now,
      }
      d.run(
        'INSERT INTO messages (id, conversation_id, role, content, tokens_used, created_at) VALUES (?, ?, ?, ?, ?, ?)',
        [msg.id, msg.conversation_id, msg.role, msg.content, msg.tokens_used, msg.created_at]
      )
      d.run('UPDATE conversations SET updated_at = ? WHERE id = ?', [now, msg.conversation_id])
      save()
      return msg
    },

    // ---- Task Steps (new) ----
    createTaskStep: (data: Partial<TaskStepDB>): TaskStepDB => {
      const id = uuidv4()
      const now = Date.now()
      const step: TaskStepDB = {
        id,
        conversation_id: data.conversation_id as string,
        message_id: data.message_id || null,
        step_index: (data.step_index as number) ?? 0,
        type: (data.type as string) || 'unknown',
        status: (data.status as string) || 'pending',
        title: (data.title as string) || '',
        detail: data.detail || null,
        duration_ms: data.duration_ms || null,
        created_at: now,
      }
      d.run(
        'INSERT INTO task_steps (id, conversation_id, message_id, step_index, type, status, title, detail, duration_ms, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)',
        [step.id, step.conversation_id, step.message_id, step.step_index, step.type, step.status, step.title, step.detail, step.duration_ms, step.created_at]
      )
      save()
      return step
    },

    getTaskSteps: (conversationId: string): TaskStepDB[] => {
      const results = d.exec('SELECT * FROM task_steps WHERE conversation_id = ? ORDER BY step_index ASC', [conversationId])
      if (results.length === 0) return []
      return rowsToObjects<TaskStepDB>(results[0].values, results[0].columns)
    },

    // ---- Artifacts (new) ----
    createArtifact: (data: Partial<ArtifactDB>): ArtifactDB => {
      const id = uuidv4()
      const now = Date.now()
      const art: ArtifactDB = {
        id,
        step_id: data.step_id || null,
        name: (data.name as string) || '',
        file_path: (data.file_path as string) || '',
        type: (data.type as string) || 'file',
        size_bytes: (data.size_bytes as number) || 0,
        created_at: now,
      }
      d.run(
        'INSERT INTO artifacts (id, step_id, name, file_path, type, size_bytes, created_at) VALUES (?,?,?,?,?,?,?)',
        [art.id, art.step_id, art.name, art.file_path, art.type, art.size_bytes, art.created_at]
      )
      save()
      return art
    },

    getArtifacts: (conversationId: string): ArtifactDB[] => {
      const results = d.exec(
        `SELECT a.* FROM artifacts a
         JOIN task_steps ts ON a.step_id = ts.id
         WHERE ts.conversation_id = ?
         ORDER BY a.created_at DESC`,
        [conversationId]
      )
      if (results.length === 0) return []
      return rowsToObjects<ArtifactDB>(results[0].values, results[0].columns)
    },

    // ---- Skills (new) ----
    getSkills: (): SkillRecord[] => {
      const results = d.exec('SELECT * FROM skills ORDER BY name')
      if (results.length === 0) return []
      return rowsToObjects<SkillRecord>(results[0].values, results[0].columns)
    },

    upsertSkill: (data: Partial<SkillRecord>): void => {
      d.run(
        'INSERT OR REPLACE INTO skills (name, source, version, enabled, installed_at) VALUES (?, ?, ?, ?, ?)',
        [data.name as string, (data.source as string) || 'file', data.version || '1.0.0', (data.enabled as number) ?? 1, data.installed_at || Date.now()]
      )
      save()
    },

    deleteSkill: (name: string): void => {
      d.run('DELETE FROM skills WHERE name = ?', [name])
      save()
    },

    // ---- Settings ----
    getSettings: (): Record<string, string> => {
      const results = d.exec('SELECT key, value FROM settings')
      if (results.length === 0) return {}
      const rows = results[0]
      const map: Record<string, string> = {}
      rows.values.forEach((row: any) => {
        const key = row[0] as string
        const val = row[1] as string
        if (key) map[key] = val
      })
      return map
    },

    setSetting: (key: string, value: string): void => {
      d.run('INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)', [key, value])
      save()
    },

    // ---- Model Configs ----
    getModelConfigs: (): ModelConfig[] => {
      const results = d.exec('SELECT * FROM model_configs WHERE enabled = 1 ORDER BY sort_order ASC')
      if (results.length === 0) return []
      const configs = rowsToObjects<any>(results[0].values, results[0].columns)
      return configs.map((c: any) => ({ ...c, api_key: decryptApiKey(c.api_key_encrypted) }))
    },

    saveModelConfig: (data: Partial<ModelConfig>): ModelConfig => {
      const id = (data.id as string) || uuidv4()
      const now = (data.created_at as number) || Date.now()
      const apiKeyEncrypted = encryptApiKey((data.api_key as string) || '')
      d.run(
        'INSERT OR REPLACE INTO model_configs (id, name, provider, base_url, model_id, api_key_encrypted, enabled, is_local, sort_order, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
        [id, data.name, data.provider, data.base_url, data.model_id, apiKeyEncrypted, (data.enabled as number) ?? 1, (data.is_local as number) ?? 0, (data.sort_order as number) ?? 0, now]
      )
      save()
      return {
        id,
        name: data.name as string,
        provider: data.provider as string,
        base_url: data.base_url as string,
        model_id: data.model_id as string,
        api_key: (data.api_key as string) || '',
        enabled: (data.enabled as number) ?? 1,
        is_local: (data.is_local as number) ?? 0,
        sort_order: (data.sort_order as number) ?? 0,
        created_at: now,
      }
    },

    deleteModelConfig: (id: string): void => {
      d.run('DELETE FROM model_configs WHERE id = ?', [id])
      save()
    },

    // ---- Utility ----
    close: () => closeDatabase(),
  }
}

// ============================================================
// Types
// ============================================================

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

interface TaskStepDB {
  id: string
  conversation_id: string
  message_id: string | null
  step_index: number
  type: string
  status: string
  title: string
  detail: string | null
  duration_ms: number | null
  created_at: number
}

interface ArtifactDB {
  id: string
  step_id: string | null
  name: string
  file_path: string
  type: string
  size_bytes: number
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

interface SkillRecord {
  name: string
  source: string
  version: string
  enabled: number
  installed_at: number
}