---
name: lx-04-execute
description: Use when you have a written implementation plan to execute, with review checkpoints and incremental verification
---

> **Base**: 先阅读 `.cursor/skills/superpowers/executing-plans/SKILL.md` 获取基础方法论。
> 以下内容在此基础上覆盖和增强。

# lx-04-execute（项目增量覆盖）

## Overview

Load plan, review critically, execute tasks with incremental build verification, two-stage review after each task, and integration checkpoints every 3 tasks.

**Core principle:** Batch execution with build verification, plan compliance review, code quality review, and integration checkpoints.

**Announce at start:** "I'm using the /lx-04-execute skill to implement this plan."

## The Process

### Step 1: Load and Review Plan
1. Read plan file
2. Review critically — identify any questions or concerns about the plan
3. If concerns: Raise them with your human partner before starting
4. If no concerns: Create TodoWrite and proceed

### Step 1.5: Figma 设计上下文获取

在 Step 1 完成后、Step 2 开始前，扫描以下来源中是否包含 `figma.com` 链接（design / make / board）：

1. 关联 PRD（`docs/prd/*.md`）的「参考资料」部分
2. 关联设计文档（`docs/plans/*-design.md`）
3. 用户在对话中提供的链接

**如果发现 Figma 链接：**
- 调用 /lx-figma 获取设计上下文（执行一次）
- 将 Figma 输出作为后续所有涉及 UI 实现的基准
- 设计上下文在整个执行阶段复用，无需重复获取

**如果未发现 Figma 链接：** 跳过此步，正常进入 Step 2。

**HARD GATE：有 Figma 链接时，禁止跳过 /lx-figma 直接手写 UI 组件。**

### Step 1.6: 检查已有 Checkpoint（恢复机制）

在 Step 2 开始前，检查是否存在对应计划的 checkpoint 文件：

1. **查找 checkpoint 文件**：checkpoint 文件路径规则为 `{plan文件所在目录}/{plan文件名}.checkpoint.md`
   - 例如：plan 为 `docs/plans/2026-03-10-login-plan.md`，则 checkpoint 为 `docs/plans/2026-03-10-login-plan.checkpoint.md`

2. **如果 checkpoint 文件存在**：
   - 读取 checkpoint 文件内容
   - 按 `lx-workflow.mdc`「用户交互规范」确认（`id: "exec-checkpoint"`, options: 从断点继续 / 重新开始）。prompt 须包含：上次完成的 Task 编号、已创建文件列表、关键决策、建议续点。
   - 用户选择继续：加载 checkpoint 数据作为 Task Context Brief，从断点 task 继续执行
   - 用户选择重新开始：删除 checkpoint 文件，从 Task 0 开始

3. **如果 checkpoint 文件不存在**：直接进入 Step 2，首次执行。

---

### Step 2: Execute Task

For each task:

1. **Mark as in_progress**

2. **Generate / Update Task Context Brief**：
   每个 task 开始前维护 Brief（首个 task 也需初始化）：
   ```markdown
   ## 已完成进度
   - Task 0-2 已完成，Task 3 待执行

   ## 已创建文件
   - src/types/chat.ts → 导出 IChatSession, IChatMessage, TSessionStatus
   - src/services/chat/interface.ts → 导出 IChatService

   ## 关键决策
   - 消息列表使用虚拟滚动（react-window）

   ## 当前 Task 注意事项
   - 组件中使用 useChatSessions() 获取数据，不要直接调用 service
   ```

3. **Follow each step exactly** (plan has bite-sized steps)

4. **npm 包变更确认** — 执行过程中涉及以下操作时，必须暂停并等待用户确认：
   - 安装新 npm 包（pnpm add）
   - 删除 npm 包（pnpm remove）
   - 升级/降级 npm 包版本
   - 修改 package.json 的 dependencies/devDependencies

   按「用户交互规范」确认（`id: "exec-npm"`，参数同 `lx-workflow.mdc` npm 包变更确认）。prompt 列出完整清单（包名 + 版本 + 操作 + 用途）。

   **HARD GATE: 未经用户确认，禁止执行任何 npm 包变更操作。**

5. **Incremental Build Verification** — BEFORE any review:
   执行 `lx-project.mdc`「验证命令」中的类型检查和 lint 命令。
   - 构建失败 = task 未完成，必须修复后才能进入 review
   - 不允许 `// @ts-ignore` 或 `eslint-disable` 临时绕过
   - 如果连续 2 个 task 的构建失败都涉及同一个接口，回退到 Task 0 检查契约定义

6. **Plan Compliance Review** — 检查实现是否匹配计划要求：
   - 所有 plan 要求是否都已实现？
   - 是否有超出 plan 范围的内容？（scope creep）
   - 导出的类型/函数/组件是否与 plan 标注一致？

7. **Code Quality Review** — 检查代码质量：
   - 关注点分离是否清晰？
   - 错误处理是否完善？
   - 类型安全？
   - DRY 原则？
   - 边界情况？
   - 如果 `lx-project.mdc` 启用了国际化，检查用户可见文案是否遵循 `.cursor/rules/lx-i18n.mdc`（导入路径、使用方式见该规则）

8. **Mark as completed**

9. **持久化 checkpoint**：task 完成后，立即将当前 Brief 写入 checkpoint 文件：
   - 文件路径：`{plan文件所在目录}/{plan文件名}.checkpoint.md`
   - 文件内容：完整的 Task Context Brief（已完成进度 + 已创建文件 + 关键决策）
   - 每次 task 完成后覆盖写入（始终保持最新状态）
   - checkpoint 写入是必须步骤，不可跳过

### Step 3: Integration Checkpoint (Every 3 Tasks)

每完成 3 个 task（一个 batch），执行集成验证：

1. 启动 `lx-project.mdc` 中的开发服务器命令（`pnpm dev`）
2. 浏览器打开目标页面
3. 验证已实现部分能正常渲染（无白屏、无控制台报错）
4. 如果有 Figma 设计稿，与已实现部分做初步视觉对比

**UI 任务增量交互验证：**

如果当前 batch 包含 UI 任务（变更文件匹配 `lx-project.mdc`「UI 检测路径」配置），集成检查点必须额外执行：

5. **交互路径验证**：使用 browser MCP 工具模拟用户操作
   - `browser_snapshot` → 确认组件渲染到 DOM
   - `browser_click` / `browser_fill` → 执行该 batch 实现的交互
   - `browser_snapshot` → 确认操作后 UI 状态变化符合预期
6. **截图留证**：`browser_screenshot` → 作为 batch 报告的一部分展示给开发者

**这是增量验证，不要求覆盖完整用户路径（完整验证在 lx-06-verify 中执行），但要确保本 batch 新增的 UI 组件"能渲染、能交互"。**

**关键约束：**
- 集成失败 = 当前 batch 未结束，在当前 batch 内修复
- 不允许带着集成问题进入下一个 batch
- 修复集成问题时，优先检查 Task 0 的契约是否被违反
- UI 交互验证失败同样视为集成失败，必须在当前 batch 内修复

### Step 4: Report Between Batches

When batch complete:
- Show what was implemented
- Show build verification output
- Show review results
- Update Task Context Brief
- 按「用户交互规范」确认（`id: "exec-batch-feedback"`, options: 继续下一 batch / 暂停并调整 / 终止执行）

Based on feedback:
- Apply changes if needed
- Execute next batch
- Repeat until complete

### Step 5: Complete Development

After all tasks complete and verified:

**5.1 输出完成汇总**（面向开发者的工作成果总览）：

```
**所有任务已完成。以下是本次工作汇总：**

**完成情况**：N/N 个 task 全部完成

**产出文件**：
| 文件 | 操作 | 说明 |
|------|------|------|
| src/xxx | 新建 | ... |
| src/yyy | 修改 | ... |

**关键决策**：
- [决策 1]

**构建验证**：
- pnpm tsc --noEmit: PASS
- pnpm lint: PASS

接下来进入收尾阶段。
```

## 覆盖：Execution Handoff

**5.2 清理 checkpoint 文件**

所有 task 完成后，删除 checkpoint 文件（工作已全部完成，无需保留断点）：
- 路径：`{plan文件所在目录}/{plan文件名}.checkpoint.md`
- 如文件不存在（例如中途被手动删除），跳过此步即可

**5.3 过渡到 /lx-06-verify → /lx-07-finish**
- Announce: "I'm using the /lx-06-verify skill to verify this work."
- **REQUIRED:** 先执行 /lx-06-verify 完成全量验证（静态 + 浏览器交互）
- 验证通过后，进入 /lx-07-finish 执行收尾

## Task Context Brief Rules

- Brief 由主对话维护，每个 task 完成后更新
- Brief 只包含事实（文件、导出、决策），不包含实现细节
- 每个 task 开始时回顾 Brief，确保理解上下文
- Brief 在每个 task 完成后**同步持久化**到 checkpoint 文件，实现跨会话恢复

## Checkpoint 文件规范

- **路径规则**：`{plan文件所在目录}/{plan文件名}.checkpoint.md`
- **写入时机**：每个 task 完成后（Step 2.9），覆盖写入
- **删除时机**：所有 task 完成后（Step 5.2）
- **内容**：与 Task Context Brief 保持一致（进度 + 文件 + 决策）
- **恢复时机**：新会话执行同一 plan 时（Step 1.6），先检查是否存在 checkpoint
- **gitignore 建议**：checkpoint 文件属于临时工作产物，建议在 `.gitignore` 中忽略 `*.checkpoint.md`

## When to Stop and Ask for Help

**STOP executing immediately when:**
- Hit a blocker mid-batch (missing dependency, test fails, instruction unclear)
- Plan has critical gaps preventing starting
- You don't understand an instruction
- Verification fails repeatedly

**Ask for clarification rather than guessing.**

## When to Revisit Earlier Steps

**Return to Review (Step 1) when:**
- Partner updates the plan based on your feedback
- Fundamental approach needs rethinking
- Build failures indicate Task 0 contract needs revision

**Don't force through blockers** - stop and ask.

## Remember
- Review plan critically first
- **执行前先检查 checkpoint 文件，有则询问用户是否从断点恢复（Step 1.6）**
- **执行前检查 Figma 链接，有则先执行 /lx-figma 获取设计上下文**
- Follow plan steps exactly
- npm 包变更必须先获得用户确认
- 禁止自主执行 git commit / git push
- Run build verification after every task
- Two-stage review: plan compliance first, then code quality
- Integration checkpoint every 3 tasks
- Maintain Task Context Brief for continuity，并在每个 task 完成后写入 checkpoint 文件
- Between batches: just report and wait
- 所有 task 完成后：先删除 checkpoint 文件，再输出完成汇总，然后进入 /lx-06-verify → /lx-07-finish
- Stop when blocked, don't guess
- Never start implementation on main/master branch without explicit user consent

## Related Skills

- Use `feature-scaffold` when creating a new feature module
- Use `page-scaffold` when creating a new route page
- Use `service-scaffold` when creating a new service domain
