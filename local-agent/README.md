# Agent X

AI 桌面助手 — 支持本地 Ollama + 云端 API，现代三栏布局。

## 快速启动

```bash
# 1. 安装前端依赖
cd local-agent
npm install

# 2. 安装 Python 依赖
cd backend
pip install -r requirements.txt

# 3. 启动开发模式（自动启动 Python 后端 + Electron）
cd ..
npm run dev
```

## 架构

- **Electron** — 桌面壳、系统托盘、API Key 加密存储
- **React + Tailwind** — 三栏 UI（技能/聊天/产物面板）
- **FastAPI** — 模型路由、技能执行、WebSocket 任务推送
- **Ollama** — 本地模型（断网可用）
- **SQLite** — 对话历史存储

## 快捷键

- `Ctrl+N` — 新对话
- `Ctrl+Shift+K` — 命令面板（待实现）

## 工作目录

`~/.local-agent/workspace`
