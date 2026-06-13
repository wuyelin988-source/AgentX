import { useCallback, useState } from 'react'
import { v4 as uuidv4 } from 'uuid'
import { MessageList } from './MessageList'
import { InputBox } from './InputBox'
import { HomeView } from '@/components/home/HomeView'
import { DebatePanel } from './DebatePanel'
import { Sparkles, ArrowLeft, Download, ChevronDown } from 'lucide-react'
import { AskUserQuestionDialog, type UserQuestion } from '../shared/AskUserQuestionDialog'
import {
  useConversationStore,
  useModelStore,
  useSettingsStore,
  useTaskPanelStore,
} from '@/stores'
import { streamChat } from '@/lib/api'
import { buildEffectiveModels, pickDefaultModelId } from '@/lib/models'
import { exportConversationAsMarkdown, exportConversationAsHTML, exportConversationAsDocx } from './exportConversation'

interface ChatAreaProps {
  onSettings?: () => void
  onSkillMarket?: () => void
}

const SKILL_RECOMMENDATION_MODEL: ModelConfig = {
  id: 'agent-x-skill-recommender',
  name: 'Agent X Skill Recommender',
  provider: 'local',
  base_url: '',
  model_id: 'skill-recommender',
  enabled: 1,
  is_local: 1,
  sort_order: 0,
  created_at: 0,
}

function isSkillRecommendationRequest(message: string) {
  const text = message.toLowerCase()
  return (
    (text.includes('skill') || text.includes('技能')) &&
    ['推荐', '安装', '启用', '搭配', '列表', '浏览'].some((word) => text.includes(word))
  )
}

function isTemplateQuickSceneRequest(message: string) {
  if (
    (message.includes('定时任务') || message.includes('自动化规则')) &&
    ['怎么使用', '注意事项', '场景示例', '后台执行'].some((word) => message.includes(word))
  ) {
    return true
  }

  const hasPlaceholder = message.includes('[') || message.includes('【')
  if (!hasPlaceholder) return false
  return [
    '手机远程办公',
    '定时任务',
    '文件夹路径',
    '分类规则',
    '主题或网址',
    '全网信息搜集',
    'PPT/Word/Excel',
    '主题/素材文件',
  ].some((word) => message.includes(word))
}

function extractForcedSkill(message: string) {
  const match = message.match(/^\s*\[([^\]]+)\]\s*/)
  return match?.[1]?.trim() || null
}

export function ChatArea({ onSettings, onSkillMarket }: ChatAreaProps) {
  const [exportOpen, setExportOpen] = useState(false)
  const currentId = useConversationStore((s) => s.currentId)
  const messages = useConversationStore((s) => s.messages)
  const conversations = useConversationStore((s) => s.conversations)
  const createConversation = useConversationStore((s) => s.createConversation)
  const addMessage = useConversationStore((s) => s.addMessage)
  const setStreaming = useConversationStore((s) => s.setStreaming)
  const appendStream = useConversationStore((s) => s.appendStream)
  const clearStream = useConversationStore((s) => s.clearStream)
  const streaming = useConversationStore((s) => s.streaming)
  const models = useModelStore((s) => s.models)
  const ollamaModels = useModelStore((s) => s.ollamaModels)
  const selectedId = useModelStore((s) => s.selectedId)
  const mode = useSettingsStore((s) => s.mode)
  const connectTask = useTaskPanelStore((s) => s.connect)

  const [debateOpen, setDebateOpen] = useState(false)
  const [lastQuestion, setLastQuestion] = useState('')
  const [pendingQuestion, setPendingQuestion] = useState<{ question: string; options: Array<{ label: string; description?: string; value?: string }>; multiSelect?: boolean; header?: string } | null>(null)

  const isHome = !currentId || (messages.length === 0 && !streaming)

  const handleSend = useCallback(
    async (message: string, attachments: string[], images: string[] = []) => {
      // 防止流式回复中的重复提交
      if (useConversationStore.getState().streaming) return
      try {
        let convId = currentId
        if (!convId) {
          try {
            const conv = await createConversation()
            convId = conv.id
          } catch (error) {
            console.error('Failed to create persisted conversation:', error)
            const now = Date.now()
            const fallbackTitle = message.length > 24 ? message.slice(0, 24) + '...' : message || '新对话'
            const fallbackConv: Conversation = {
              id: `local-conv-${now}`,
              title: fallbackTitle,
              model_id: selectedId || 'local-fallback',
              model_name: 'Agent X Local',
              mode: mode as Conversation['mode'],
              created_at: now,
              updated_at: now,
            }
            useConversationStore.setState((state) => ({
              currentId: fallbackConv.id,
              conversations: [fallbackConv, ...state.conversations],
              messages: [],
            }))
            convId = fallbackConv.id
          }
        }

        let userContent = message
        if (images.length > 0) {
          userContent += '\n\n[已附图片，请分析图片内容并给出回答]'
        }
        if (attachments.length > 0) {
          userContent += '\n\n附件:\n' + attachments.map((a) => `- ${a}`).join('\n')
        }

        await addMessage({ conversation_id: convId, role: 'user', content: userContent })

        const convTitle = conversations.find((c) => c.id === convId)?.title
        if (convTitle === '新对话') {
          const title = message.length > 24 ? message.slice(0, 24) + '...' : message
          useConversationStore.setState((state) => ({
            conversations: state.conversations.map((conv) =>
              conv.id === convId ? { ...conv, title, updated_at: Date.now() } : conv
            ),
          }))
          if (!convId.startsWith('local-conv-')) {
            void window.electronAPI?.db?.updateConversation(convId, { title })
              .then(() => useConversationStore.getState().loadConversations())
              .catch((error) => {
                console.error('Failed to update conversation title:', error)
              })
          }
        }

        setStreaming(true)
        clearStream()
        setLastQuestion(message)

        const effectiveModels = buildEffectiveModels(models, ollamaModels)
        const skillRecommendation = isSkillRecommendationRequest(message)
        const templateQuickScene = isTemplateQuickSceneRequest(message)
        const forceSkill = extractForcedSkill(message)
        if (effectiveModels.length === 0 && !skillRecommendation && !templateQuickScene) {
          appendStream('**未检测到可用模型。** 请确认 Ollama 已启动，或在设置中配置云端 API Key。')
          setTimeout(() => { setStreaming(false); clearStream() }, 6000)
          return
        }

        const model =
          effectiveModels.find((m) => m.id === selectedId) ||
          effectiveModels.find((m) => m.id === pickDefaultModelId(models)) ||
          effectiveModels.find((m) => !m.is_local) ||
          effectiveModels[0] ||
          SKILL_RECOMMENDATION_MODEL
        const taskId = uuidv4()
        await connectTask(taskId)

        useTaskPanelStore.setState({ steps: [], artifacts: [] })

        // 构建对话历史（最近20轮），让后端保持上下文连贯
        const history = messages.slice(-40).map((m) => ({
          role: m.role,
          content: m.content,
        }))

        let fullContent = ''
        await streamChat(
          convId,
          userContent,
          model,
          mode,
          attachments,
          images,
          taskId,
          forceSkill,
          history,
          {
            onText: (text) => {
              fullContent += text
              appendStream(text)
            },
            onAskUser: (question: UserQuestion) => {
              setPendingQuestion(question)
            },
      onStep: (step) => {
              // 所有步骤都展示 — 灵犀风格的思考过程可见
              const taskState = useTaskPanelStore.getState()
              const nextStep = {
                taskId,
                stepId: step.step_id,
                type: step.step_type === 'tool_call' ? 'tool_call' :
                     step.step_type === 'error' ? 'error' :
                     step.step_type === 'warning' ? 'warning' : 'thinking',
                status: (step.status || (step.step_type === 'response' ? 'completed' : 'running')) as TaskStep['status'],
                title: step.title || step.content || (step.tool
                  ? `调用工具: ${step.tool}`
                  : step.step_type === 'thinking' ? '思考中' : step.step_type),
                detail: step.detail,
                content: step.content,
                tool: step.tool || '',
                tool_result: step.tool_result,
                timestamp: Date.now(),
                artifacts: [],
                panelRelevant: true,
              }
              const existingIndex = taskState.steps.findIndex((item) => item.stepId === step.step_id)
              const newSteps = existingIndex >= 0
                ? taskState.steps.map((item, index) => index === existingIndex ? { ...item, ...nextStep } : item)
                : [...taskState.steps, nextStep]
              useTaskPanelStore.setState({ steps: newSteps })
            },
            onArtifacts: (artifacts) => {
              const taskState = useTaskPanelStore.getState()
              useTaskPanelStore.setState({ artifacts: [...taskState.artifacts, ...artifacts.map((a: any) => ({ ...a, name: a.name || a.path?.split(/[\\/]/).pop() || 'file' }))] })
            },
            onStats: () => {
              const taskState = useTaskPanelStore.getState()
              useTaskPanelStore.setState({
                steps: taskState.steps.map((s) =>
                  s.status === 'running' ? { ...s, status: 'completed' as const } : s
                ),
              })
            },
            async onDone() {
              setStreaming(false)
              const finalContent = fullContent
              if (finalContent) {
                await addMessage({ conversation_id: convId!, role: 'assistant', content: finalContent })
              }
              clearStream()
            },
            onError(err) {
              appendStream(`\n\n**出错了:** ${err}`)
              setStreaming(false)
              setTimeout(() => clearStream(), 8000)
            },
          }
        )
      } catch (err) {
        const message = err instanceof Error ? err.message : String(err)
        setStreaming(true)
        appendStream(`**发送失败:** ${message}`)
        setTimeout(() => { setStreaming(false); clearStream() }, 10000)
      }
    },
    [currentId, models, ollamaModels, selectedId, mode, conversations, connectTask]
  )

  const handleQuestionAnswer = async (answer: { selected: string[]; question: string }) => {
      setPendingQuestion(null)
      handleSend(`[用户选择: ${answer.selected.join(', ')}]`, [])
    }

  const handleQuestionCancel = () => {
      setPendingQuestion(null)
  }

  return (
    <>
    <div className="flex flex-col h-full bg-background dark:bg-background relative">
      {/* Chat header — LingXi style: no model selector, just back button + title + actions */}
      {!isHome && (
        <div className="flex items-center gap-2 px-5 h-12 border-b border-gray-100/80 dark:border-gray-800/60 shrink-0 bg-white/60 dark:bg-gray-900/40 backdrop-blur-sm">
          <button
            type="button"
            onClick={() => useConversationStore.setState({ currentId: null, messages: [] })}
            className="p-1.5 rounded-xl hover:bg-gray-100 dark:hover:bg-gray-800 text-gray-400 dark:text-gray-500 transition-colors"
            title="返回首页"
            aria-label="返回首页"
          >
            <ArrowLeft className="w-4 h-4" aria-hidden />
          </button>
          <span className="text-sm font-medium text-gray-800 dark:text-gray-200 truncate flex-1">
            {conversations.find((c) => c.id === currentId)?.title || '对话'}
          </span>
          <div className="relative">
            <button
              type="button"
              onClick={() => setExportOpen(!exportOpen)}
              onBlur={() => setTimeout(() => setExportOpen(false), 150)}
              className="p-1.5 rounded-xl hover:bg-gray-100 dark:hover:bg-gray-800 text-gray-400 dark:text-gray-500 transition-colors flex items-center gap-0.5"
              title="导出对话"
              aria-label="导出对话"
            >
              <Download className="w-4 h-4" />
              <ChevronDown className="w-3 h-3" />
            </button>
            {exportOpen && (
              <div className="absolute right-0 top-full mt-1 z-50 w-44 bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-700 rounded-lg shadow-lg py-1">
                <button onClick={() => { const conv = conversations.find((c) => c.id === currentId); if (conv) exportConversationAsMarkdown(conv, messages); setExportOpen(false); }} className="w-full text-left px-3 py-1.5 text-sm hover:bg-gray-100 dark:hover:bg-gray-800">Markdown (.md)</button>
                <button onClick={() => { const conv = conversations.find((c) => c.id === currentId); if (conv) exportConversationAsHTML(conv, messages); setExportOpen(false); }} className="w-full text-left px-3 py-1.5 text-sm hover:bg-gray-100 dark:hover:bg-gray-800">HTML (.html)</button>
                <button onClick={() => { const conv = conversations.find((c) => c.id === currentId); if (conv) exportConversationAsDocx(conv, messages); setExportOpen(false); }} className="w-full text-left px-3 py-1.5 text-sm hover:bg-gray-100 dark:hover:bg-gray-800">Word (.docx)</button>
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={() => setDebateOpen(true)}
            disabled={!lastQuestion}
            className="flex items-center gap-1 px-3 py-1 text-xs rounded-full bg-orange-50 dark:bg-orange-900/20 text-orange-500 dark:text-orange-400 hover:bg-orange-100 dark:hover:bg-orange-900/30 disabled:opacity-30 transition-colors"
          >
            <Sparkles className="w-3 h-3" /> 辩论
          </button>
        </div>
      )}

      {/* Content area */}
      <div className="flex-1 overflow-hidden flex flex-col min-h-0">
        {isHome ? (
          <HomeView onQuickSend={(text, att) => handleSend(text, att ?? [])} onExplore={onSkillMarket || onSettings} />
        ) : (
          <MessageList onRegenerate={() => {
            const lastUser = [...messages].reverse().find(m => m.role === 'user')
            if (lastUser) handleSend(lastUser.content, [], [])
          }} />
        )}
      </div>

      {/* Input */}
      <InputBox
        onSend={handleSend}
        disabled={streaming}
        variant={isHome ? 'home' : 'chat'}
        onSkillMarket={onSkillMarket}
      />

      <DebatePanel message={lastQuestion} open={debateOpen} onClose={() => setDebateOpen(false)} />
    </div>
    <AskUserQuestionDialog
      open={pendingQuestion !== null}
      question={pendingQuestion}
      onAnswer={handleQuestionAnswer}
      onCancel={handleQuestionCancel}
    />
    </>
  )}
