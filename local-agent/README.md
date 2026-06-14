# Agent X  🤖

**AI Desktop Agent** — 一个面向知识工作者的智能桌面助手，支持文档处理、浏览器自动化、桌面自动化、代码执行和多模型对话。

[![CI](https://github.com/your-org/agentx/actions/workflows/ci.yml/badge.svg)](https://github.com/your-org/agentx/actions/workflows/ci.yml)
![Node](https://img.shields.io/badge/node-%3E%3D18-brightgreen)
![Python](https://img.shields.io/badge/python-%3E%3D3.10-blue)
![License](https://img.shields.io/badge/license-Proprietary-red)
![Platform](https://img.shields.io/badge/platform-Windows-lightgrey)

---

## ✨ 功能特性

| 类别 | 能力 |
|------|------|
| **💬 多模型对话** | OpenAI / Anthropic / DeepSeek / Ollama / 通义 / 智谱等 |
| **🧠 Agent Loop** | 意图识别 → 技能选择 → 工具调用 → 产物生成 自动化流水线 |
| **📄 文档处理** | Word / Excel / PPT / PDF / HTML 读写与转换 |
| **🌐 浏览器自动化** | Chrome/Edge 无头浏览器操作（nodriver） |
| **🖥️ 桌面自动化** | 鼠标键盘模拟、屏幕 OCR、窗口管理 |
| **🔒 安全沙箱** | AST 静态分析 + 运行时注入 + 子进程隔离 + 资源限制 |
| **🔑 密钥管理** | Windows DPAPI 加密存储 API Key |
| **📊 WPS 集成** | WPS Office 云文档读写、协作 |
| **⏰ 定时任务** | Cron 表达式调度，Agent 自动执行 |
| **🧩 技能系统** | 可扩展 SKILL.md + 脚本机制，内置 11+ 技能 |

## 🚀 快速开始

### 前置条件

| 工具 | 版本 | 
|------|------|
| Node.js | >= 18 |
| Python | >= 3.10 |
| npm | 随 Node.js |

### 安装

```bash
# 1. 克隆项目
git clone <repo-url>
cd local-agent

# 2. 安装前端依赖
npm install

# 3. 创建 Python 虚拟环境并安装后端依赖
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
cd ..

# 4. 启动开发模式
npm run dev
```

### 配置

1. 后端默认端口：`18721`（Electron 自动管理）
2. 模型配置：点击左下角齿轮 → 模型管理
3. Ollama 本地模型：安装 Ollama → `ollama pull qwen2.5`

---

## 🏗️ 项目结构

```
local-agent/
├── src/                          # React + TypeScript 前端
│   ├── components/               # UI 组件
│   │   ├── chat/                 # 聊天区域
│   │   ├── layout/               # 布局（标题栏、侧栏）
│   │   ├── settings/             # 设置页
│   │   ├── task-panel/           # 任务面板
│   │   ├── shared/               # 通用组件
│   │   ├── desktop/              # 桌面控制
│   │   ├── home/                 # 首页视图
│   │   └── tools/                # 工具面板
│   ├── lib/                      # 工具库
│   │   ├── api.ts                # API 客户端
│   │   ├── config.ts             # 全局配置
│   │   ├── models.ts             # 模型相关
│   │   ├── theme.ts              # 主题系统
│   │   └── utils.ts              # 通用工具函数
│   ├── stores/                   # Zustand 状态管理
│   │   ├── conversation.ts       # 对话状态
│   │   ├── model.ts              # 模型选择
│   │   ├── settings.ts           # 设置
│   │   ├── skills.ts             # 技能
│   │   └── task-panel.ts         # 任务面板
│   └── App.tsx                   # 根组件
├── electron/                     # Electron 主进程
│   ├── main.ts                   # 主进程入口
│   ├── preload.ts                # 预加载脚本
│   ├── tray.ts                   # 系统托盘
│   └── ipc/                      # IPC 处理器
├── backend/                      # Python FastAPI 后端
│   ├── main.py                   # 服务入口
│   ├── config.py                 # 配置管理
│   ├── logger.py                 # 日志系统
│   ├── routes/                   # API 路由
│   ├── services/                 # 核心服务
│   │   ├── agent_loop.py         # Agent 执行引擎
│   │   ├── skill_executor.py     # 技能执行器
│   │   ├── sandbox.py            # 代码沙箱
│   │   ├── llm.py                # LLM 路由
│   │   └── ...
│   └── tests/                    # 测试
├── Dockerfile                    # Docker 构建
└── docker-compose.yml            # Docker Compose
```

## 🔥 生产部署

### Docker 部署（后端）

```bash
docker compose up -d
```

### Electron 打包

```bash
# 全量构建（lint + test + build）
npm run verify:release

# 仅构建
npm run build
```

### 环境变量

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `AGENT_X_HOME` | 便携模式根目录 | - |
| `AGENT_X_LOG_LEVEL` | 日志级别 | `DEBUG` |
| `AGENT_X_LICENSE_SECRET` | 授权密钥 | - |
| `MAX_CRAFT_ROUNDS` | Agent 最大迭代轮次 | `6` |
| `MAX_CRAFT_SECONDS` | Agent 最长执行时间 | `180` |
| `MAX_REPEAT_FAILURES` | 最大连续失败次数 | `2` |

## 🧪 测试与验证

```bash
# TypeScript 类型检查
npm run typecheck

# 后端验证
npm run verify:backend

# 完整验证
npm run verify:full
```

## 🔒 安全

- **代码沙箱**：三层防御（AST 分析 + 运行时拦截 + 进程隔离）
- **密钥加密**：Windows DPAPI 保护 API Key
- **CORS 限制**：仅允许本地来源
- **URL 校验**：Electron 中仅允许 http/https/mailto 协议
- **路径检查**：文件访问限在工作区内

## 📄 许可

Proprietary — 保留所有权利。
