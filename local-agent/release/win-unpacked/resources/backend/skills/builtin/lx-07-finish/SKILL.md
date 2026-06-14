---
name: lx-07-finish
description: Use when implementation is complete and lx-06-verify has passed - guides completion of development work with two finish levels (complete/standard) covering documentation backfill, git options, and handoff
---

> **Base**: 先阅读 `.cursor/skills/superpowers/finishing-a-development-branch/SKILL.md` 获取基础方法论。
> 以下内容在此基础上覆盖和增强。

# lx-07-finish（项目增量覆盖）

## Overview

所有链路的统一收尾入口。根据是否有关联 PRD 自动选择收尾级别，执行文档回填 + git 交接。

**Core principle:** 回填文档（让下次迭代有据可查）+ 交接给开发者（明确手动操作）。

**前置条件：lx-06-verify 已通过。本 skill 不执行任何验证命令。**

**Announce at start:** "I'm using the /lx-07-finish skill to complete this work."

## Step 0: 确定收尾级别

| 级别         | 触发条件                        | 执行步骤                   |
| ------------ | ------------------------------- | -------------------------- |
| **完整收尾** | 存在关联 PRD（`docs/prd/*.md`） | Step 1 → 2 → 3 → 4 → 5 → 6 |
| **标准收尾** | 无关联 PRD                      | Step 2 → 3b → 4 → 5 → 6    |

判断后向用户展示：

> **收尾级别：** [完整 / 标准]（原因：[有关联 PRD / 无关联 PRD]）

## Step 1: 需求清单验收（仅完整收尾）

回读关联 PRD 中的需求清单（Requirements Checklist），逐项验收：

| REQ-ID | 需求描述      | 验收方式                     | 结果                  |
| ------ | ------------- | ---------------------------- | --------------------- |
| REQ-1  | [从 PRD 复制] | 代码审查 / 浏览器验证 / 测试 | PASS / FAIL / PARTIAL |
| REQ-2  | [从 PRD 复制] | ...                          | ...                   |

**验收规则：**

- 每个 REQ 必须给出具体的验收证据（文件路径、截图、测试输出）
- FAIL 或 PARTIAL 的条目 → 返回修复 → 重新走 lx-06-verify → 再回到本步骤
- 验收结果记录在 Step 3 的 Implementation Record 中

## Step 2: 完成总结

向开发者展示工作成果总结：

```
**本次开发工作已完成并通过验证。**

**功能概要**：[一句话描述完成了什么]

**变更文件** (N 个)：
- [新建] src/views/xxx/index.tsx — 页面入口
- [修改] src/services/xxx.ts — 新增接口
- ...

**验证结果**：（引用 lx-06-verify 输出）
- TypeScript 类型检查: PASS
- ESLint: PASS
- 单元测试: PASS (N/N)
- 浏览器交互验证: PASS / SKIP
```

## Step 3: PRD 回填 + 实施记录

### 3a: PRD 回填（仅完整收尾）

在 PRD 文件中追加 Implementation Record：

```markdown
## Implementation Record

### 文件清单

- src/views/chat/index.tsx — 页面入口
- src/views/chat/components/MessageList.tsx — 消息列表
- ...

### 关键技术决策

- 消息列表使用 react-window（原因：...）
- ...

### 关联资源

- 计划文档: docs/plans/YYYY-MM-DD-xxx.md
- Figma: [链接]
```

### 3b: 写入实施记录（所有收尾级别）

保存到 `docs/plans/YYYY-MM-DD-<feature-name>-record.md`：

```markdown
# [Feature Name] 实施记录

> **日期**: YYYY-MM-DD
> **关联 PRD**: docs/prd/YYYY-MM-DD-xxx.md（如有）
> **关联计划**: docs/plans/YYYY-MM-DD-xxx-plan.md（如有）

## 实施概要

[2-3 句话概括做了什么]

## 文件清单

| 文件                    | 说明     |
| ----------------------- | -------- |
| src/views/xxx/index.tsx | 页面入口 |
| ...                     | ...      |

## 关键技术决策

- [决策 1]（原因：...）

## 验证结果

- pnpm tsc --noEmit: PASS
- pnpm lint: PASS
- 浏览器交互验证: PASS / SKIP
```

## Step 4: 更新 FEATURES.md

按以下规则更新 `docs/FEATURES.md`：

**新建功能模块**（本次新建了页面级目录）：追加新行

```markdown
| 新功能名 | docs/prd/YYYY-MM-DD-xxx.md | src/views/xxx/index.tsx | 开发中 |
```

**迭代已有功能**：更新对应行的状态列

如本次无功能模块新增或迭代，跳过此步。

## Step 5: 变更影响分级 + Commit 建议 + MR 描述

按 `lx-workflow.mdc` 中的「变更影响分级」规则判断：

- **行为变更** → `feat:` / `fix:` 前缀；有 PRD 时追加 Changelog
- **内部变更** → `refactor:` / `perf:` / `chore:` 前缀
- **琐碎修复** → `fix:` / `style:` / `chore:` 前缀

输出：

```
**建议的 commit message：**
`feat: 增加文档管理模块`

**MR/PR 描述**（在 Git 平台上创建 Merge Request 时使用）：

Title: feat: 增加文档管理模块

## Summary
- [变更点 1]
- [变更点 2]

## Test Plan
- [ ] 类型检查通过
- [ ] 代码规范检查通过
- [ ] 浏览器交互验证通过 / 不涉及 UI
- [ ] [功能验证步骤]

请在确认代码无误后自行提交。
```

## Step 6: 交接清单

```
**你需要手动完成的步骤：**

1. [ ] 审查以上变更文件
2. [ ] 执行 git 命令提交代码
3. [ ] [如有] 在 Git 平台上创建 Merge Request / Pull Request
4. [ ] [如有] 通知相关同事 review
5. [ ] [如本次新增/修改了 gt 文案] 执行 `pnpm i18n` 导出待翻译 Excel，交翻译后 `pnpm i18n:import --excel <路径>` 导入
6. [ ] [建议] 如尚未执行过正式代码审查，创建 MR 前可通过 `/lx-code-review` 触发独立审查链路

**以上全部完成后，本次开发工作即告结束。**
```

**补充项（按需添加）：**

- 如果涉及环境变量变更 → 提醒同步 `.env.example`
- 如果涉及 npm 包变更 → 提醒团队成员重新 `pnpm install`
- 如果涉及数据库 / API 变更 → 提醒后端同步

## 收尾级别速查

| 步骤                     | 完整 | 标准 |
| ------------------------ | :--: | :--: |
| Step 0: 确定级别         |  ✓   |  ✓   |
| Step 1: 需求验收         |  ✓   |  —   |
| Step 2: 完成总结         |  ✓   |  ✓   |
| Step 3a: PRD 回填        |  ✓   |  —   |
| Step 3b: 实施记录        |  ✓   |  ✓   |
| Step 4: FEATURES.md      |  ✓   |  ✓   |
| Step 5: Commit + MR 描述 |  ✓   |  ✓   |
| Step 6: 交接清单         |  ✓   |  ✓   |

## Red Flags

**Never:**

- 自主执行 git commit / git push / git merge
- 在 lx-06-verify 未通过时执行收尾
- 跳过 PRD 回填（完整收尾时）
- 遗漏交接清单

**Always:**

- 有 PRD 时必须执行需求清单验收（Step 1），不可跳过
- 所有级别都必须输出完成总结（Step 2）和交接清单（Step 6）
- 引用 lx-06-verify 的验证结果，不重复执行验证命令

## 覆盖：Execution Handoff

**Called by:**

- **/lx-06-verify** — 验证通过后进入本 skill
- 所有链路的最终步骤

**Depends on:**

- **/lx-06-verify** — 必须已通过，本 skill 不执行验证

## Related Skills

- Use `git-workflow` for branch naming, commit format, and merge strategy
