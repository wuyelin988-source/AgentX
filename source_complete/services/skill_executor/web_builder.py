"""Web Builder 模板 Mixin"""


from typing import Any

from services.skill_executor._shared import os, re

class WebBuilderMixin:
    """Web Builder HTML/CSS/JS/README 模板"""

    def _web_builder_index(self, project_name: str, user_input: str) -> str:
        return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{project_name}</title>
  <link rel="stylesheet" href="./style.css" />
</head>
<body>
  <main class="app">
    <section class="hero">
      <p class="eyebrow">Agent X Web Builder</p>
      <h1>{project_name}</h1>
      <p class="desc">{user_input[:160]}</p>
      <button id="primaryAction">开始使用</button>
    </section>
    <section class="cards">
      <article><h2>数据看板</h2><p>展示关键指标和进度。</p></article>
      <article><h2>任务流程</h2><p>把重复工作拆成可执行步骤。</p></article>
      <article><h2>产物管理</h2><p>集中查看文件、来源和输出。</p></article>
    </section>
  </main>
  <script src="./app.js"></script>
</body>
</html>
"""


    def _web_builder_css(self) -> str:
        return """body { margin: 0; font-family: Inter, 'Microsoft YaHei', sans-serif; background: #f7f8fb; color: #111827; }
.app { max-width: 1040px; margin: 0 auto; padding: 56px 24px; }
.hero { padding: 48px; border-radius: 28px; background: linear-gradient(135deg, #fff, #eef2ff); box-shadow: 0 24px 80px rgba(15, 23, 42, .08); }
.eyebrow { color: #5d63f0; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; }
h1 { font-size: 48px; margin: 12px 0; }
.desc { max-width: 720px; color: #4b5563; line-height: 1.8; }
button { border: 0; border-radius: 999px; background: #111827; color: white; padding: 12px 22px; cursor: pointer; }
.cards { display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; margin-top: 24px; }
article { background: white; border-radius: 20px; padding: 22px; box-shadow: 0 12px 40px rgba(15, 23, 42, .06); }
@media (max-width: 760px) { .cards { grid-template-columns: 1fr; } h1 { font-size: 34px; } }
"""


    def _web_builder_js(self) -> str:
        return """document.getElementById('primaryAction')?.addEventListener('click', () => {
  alert('Agent X Web 项目已就绪，可以继续让我接入数据或扩展功能。')
})
"""


    def _web_builder_readme(self, project_name: str, user_input: str) -> str:
        return f"""# {project_name}

由 Agent X `web_builder` 生成。

## 原始需求
{user_input}

## 使用
直接打开 `index.html` 查看页面。
"""


    def _slugify(self, value: str) -> str:
        value = value.strip().lower()
        replacements = {
            "筒仓": "silo", "容重": "weight", "报告": "report",
            "库存": "inventory", "到货": "arrival", "检测": "inspection",
        }
        for zh, en in replacements.items():
            value = value.replace(zh, f"-{en}-")
        value = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
        return re.sub(r"-{2,}", "-", value)[:64] or "agent-x-skill"


    def _file_artifact(self, file_path: str, task_id: str) -> dict[str, Any]:
        size = os.path.getsize(file_path) if os.path.exists(file_path) else 0
        ext = file_path.rsplit(".", 1)[-1].lower() if "." in file_path else "file"
        return {
            "name": os.path.basename(file_path),
            "path": file_path,
            "type": ext,
            "size": f"{size/1024:.1f}KB" if size > 1024 else f"{size}B",
            "size_bytes": size,
            "taskId": task_id,
        }


