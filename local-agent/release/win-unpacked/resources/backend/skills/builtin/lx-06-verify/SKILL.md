---
name: lx-06-verify
description: Use when about to claim work is complete, fixed, or passing, before committing or creating PRs - requires running verification commands and confirming output before making any success claims; evidence before assertions always
---

> **Base**: 先阅读 `.cursor/skills/superpowers/verification-before-completion/SKILL.md` 获取基础方法论。
> 以下内容在此基础上覆盖和增强。

# lx-06-verify（项目增量覆盖）

## Overview

所有链路的唯一验证入口。静态验证 + 浏览器交互验证，通过后才能进入 lx-07-finish 收尾。

**Core principle:** Evidence before claims. 代码编译通过 ≠ 功能可用；测试通过 ≠ 用户能操作。

**Announce at start:** "I'm using the /lx-06-verify skill to verify this work."

## Step 1: 静态验证

执行 `lx-project.mdc` 中定义的验证命令：

```bash
pnpm tsc --noEmit   # 类型检查
pnpm lint           # 代码规范
pnpm test           # 测试（如适用）
```

**全部通过** → 进入 Step 2。
**任一失败** → 修复后重新执行 Step 1，禁止跳到 Step 2。

## Step 2: UI 变更检测

自动判断本次变更是否涉及 UI：

**检测规则（满足任一即视为 UI 变更）：**
- 新建或修改的文件匹配 `lx-project.mdc`「UI 检测路径」中配置的目录和后缀
- Plan / PRD 中包含 UI 相关任务描述（页面、组件、弹窗、表单等）

> 具体的 UI 目录、文件后缀、排除目录由 `lx-project.mdc` 定义，本 skill 不硬编码项目路径。

**结果：**
- **检测到 UI 变更** → 必须执行 Step 3（HARD GATE）
- **未检测到 UI 变更** → 跳过 Step 3，直接进入 Step 4

## Step 3: 浏览器交互验证（UI 变更必选）

### 3.1 环境准备

1. 检查 dev server 是否已在运行（读取 terminals 文件夹），如果没有则启动 `lx-project.mdc` 中定义的开发服务器命令
2. 等待 dev server 就绪（检测到 "Ready" 或类似输出）
3. 确认可访问的端口（如被占用则检查实际端口）

### 3.2 确定验证范围

根据可用的需求文档确定交互验证的深度：

| 可用文档 | 验证深度 |
|---------|---------|
| 有 PRD（含交互流程描述） | **交互验证**：按 PRD 中的用户路径逐步操作并验证 |
| 有 Plan（含 UI 任务描述） | **交互验证**：按 Plan 中各 task 描述的 UI 行为操作并验证 |
| 都没有 | **渲染验证**：仅确认组件出现在 DOM 中、无白屏、无控制台错误 |

### 3.3 执行验证

使用 browser MCP 工具执行以下流程：

1. **导航**：`browser_navigate` → 打开目标页面
2. **快照**：`browser_snapshot` → 获取初始 DOM 状态，确认页面正常渲染
3. **控制台检查**：`browser_console_messages` → 检查是否有 error 级别的控制台报错
4. **交互路径操作**（交互验证时）：按 PRD / Plan 中的用户路径逐步执行：
   - `browser_click` → 点击按钮 / 链接
   - `browser_type` / `browser_fill` → 输入文本
   - `browser_snapshot` → 每次操作后获取快照，确认 UI 状态变化
   - `browser_console_messages` → 每次操作后检查是否产生新的控制台错误
5. **截图留证**：`browser_screenshot` → 关键状态截图作为验证证据

### 3.4 验证通过标准

- [ ] 页面正常渲染，无白屏
- [ ] `browser_console_messages` 无 error 级别报错（warning 可忽略）
- [ ] （交互验证时）PRD / Plan 中描述的交互路径可走通
- [ ] （交互验证时）操作前后的 DOM 快照对比符合预期

### 3.5 验证失败处理

- 定位问题 → 修复 → 从 Step 1 重新开始（修复可能引入新的静态错误）
- 如果连续 3 次浏览器验证失败，STOP，按 `lx-workflow.mdc`「用户交互规范」确认（`id: "verify-fail"`, options: 重试 / 中止任务 / 求助开发者）

**HARD GATE：UI 变更未通过浏览器交互验证，禁止声称"已完成"，禁止进入 lx-07-finish。**

## Step 4: 输出验证报告

```
**验证结果：**

**静态验证：**
- TypeScript 类型检查: PASS
- ESLint 代码规范: PASS
- 单元测试: PASS (N/N)

**浏览器交互验证：** [PASS / SKIP（无 UI 变更）]
- [如 PASS] 验证页面: [URL]
- [如 PASS] 验证深度: [渲染验证 / 交互验证]
- [如 PASS] 控制台错误: 无
- [如交互验证] 关键路径: [操作描述 → 结果]

所有验证通过，进入收尾阶段。
```

## 覆盖：Execution Handoff

**Called by:**
- 所有链路在进入 **/lx-07-finish** 之前必须经过本 skill
- **/lx-04-execute** — Step 5 完成后调用
- **/lx-tdd** — TDD 修复完成后调用

**Hands off to:**
- **/lx-07-finish** — 验证全部通过后进入收尾

## Red Flags

| 行为 | 问题 |
|------|------|
| 跳过浏览器验证直接声称 UI 完成 | 违反 HARD GATE |
| 只跑 tsc 不跑 test | 不完整验证 |
| 浏览器打开白屏但声称"编译通过所以没问题" | 编译通过 ≠ 功能可用 |
| 修复 bug 后不从 Step 1 重新验证 | 修复可能引入新问题 |
