---
name: lx-tdd
description: Use when implementing any feature or bugfix, before writing implementation code
---

> **Base**: 先阅读 `.cursor/skills/superpowers/test-driven-development/SKILL.md` 获取基础方法论。
> 反模式参考：`.cursor/skills/superpowers/test-driven-development/testing-anti-patterns.md`
> 以下内容在此基础上覆盖和增强。

# lx-tdd（项目增量覆盖）

## 覆盖：项目级测试策略

遵循 `lx-project.mdc`「测试策略」中定义的分层规则（各层级的 TDD 严格度和说明以该配置为准）。

**判断原则（逻辑型 vs 纯展示型组件）：** 如果组件包含条件分支、副作用或状态变换逻辑，归入"逻辑型"走标准 TDD；否则归入"纯展示型"走宽松路线。

## 新增：Iron Law 的适用范围

> 基座中的 Iron Law 仅对上方"严格"和"标准"层级强制执行。"宽松"和"豁免"层级以 `lx-project.mdc`「验证命令」中的类型检查和 lint 为最低质量门禁。
