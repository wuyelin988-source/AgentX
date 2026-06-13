---
name: lx-figma
description: 当用户提供 Figma Make URL 或提及"设计稿实现"、"Make 实现"、"Figma 转代码"时使用。将 Make 源码适配为符合项目工程规范的可集成代码。
---

# lx-figma Skill

## 触发条件

满足以下任一条件时使用本技能：
- 用户提供了 Figma Make URL（`figma.com/make/...`）
- 用户提及"设计稿实现"、"Make 实现"、"Figma 转代码"
- 用户要求将 Make 源码适配到项目中

---

## 三阶段工作流

### Phase 1：获取与理解（通用流程）

1. **获取 Make 源码**：用户提供 Make 项目链接后，通过 Figma MCP **Resources 能力**直接拉取 Make 项目的源码文件（.tsx/.css 等）
   - 这是直接获取 Make 已生成的代码，**不是**通过 `get_design_context` 读取视觉结构再重新生成
   - 避免二次转换导致的信息丢失和风格偏差
2. **阅读并理解**：分析拉取到的组件源码、结构、样式意图、数据依赖
3. **识别协同标注**：
   - `{/* i18n: key_name */}` → 文案标注，适配时用 `gt('中文')` 直写，规范见 `.cursor/rules/lx-i18n.mdc`
   - `{/* API: METHOD /path */}` → API 接入点标注
   - `{/* COMPONENT_BOUNDARY: Name */}` → 组件拆分建议
4. **可选视觉参考**：可通过 `get_screenshot` 获取截图辅助理解，但代码以 Make 源码为准

### Phase 2：规划适配方案（向开发确认）

在动手写代码之前，先完成以下规划，**并向开发者确认**（避免返工）：

遵循 `.cursor/rules/lx-figma.mdc` 中的项目特定适配规则，规划以下内容：

#### 2.1 文件归属
- 确定每个组件的目标目录（page-specific vs shared）
- 确定页面入口文件路径

#### 2.2 组件拆分方案
- 识别 > 200 行的组件，规划拆分策略
- 利用 `COMPONENT_BOUNDARY` 标注确定拆分边界
- 列出将生成的文件清单

#### 2.3 业务逻辑剥离
- 识别需要抽取到 hooks 的逻辑
- 评估是否需要新建 service/query/store

#### 2.4 i18n 处理
- 列出所有用户可见文案，适配时用 `gt('中文')` 直写（一句一调用，变量用占位符）
- 遵循 `.cursor/rules/lx-i18n.mdc` 中的国际化规范

#### 2.5 导入路径转换规划
- 遵循 `.cursor/rules/lx-figma.mdc` 中的导入路径转换规则

#### 2.6 颜色 Token 评估
- 检查 Make 输出中的语义 Token 是否已在项目中注册
- 若未注册，按 `.cursor/rules/lx-figma.mdc` 中的颜色映射规则处理

### Phase 3：执行适配 + 验证

**HARD GATE — 视觉保真度原则：**

Make 源码中已使用项目合法 Token / 组件 prop 的视觉属性（color、font-size、spacing、hover/active 状态），**禁止在适配时修改**。仅允许以下情况变更：
1. Token 不存在于项目中，需要按 `lx-figma.mdc` Section C 映射
2. 与项目已有组件的 API 不兼容，需要等价替换（必须保持视觉效果一致）

**任何视觉属性的变更必须在适配方案（Phase 2）中显式列出并说明理由。未列出的视觉变更视为违规。**

1. **按方案逐文件生成代码**，严格遵循 `.cursor/rules/lx-figma.mdc` 中的所有工程规则
2. **对照验证清单逐项检查**：见 `.cursor/rules/lx-figma.mdc` 中的「工程适配验证清单」（Section J）
   - **设计验收不可跳过**：必须通过浏览器截图与 Make 源码 / Figma 截图进行视觉比对，逐项确认颜色、字号、交互状态一致
3. **文案**：用户可见文案全部用 `gt('中文')`，不手写翻译；开发补齐翻译时执行 `pnpm i18n` 得到 Excel 交翻译后 `pnpm i18n:import`

---

## 关键工程规则（摘要）

> 完整规则见 `.cursor/rules/lx-figma.mdc` 和 `.cursor/rules/lx-design-system.mdc`

本项目工程约束（摘要，完整定义见 `AGENTS.md` 和 `lx-project.mdc`）：
- **单文件 < 400 行**，一文件一组件
- **业务逻辑**抽到 `hooks/` 目录，组件只负责渲染
- **依赖方向**：见 `lx-project.mdc`「架构分层顺序」
- **命名**：组件文件 PascalCase，非组件文件 camelCase

项目特定规则（组件导入路径、图标库、i18n 实现、静态资源路径等）见 `.cursor/rules/lx-figma.mdc`

---

## 参考资料

- Figma MCP 工程适配规则（含验证清单）：`.cursor/rules/lx-figma.mdc`
- 设计系统守护规则：`.cursor/rules/lx-design-system.mdc`
- 国际化与 gt 规范：`.cursor/rules/lx-i18n.mdc`
- 项目架构约定：`AGENTS.md`
