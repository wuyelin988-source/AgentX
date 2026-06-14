---
name: lx-03-plan
description: Use when you have a spec or requirements for a multi-step task, before touching code
---

> **Base**: 先阅读 `.cursor/skills/superpowers/writing-plans/SKILL.md` 获取基础方法论。
> 以下内容在此基础上覆盖和增强。

# lx-03-plan（项目增量覆盖）

**Announce at start:** "I'm using the /lx-03-plan skill to create the implementation plan."

**Save plans to:** `docs/plans/YYYY-MM-DD-<feature-name>.md`

## 覆盖：Architecture-first Task Ordering

**Each plan MUST order tasks bottom-up by the project's architectural dependency direction（contracts → implementation → data → UI → assembly）.**

> 具体分层顺序和目录结构由 `lx-project.mdc`「架构分层顺序」定义，以该配置为准。

**关键约束：**
- Task 0 必须先完成并确认，后续 task 基于已定义的接口工作
- 每个 task 的输入/输出（导出了什么类型、函数、组件）在计划中明确标注
- 如果实施中发现需要修改 Task 0 的接口，必须暂停并更新计划

## 覆盖：Plan Document Header

**Every plan MUST start with this header:**

```markdown
# [Feature Name] Implementation Plan

> **REQUIRED:** Use /lx-04-execute to implement this plan task-by-task.

**Goal:** [One sentence describing what this builds]

**Architecture:** [2-3 sentences about approach]

**Tech Stack:** [Key technologies/libraries]

---
```

## 覆盖：Task Structure

````markdown
### Task N: [Component Name]

**Exports:** [明确标注此 task 导出的类型/函数/组件]

**Depends on:** [列出依赖的前置 task 及其导出]

**Files:**
- Create: `exact/path/to/file.py`
- Modify: `exact/path/to/existing.py:123-145`
- Test: `tests/exact/path/to/test.py`

**Step 1: Write the failing test**

```python
def test_specific_behavior():
    result = function(input)
    assert result == expected
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/path/test.py::test_name -v`
Expected: FAIL with "function not defined"

**Step 3: Write minimal implementation**

```python
def function(input):
    return expected
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/path/test.py::test_name -v`
Expected: PASS

**Step 5: Commit**

```bash
git add tests/path/test.py src/path/file.py
git commit -m "feat: add specific feature"
```
````

## 模块分工与并行开发

**核心原则：最大化团队吞吐率。** 分工设计以提升整体产出效率为首要目标：

- **并行优先**：在满足依赖约束的前提下，尽可能让更多 Task Group 能同时开发
- **关键路径最短化**：识别关键路径（最长依赖链），优先分配最强资源或拆分为更小的可并行单元
- **接口先行解耦**：通过 Task 0 的契约层定义，使下游模块可以基于 interface + mock 并行开发，无需等实现完成
- **瓶颈识别**：在并行度分析中标注瓶颈 Task（被多个 Group 依赖的 Task），建议优先完成

**每个涉及多模块的计划 MUST 在末尾包含此章节：**

````markdown
## 模块分工与并行开发

### 并行度分析

| Task Group | 包含 Tasks | 可与哪些 Group 并行 | 前置依赖 | 瓶颈标注 |
|------------|-----------|-------------------|---------|---------|
| Group A    | Task 2-3  | Group B           | Task 0-1 | — |
| Group B    | Task 4-5  | Group A           | Task 0-1 | — |

### 并行开发指引

- Task 0（类型/接口契约层）必须先完成并合入主分支，作为所有并行工作的共享基础
- 各 Group 从主分支创建独立 feature 分支
- 模块间通过 Task 0 定义的 interface 通信，禁止跨模块直接引用实现
- 集成时按依赖顺序逐个合入，每次合入后跑完整构建验证
- 冲突解决：以 Task 0 的接口定义为准，实现层面的冲突由后合入方适配

### 分工建议

**有明确提出需要分工实现，才需要进行分工设计**

> 以下为建议分配，请团队确认后再开始执行：

- Group A → [建议负责人/角色]
- Group B → [建议负责人/角色]
````

**单人任务**也需要标注 Task Group（便于看清并行度），但"分工建议"可省略。

## Remember

- Exact file paths always
- Complete code in plan (not "add validation")
- Exact commands with expected output
- DRY, YAGNI, TDD, frequent commits
- Task ordering follows dependency direction (contracts → services → data → UI → assembly)
- 涉及多模块时必须包含"模块分工与并行开发"章节

## 覆盖：Execution Handoff

After saving the plan, 按 `lx-workflow.mdc`「用户交互规范」确认（`id: "plan-review"`, options: 确认通过 / 需要调整）。prompt 告知文件路径，提醒查阅 task 排序和依赖关系。

**HARD GATE：未经开发者明确确认，禁止进入 /lx-04-execute。若需调整，修改文件后重新确认。**

如果涉及多人协作，**还需等团队确认分工后**才能进入 /lx-04-execute。
