/**
 * 对话导出工具
 * 支持 Markdown / HTML / DOCX / PDF 四种格式
 */

export function exportConversationAsMarkdown(
  conversation: { id: string; title: string; model_name: string; mode: string; created_at: number },
  messages: Array<{ role: string; content: string; created_at: number }>
) {
  const date = new Date(conversation.created_at).toLocaleString('zh-CN')
  const header = [
    `# ${conversation.title}`,
    '',
    `> 模型: ${conversation.model_name} | 模式: ${conversation.mode} | 创建: ${date}`,
    '',
    '---',
    '',
  ].join('\n')

  const body = messages
    .filter((m) => m.role !== 'system')
    .map((m) => {
      const role = m.role === 'user' ? '**用户**' : '**助手**'
      const time = new Date(m.created_at).toLocaleTimeString('zh-CN')
      return [`${role} <small>(_${time}_)</small>`, '', m.content.trim(), '', '---', ''].join('\n')
    })
    .join('\n')

  const markdown = header + body

  // 创建 Blob 并触发下载
  const blob = new Blob([markdown], { type: 'text/markdown;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${sanitizeFilename(conversation.title)}.md`
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
}

/**
 * 导出为 HTML 文件（可打印为 PDF）
 */
export function exportConversationAsHTML(
  conversation: { id: string; title: string; model_name: string; mode: string; created_at: number },
  messages: Array<{ role: string; content: string; created_at: number }>
) {
  const date = new Date(conversation.created_at).toLocaleString('zh-CN')
  const bodyHTML = messages
    .filter((m) => m.role !== 'system')
    .map((m) => {
      const role = m.role === 'user' ? '用户' : '助手'
      const time = new Date(m.created_at).toLocaleTimeString('zh-CN')
      return `
        <div class="message ${m.role}">
          <div class="role">${role} <small>(${time})</small></div>
          <div class="content">${m.content.trim()}</div>
        </div>
      `
    })
    .join('\n')

  const html = `<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <title>${conversation.title}</title>
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; max-width: 800px; margin: 40px auto; padding: 0 20px; color: #333; line-height: 1.6; }
    h1 { border-bottom: 2px solid #eee; padding-bottom: 10px; }
    .meta { color: #666; font-size: 14px; margin-bottom: 20px; }
    .message { margin: 20px 0; padding: 12px 16px; border-radius: 8px; }
    .message.user { background: #f0f4ff; }
    .message.assistant { background: #f9f9f9; }
    .role { font-weight: bold; margin-bottom: 8px; }
    .role small { font-weight: normal; color: #999; font-size: 12px; }
    .content { white-space: pre-wrap; }
    hr { border: none; border-top: 1px solid #eee; margin: 20px 0; }
    @media print { body { margin: 0; } .no-print { display: none; } }
  </style>
</head>
<body>
  <h1>${conversation.title}</h1>
  <div class="meta">模型: ${conversation.model_name} | 模式: ${conversation.mode} | 创建: ${date}</div>
  <hr>
  ${bodyHTML}
  <div class="no-print" style="margin-top:30px;text-align:center">
    <button onclick="window.print()" style="padding:8px 24px;background:#111;color:#fff;border:none;border-radius:6px;cursor:pointer;font-size:14px">打印 / 另存为 PDF</button>
  </div>
</body>
</html>`

  const blob = new Blob([html], { type: 'text/html;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${sanitizeFilename(conversation.title)}.html`
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
}

/**
 * 导出为 DOCX（通过后端 API 生成）
 */
export async function exportConversationAsDocx(
  conversation: { id: string; title: string; model_name: string; mode: string; created_at: number },
  messages: Array<{ role: string; content: string; created_at: number }>
) {
  const date = new Date(conversation.created_at).toLocaleString('zh-CN')
  const payload = {
    title: conversation.title,
    metadata: `模型: ${conversation.model_name} | 模式: ${conversation.mode} | 创建: ${date}`,
    messages: messages.filter(m => m.role !== 'system').map(m => ({
      role: m.role === 'user' ? '用户' : '助手',
      content: m.content.trim(),
      time: new Date(m.created_at).toLocaleTimeString('zh-CN'),
    })),
  }
  try {
    const resp = await fetch('http://127.0.0.1:18722/api/export/docx', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
    if (!resp.ok) throw new Error('DOCX 生成失败')
    const blob = await resp.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${sanitizeFilename(conversation.title)}.docx`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  } catch (err) {
    // 降级：下载 HTML，提示用户用 Word 打开
    console.warn('DOCX export failed, falling back to HTML:', err)
    exportConversationAsHTML(conversation, messages)
    alert('DOCX 生成服务暂不可用，已导出为 HTML（可用 Word 打开）')
  }
}

function sanitizeFilename(name: string): string {
  return name
    .replace(/[<>:"/\\|?*\x00-\x1f]/g, '_')
    .replace(/\s+/g, ' ')
    .trim()
    .slice(0, 80) || '对话'
}
