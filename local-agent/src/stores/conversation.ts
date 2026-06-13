import { create } from 'zustand'

interface ConversationStore {
  conversations: Conversation[]
  currentId: string | null
  messages: Message[]
  loading: boolean
  streaming: boolean
  streamingContent: string
  loadConversations: () => Promise<void>
  selectConversation: (id: string) => Promise<void>
  createConversation: () => Promise<Conversation>
  deleteConversation: (id: string) => Promise<void>
  addMessage: (msg: Partial<Message>) => Promise<Message>
  setStreaming: (v: boolean) => void
  appendStream: (text: string) => void
  clearStream: () => void
}

const STORAGE_KEY_CONVS = 'agentx_conversations'
const STORAGE_KEY_MSGS_PREFIX = 'agentx_messages_'

function _loadFromStorage<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key)
    return raw ? JSON.parse(raw) : fallback
  } catch { return fallback }
}

function _saveToStorage(key: string, data: unknown) {
  try { localStorage.setItem(key, JSON.stringify(data)) } catch { /* quota exceeded */ }
}

export const useConversationStore = create<ConversationStore>((set, get) => ({
  conversations: [],
  currentId: null,
  messages: [],
  loading: false,
  streaming: false,
  streamingContent: '',

  loadConversations: async () => {
    if (window.electronAPI) {
      try {
        const conversations = await window.electronAPI.db.getConversations()
        set({ conversations })
        return
      } catch (error) {
        console.error('Failed to load conversations from Electron:', error)
      }
    }
    // 兜底：localStorage
    const fallback = _loadFromStorage<Conversation[]>(STORAGE_KEY_CONVS, [])
    set({ conversations: fallback })
  },

  selectConversation: async (id) => {
    const localConv = get().conversations.find((conv) => conv.id === id && conv.id.startsWith('local-conv-'))
    set({ loading: true, currentId: id, streaming: false, streamingContent: '' })
    localStorage.setItem('agentx_last_conv_id', id)
    if (localConv) {
      // 兜底：localStorage 加载消息
      const msgs = _loadFromStorage<Message[]>(STORAGE_KEY_MSGS_PREFIX + id, [])
      set({ messages: msgs, loading: false })
      return
    }
    try {
      const messages = await window.electronAPI.db.getMessages(id)
      set({ messages, loading: false, streaming: false, streamingContent: '' })
      localStorage.setItem('agentx_last_conv_id', id)
    } catch (error) {
      console.error('Failed to load messages:', error)
      const msgs = _loadFromStorage<Message[]>(STORAGE_KEY_MSGS_PREFIX + id, [])
      set({ messages: msgs, loading: false, streaming: false, streamingContent: '' })
    }
  },

  createConversation: async () => {
    const now = Date.now()
    const fallbackConv: Conversation = {
      id: `local-conv-${now}-${Math.random().toString(36).slice(2)}`,
      title: '新对话',
      model_id: 'deepseek-cloud',
      model_name: 'DeepSeek V4 Pro',
      mode: 'craft',
      created_at: now,
      updated_at: now,
    }
    set((state) => ({
      currentId: fallbackConv.id,
      messages: [],
      streaming: false,
      streamingContent: '',
      conversations: [fallbackConv, ...state.conversations],
    }))
    try {
      if (!window.electronAPI?.db) {
        _saveToStorage(STORAGE_KEY_CONVS, get().conversations)
        return fallbackConv
      }
      const models = await window.electronAPI.db.getModelConfigs()
      const defaultModel = models.find((m) => m.id === 'deepseek-cloud') ?? models.find((m) => !m.is_local && m.enabled) ?? models[0]
      const conv = await window.electronAPI.db.createConversation({
        title: '新对话',
        model_id: defaultModel?.id || 'deepseek-cloud',
        model_name: defaultModel?.name || 'DeepSeek V4 Pro',
        mode: 'craft',
      })
      set((state) => ({
        currentId: conv.id,
        messages: [],
        conversations: [conv, ...state.conversations.filter((item) => item.id !== fallbackConv.id)],
      }))
      await get().loadConversations()
      return conv
    } catch (error) {
      console.error('Failed to persist new conversation:', error)
      return fallbackConv
    }
  },

  deleteConversation: async (id) => {
    const { currentId } = get()
    set((state) => ({
      conversations: state.conversations.filter((conv) => conv.id !== id),
      currentId: currentId === id ? null : state.currentId,
      messages: currentId === id ? [] : state.messages,
    }))
    try {
      if (window.electronAPI?.db) {
        if (!id.startsWith('local-conv-')) await window.electronAPI.db.deleteConversation(id)
      } else {
        // localStorage 兜底：删除对话列表和对应消息
        const convs = _loadFromStorage<Conversation[]>(STORAGE_KEY_CONVS, [])
        _saveToStorage(STORAGE_KEY_CONVS, convs.filter((c) => c.id !== id))
        localStorage.removeItem(STORAGE_KEY_MSGS_PREFIX + id)
      }
    } catch (error) {
      console.error('Failed to delete conversation:', error)
    }
  },

  addMessage: async (msg) => {
    const optimistic: Message = {
      id: `local-${Date.now()}-${Math.random().toString(36).slice(2)}`,
      conversation_id: msg.conversation_id as string,
      role: msg.role as Message['role'],
      content: (msg.content as string) || '',
      tokens_used: (msg.tokens_used as number) || 0,
      created_at: Date.now(),
    }
    set((s) => ({ messages: [...s.messages, optimistic] }))
    try {
      if (!window.electronAPI?.db) {
        // 兜底：localStorage 持久化消息
        const msgs = get().messages
        _saveToStorage(STORAGE_KEY_MSGS_PREFIX + (msg.conversation_id || 'default'), msgs)
        return optimistic
      }
      const message = await window.electronAPI.db.createMessage(msg)
      set((s) => ({ messages: s.messages.map((item) => item.id === optimistic.id ? message : item) }))
      await get().loadConversations()
      return message
    } catch (error) {
      console.error('Failed to persist message:', error)
      return optimistic
    }
  },

  setStreaming: (v) => set({ streaming: v }),
  appendStream: (text) => set((s) => ({ streamingContent: s.streamingContent + text })),
  clearStream: () => set({ streamingContent: '' }),
}))
