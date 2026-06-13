import { useState, useCallback } from 'react'
import { getBackendUrl } from '@/lib/api'
import { cn } from '@/lib/utils'
import {MessageSquare, Mail, Calendar, Send, RefreshCw} from 'lucide-react'

type SubTab = 'im' | 'calendar' | 'email'

interface Message {
  sender?: string
  content: string
  time?: string
  type?: string
}

export function WPSCollabPanel() {
  const [subTab, setSubTab] = useState<SubTab>('im')
  // IM
  const [toUser, setToUser] = useState('')
  const [msgContent, setMsgContent] = useState('')
  const [messages, setMessages] = useState<Message[]>([])
  const [imLoading, setImLoading] = useState(false)
  // Calendar
  const [eventTitle, setEventTitle] = useState('')
  const [eventStart, setEventStart] = useState('')
  const [eventEnd, setEventEnd] = useState('')
  // Email
  const [emailTo, setEmailTo] = useState('')
  const [emailSubject, setEmailSubject] = useState('')
  const [emailBody, setEmailBody] = useState('')

  const loadMessages = useCallback(async () => {
    setImLoading(true)
    try {
      const res = await fetch(`${getBackendUrl()}/api/wps-collab/im/messages?count=20`)
      const data = await res.json()
      setMessages(data.messages || [])
    } catch (e) { console.error(e) }
    setImLoading(false)
  }, [])

  const sendMessage = useCallback(async () => {
    if (!toUser.trim() || !msgContent.trim()) return
    try {
      const res = await fetch(`${getBackendUrl()}/api/wps-collab/im/send`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ to_user: toUser, content: msgContent }),
      })
      const data = await res.json()
      if (data.ok || data.status === 'ok') {
        setMsgContent('')
        loadMessages()
      }
    } catch (e: any) {
      alert('发送失败: ' + e.message)
    }
  }, [toUser, msgContent, loadMessages])

  const createEvent = useCallback(async () => {
    if (!eventTitle.trim() || !eventStart) return
    try {
      const res = await fetch(`${getBackendUrl()}/api/wps-collab/calendar`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title: eventTitle, start_time: eventStart, end_time: eventEnd || eventStart }),
      })
      const data = await res.json()
      alert(data.ok ? '日程创建成功' : '创建失败: ' + JSON.stringify(data))
    } catch (e: any) {
      alert('创建失败: ' + e.message)
    }
  }, [eventTitle, eventStart, eventEnd])

  const sendEmail = useCallback(async () => {
    if (!emailTo.trim() || !emailSubject.trim()) return
    try {
      const res = await fetch(`${getBackendUrl()}/api/wps-collab/email/send`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ to: emailTo.split(/[,;]\s*/), subject: emailSubject, body: emailBody }),
      })
      const data = await res.json()
      alert(data.ok ? '邮件发送成功' : '发送失败: ' + JSON.stringify(data))
    } catch (e: any) {
      alert('发送失败: ' + e.message)
    }
  }, [emailTo, emailSubject, emailBody])

  return (
    <div className="space-y-4">
      {/* Tabs */}
      <div className="flex gap-1 p-0.5 bg-gray-100 dark:bg-gray-800 rounded-lg">
        {([
          ['im', '消息', MessageSquare],
          ['calendar', '日程', Calendar],
          ['email', '邮件', Mail],
        ] as const).map(([id, label, Icon]) => (
          <button key={id} onClick={() => setSubTab(id)}
            className={cn(
              'flex-1 flex items-center justify-center gap-1.5 py-1.5 rounded-md text-xs font-medium transition-all',
              subTab === id ? 'bg-white dark:bg-gray-700 shadow-sm text-gray-900 dark:text-gray-100' : 'text-gray-500'
            )}>
            <Icon className="w-3.5 h-3.5" />
            {label}
          </button>
        ))}
      </div>

      {subTab === 'im' && (
        <div className="space-y-3">
          <div className="flex items-center gap-2">
            <input value={toUser} onChange={e => setToUser(e.target.value)}
              placeholder="接收人..."
              className="flex-1 px-3 py-1.5 text-xs border rounded-lg bg-transparent" />
            <button onClick={loadMessages} disabled={imLoading}
              className="p-1.5 hover:bg-gray-100 dark:hover:bg-gray-800 rounded-lg">
              <RefreshCw className={cn('w-3.5 h-3.5', imLoading && 'animate-spin')} />
            </button>
          </div>

          <div className="max-h-[200px] overflow-y-auto bg-gray-50 dark:bg-gray-800 rounded-lg p-2 space-y-1">
            {messages.length === 0 ? (
              <div className="text-center text-xs text-gray-400 py-6">暂无消息</div>
            ) : messages.map((msg, i) => (
              <div key={i} className="text-xs">
                {msg.sender && <span className="text-gray-400 font-medium">{msg.sender}: </span>}
                {msg.content}
              </div>
            ))}
          </div>

          <div className="flex gap-2">
            <input value={msgContent} onChange={e => setMsgContent(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && sendMessage()}
              placeholder="输入消息..."
              className="flex-1 px-3 py-2 text-xs border rounded-lg bg-transparent" />
            <button onClick={sendMessage} disabled={!toUser.trim() || !msgContent.trim()}
              className="px-3 py-2 rounded-lg text-xs font-medium text-white bg-[#5d63f0] hover:bg-[#4f54d4] disabled:opacity-50">
              <Send className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      )}

      {subTab === 'calendar' && (
        <div className="space-y-3">
          <div className="space-y-2">
            <input value={eventTitle} onChange={e => setEventTitle(e.target.value)}
              placeholder="日程标题" className="w-full px-3 py-2 text-xs border rounded-lg bg-transparent" />
            <div className="flex gap-2">
              <div className="flex-1">
                <label className="text-[10px] text-gray-400">开始时间</label>
                <input type="datetime-local" value={eventStart} onChange={e => setEventStart(e.target.value)}
                  className="w-full px-2 py-1.5 text-xs border rounded-lg bg-transparent" />
              </div>
              <div className="flex-1">
                <label className="text-[10px] text-gray-400">结束时间</label>
                <input type="datetime-local" value={eventEnd} onChange={e => setEventEnd(e.target.value)}
                  className="w-full px-2 py-1.5 text-xs border rounded-lg bg-transparent" />
              </div>
            </div>
          </div>
          <button onClick={createEvent} disabled={!eventTitle.trim() || !eventStart}
            className="w-full py-2 rounded-lg text-xs font-medium text-white bg-[#5d63f0] hover:bg-[#4f54d4] disabled:opacity-50 flex items-center justify-center gap-1.5">
            <Calendar className="w-3.5 h-3.5" />
            创建日程
          </button>
        </div>
      )}

      {subTab === 'email' && (
        <div className="space-y-3">
          <input value={emailTo} onChange={e => setEmailTo(e.target.value)}
            placeholder="收件人 (逗号分隔多个)" className="w-full px-3 py-2 text-xs border rounded-lg bg-transparent" />
          <input value={emailSubject} onChange={e => setEmailSubject(e.target.value)}
            placeholder="邮件主题" className="w-full px-3 py-2 text-xs border rounded-lg bg-transparent" />
          <textarea value={emailBody} onChange={e => setEmailBody(e.target.value)}
            placeholder="邮件正文..." rows={4} className="w-full px-3 py-2 text-xs border rounded-lg bg-transparent resize-none" />
          <button onClick={sendEmail} disabled={!emailTo.trim() || !emailSubject.trim()}
            className="w-full py-2 rounded-lg text-xs font-medium text-white bg-[#5d63f0] hover:bg-[#4f54d4] disabled:opacity-50 flex items-center justify-center gap-1.5">
            <Mail className="w-3.5 h-3.5" />
            发送邮件
          </button>
        </div>
      )}
    </div>
  )
}