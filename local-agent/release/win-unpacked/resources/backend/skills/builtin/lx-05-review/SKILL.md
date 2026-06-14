---
name: lx-05-review
description: Use when completing tasks, implementing major features, before merging, or when receiving review feedback — covers both requesting and handling code review
---

> **Base**: 先阅读以下两个基座技能获取基础方法论：
>
> - `.cursor/skills/superpowers/requesting-code-review/SKILL.md`
> - `.cursor/skills/superpowers/receiving-code-review/SKILL.md`
>
> 以下内容在此基础上覆盖和增强，合并两个基座为单一工作流。

# lx-05-review（项目增量覆盖）

## Overview

This skill covers the complete code review lifecycle: requesting review to catch issues early, and handling review feedback with technical rigor.

**Core principle:** Review early, review often. Verify before implementing feedback. Technical correctness over social comfort.

---

## Part 1: Requesting Review

> 基础方法论（触发时机、git SHA 获取、如何 dispatch code-reviewer、按优先级处理反馈）见 `.cursor/skills/superpowers/requesting-code-review/SKILL.md`。

---

## Part 2: Receiving Review Feedback

> 基础方法论（Response Pattern、Forbidden Responses、Unclear Feedback 处理、When to Push Back、Implementation Order、Acknowledging Correct Feedback）见 `.cursor/skills/superpowers/receiving-code-review/SKILL.md`。

---

## 两轮 Review 规则

所有 code review 必须执行两轮：

| 轮次                     | 关注点             | 检查内容                                                                                                  |
| ------------------------ | ------------------ | --------------------------------------------------------------------------------------------------------- |
| **第一轮：内容正确性**   | 每个文件内部的逻辑 | 函数逻辑、类型定义、业务规则、Plan 合规性                                                                 |
| **第二轮：跨文件一致性** | 文件之间的引用关系 | 交叉引用对齐（如 Called by / Hands off to）、术语统一、文档与代码同步、冗余内容清理、Mermaid 节点 ID 对齐 |

**执行方式：**

1. 完成第一轮后，标记为「第一轮完成」
2. 强制切换视角：忽略单文件内容，只看文件间的关系
3. 逐对检查：每对有引用关系的文件，验证引用方和被引用方是否一致
4. 发现问题后修复，修复后对受影响的文件重新检查一致性

## Integration with Workflows

**Executing Plans:**

- Two-stage review after each task: spec compliance first, then code quality
- Review after each batch (3 tasks)
- Get feedback, apply, continue

**Ad-Hoc Development:**

- Review before merge
- Review when stuck

## Red Flags

**Never:**

- Skip review because "it's simple"
- Ignore Critical issues
- Proceed with unfixed Important issues
- Argue with valid technical feedback
- Implement feedback without verification
- Use performative agreement

**Always:**

- Verify feedback against codebase reality
- Test each fix individually
- Push back with technical reasoning when warranted

## Project-Specific 检查项

代码审查时，除基座方法论外，参考 Agent 上下文中已加载的项目规则执行额外检查。典型来源包括：

- `lx-project.mdc` — 架构分层、命名约定、框架检查、国际化开关
- `lx-design-system.mdc` — 文件规范
- 其他 `alwaysApply: true` 的项目规则（如 `AGENTS.md`、自定义编码规范等）

上下文中未发现相关规则时跳过对应检查。

## 覆盖：Execution Handoff

**Called by:**

- **/lx-04-execute** — Two-stage review after each task
- 新功能 / Figma 实现链路中，位于 /lx-04-execute 之后、/lx-06-verify 之前

## Related Skills

- Use `/lx-code-review` for formal MR-level review before merging

## Review Template

See `.cursor/skills/superpowers/requesting-code-review/` for the complete review dispatch template.
