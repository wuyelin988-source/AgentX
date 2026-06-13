# Agent X — 启动手册

> 从空环境到 `npm run dev` 逐步命令
> 适用系统：Windows 10/11 x64

---

## 前置条件

| 工具 | 最低版本 | 用途 | 安装 |
|------|----------|------|------|
| Node.js | v18+ | 前端构建 + Electron | https://nodejs.org |
| Python | 3.10+ | 后端 FastAPI | https://python.org |
| Git | 任意 | 依赖管理 | https://git-scm.com |
| npm | 随 Node.js 附带 | 前端依赖 | — |
| pip | 随 Python 附带 | 后端依赖 | — |

**可选（用于本地 LLM）：**
- [Ollama](https://ollama.ai) — 免费本地大模型（推荐）

---

## 步骤 1：克隆/获取项目

```bash
# 项目已位于 e:\lingxifuz\local-agent
cd e:\lingxifuz\local-agent
```

## 步骤 2：安装前端依赖

```bash
npm install
```

预期输出：`added XXX packages in Xs`。无报错即可。

## 步骤 2b：同步 WPS 云凭证（可选，本机已装 WPS 客户端时）

```bash
python scripts/sync_wps_from_lingxi.py
```

从 WPS 客户端日志目录读取 `wps_sid` 写入 `backend/.env`。需先在 WPS 客户端登录一次。

测试 WPS 云连接：

```bash
python scripts/test_wps_cloud.py
# 或双击 test-wps.bat
```

## 步骤 3：创建虚拟环境并安装后端依赖

> **重要**：由于本机 `PYTHONHOME` 环境变量指向 WPS 客户端的 Python，
> 直接使用 `pip install` 会因 `_sre` 版本冲突而失败。
> 项目已预建 `.venv` 虚拟环境，以下为重建步骤。

```bash
# 清除 PYTHONHOME 环境变量后创建虚拟环境
set PYTHONHOME=
python -m venv .venv

# 激活虚拟环境
.venv\Scripts\activate

# 安装后端依赖
pip install -r backend\requirements.txt
```

关键依赖（requirements.txt 已包含）：

关键依赖（requirements.txt 已包含）：
- `fastapi` — Web 框架
- `uvicorn` — ASGI 服务器
- `httpx` — HTTP 客户端（LLM 调用）
- `python-multipart` — 文件上传

## 步骤 4：环境变量配置（可选）

```bash
# 复制环境变量模板
cp .env.example backend/.env
```

编辑 `backend/.env`，根据需要填写 API Key。
- **纯本地使用**：仅需安装 Ollama，无需任何 API Key
- **使用云端 API**：填写对应的 API Key

详见 `.env.example` 中的注释说明。

## 步骤 5：启动开发模式

```bash
# 方式 1：双击启动（最简单，推荐）
start.bat

# 方式 2：命令行一键启动
npm run dev

# 方式 3：分别启动（调试用）
# 终端 1 — Python 后端（使用虚拟环境）
.venv\Scripts\python backend\main.py --port 18721

# 终端 2 — 前端开发服务器
npx vite --config vite.dev.config.mjs

# 终端 3 — Electron
npx electron dist-electron/main.js --no-sandbox
```

**停止服务：** 双击 `stop.bat` 或在终端按 `Ctrl+C`。

## 步骤 6：验证启动

1. **Electron 窗口** 应自动打开，显示三栏布局
2. **后端健康检查**：浏览器访问 `http://127.0.0.1:18721/` 应返回：
   ```json
   {"service": "agent-x-backend", "status": "running", "version": "0.2.0"}
   ```
3. **左侧栏** 显示技能列表和历史对话（首次使用为空）

---

## 首次使用流程

### 使用 Ollama（免费本地）

1. 安装 Ollama: https://ollama.ai
2. 启动：`ollama serve`
3. 拉取模型：`ollama pull llama3` 或 `ollama pull qwen2.5`
4. 在 Agent X 设置中点击「刷新 Ollama 模型」
5. 在模型选择器中选择本地模型

### 使用云端 API

1. 打开设置（左下角齿轮图标）
2. 进入「模型管理」
3. 点击「添加模型」
4. 填写：名称、提供商、Base URL、模型 ID、API Key
5. 保存并启用

### 配置说明

| 配置项 | 路径 | 说明 |
|--------|------|------|
| 数据目录 | `%USERPROFILE%\.local-agent\` | 自动创建 |
| 工作目录 | `%USERPROFILE%\.local-agent\workspace\` | 代码执行产物输出 |
| 数据库 | `%USERPROFILE%\.local-agent\agent.db` | SQLite，7 张表 |
| API Key | `%USERPROFILE%\.local-agent\keys\{provider}.enc` | Windows DPAPI 加密 |
| 技能 | `%USERPROFILE%\.local-agent\skills\{builtin,community,user}\` | SKILL.md + scripts |

---

## 生产构建（可选）

```bash
# 构建前端
npx vite build --config vite.build.config.mjs

# 构建产物位于 dist/ 目录
# 使用 electron-builder 打包为安装程序（需另行配置）
```

---

## 故障排查

| 问题 | 原因 | 解决 |
|------|------|------|
| 端口 18721 被占用 | 旧进程未退出 | 后端启动时会自动尝试释放 |
| sql.js 初始化失败 | WASM 路径或 node_modules 缺失 | 已修复：external + app.getAppPath() 绝对路径；确保 node_modules/sql.js 存在 |
| Electron 白屏 | 后端未启动 | 检查 18721 端口是否在监听 |
| SSE 流式无输出 | API Key 无效 | 检查模型配置中的 Key 和 Base URL |
| 沙箱执行失败 | 被禁模块/路径 | 检查 sandbox.py 的黑名单配置 |
