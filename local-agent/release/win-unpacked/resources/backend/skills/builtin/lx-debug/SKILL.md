---
name: lx-debug
description: Use when encountering any bug, test failure, or unexpected behavior, before proposing fixes
---

> **Base**: 先阅读 `.cursor/skills/superpowers/systematic-debugging/SKILL.md` 获取基础方法论。
> 基座包含完整的调试流程；辅助技术文档（root-cause-tracing, defense-in-depth, condition-based-waiting 等）位于 `.cursor/skills/superpowers/systematic-debugging/`。
> 以下内容在此基础上覆盖和增强。

# lx-debug（项目增量覆盖）

## 覆盖：Phase 4, Step 1（测试工具）

创建失败测试时，使用 **/lx-tdd** skill 确保测试符合项目分层测试策略（见 `lx-project.mdc`）。

## 覆盖：Execution Handoff

**Related skills:**
- **/lx-tdd** - For creating failing test case (Phase 4, Step 1)
- **/lx-06-verify** - Verify fix worked before claiming success
