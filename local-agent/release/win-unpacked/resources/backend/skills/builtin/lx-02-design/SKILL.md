---
name: lx-02-design
description: "You MUST use this before any creative work - creating features, building components, adding functionality, or modifying behavior. Explores user intent, requirements and design before implementation."
---

> **Base**: 先阅读 `.cursor/skills/superpowers/brainstorming/SKILL.md` 获取基础方法论。
> 以下内容在此基础上覆盖和增强。

# lx-02-design（项目增量覆盖）

## Overview

Help turn ideas into fully formed designs and specs through natural collaborative dialogue.

Start by understanding the current project context, then ask questions one at a time to refine the idea. Once you understand what you're building, present the design and get user approval.

<HARD-GATE>
Do NOT invoke any implementation skill, write any code, scaffold any project, or take any implementation action until you have presented a design and the user has approved it. This applies to EVERY project regardless of perceived simplicity.
</HARD-GATE>

## Anti-Pattern: "This Is Too Simple To Need A Design"

Every project goes through this process. A todo list, a single-function utility, a config change — all of them. "Simple" projects are where unexamined assumptions cause the most wasted work. The design can be short (a few sentences for truly simple projects), but you MUST present it and get approval.

## Checklist

You MUST create a task for each of these items and complete them in order:

1. **Explore project context** — check files, docs, recent commits
   - **[Figma 检测 HARD GATE]** 扫描关联 PRD（`docs/prd/*.md`）的「参考资料」部分和用户消息中是否包含 `figma.com` 链接
     - 若存在：**必须**先执行 lx-figma Phase 1（获取 Make 源码并理解设计意图）+ Phase 2（规划适配方案），将产出作为技术方案的设计输入，再进入下一步
     - 若不存在：正常进入下一步
2. **Ask clarifying questions** — one at a time, understand purpose/constraints/success criteria
3. **Propose 2-3 approaches** — with trade-offs and your recommendation
4. **Present design** — in sections scaled to their complexity, get user approval after each section
5. **Write design doc** — 将完整技术方案（含测试策略）写入 `docs/plans/YYYY-MM-DD-<topic>-design.md` 并保存到磁盘
6. **技术方案 Review（含测试策略）** — 告知开发者文件已保存，请在 IDE 中查阅并确认；**HARD GATE：必须得到开发者明确确认后，才能进入 /lx-03-plan**
7. **Transition to implementation** — invoke /lx-03-plan skill to create implementation plan

## The Process

> 问题探索、方案提议、设计呈现的完整流程见基座 `.cursor/skills/superpowers/brainstorming/SKILL.md`。

**技术方案 Review（HARD GATE）:**
- 将完整技术方案（含测试策略）写入 `docs/plans/YYYY-MM-DD-<topic>-design.md`
- 技术方案应包含：架构选型理由、技术总体架构（模块关系图等）、API 设计（接口定义/数据格式）、数据模型、第三方依赖、异常边界设计、兼容性设计、性能约束、安全设计、公共模块变更影响、技术监控、技术风险
- **Figma 适配规划**（当 Step 1 中存在 Figma 链接时，此章节**必填**，否则省略）：
  - 文件归属：每个组件的目标目录（page-specific vs shared）
  - 组件拆分方案：> 200 行的组件拆分策略、`COMPONENT_BOUNDARY` 边界、文件清单
  - 业务逻辑剥离：需抽取到 hooks 的逻辑、是否需新建 service/query/store
  - i18n 文案清单：所有用户可见文案列表（适配时用 `gt('中文')` 直写）
  - 颜色 Token 评估：Make 输出中的语义 Token 是否已在项目中注册，未注册的处理方案
- **测试策略与关键用例**（必备）：
  - 按"项目级测试策略"（见 `lx-project.mdc`「测试策略」）判定每个模块的测试层级（严格/标准/宽松/豁免）
  - 列出"严格"和"标准"层级的关键测试用例设计（输入、预期输出、边界条件）
  - 标注"宽松"和"豁免"层级的验证方式（构建验证 / 视觉对比）
  - 格式示例：
    | 模块 | 测试层级 | 关键用例 | 验证方式 |
    |------|---------|---------|---------|
    | chatService | 严格 | 发送消息成功/失败/重试、会话列表分页 | 单元测试 TDD |
    | useChatStore | 标准 | 状态初始化、消息追加、乐观更新回滚 | 集成测试 |
    | MessageBubble | 宽松 | — | tsc + lint + 视觉检查 |
- 文件保存后，按 `lx-workflow.mdc`「用户交互规范」确认（`id: "design-review"`, options: 确认通过 / 需要调整）。prompt 告知文件路径，提醒关注架构选型和测试策略。
- **HARD GATE：开发者明确确认后，才能进入 /lx-03-plan。若需调整，修改文件后重新确认。**
- 如果 PRD 中有技术背景/非功能性需求，技术方案应与之对应和细化

## After the Design

**Documentation:**
- 设计文档已在技术方案 Review 步骤中写入 `docs/plans/YYYY-MM-DD-<topic>-design.md`，开发者确认后可生成建议的 commit message（**不自主执行 git commit**）

## 覆盖：Execution Handoff

**Implementation:**
- Invoke the /lx-03-plan skill to create a detailed implementation plan
- Do NOT invoke any other skill. /lx-03-plan is the next step.

