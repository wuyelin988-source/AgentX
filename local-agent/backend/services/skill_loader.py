import os
import re
import shutil
import tempfile
import zipfile
import yaml
from pathlib import Path
import config

REPO_BUILTIN_SKILLS = config.BACKEND_DIR / "skills" / "builtin"

BUILTIN_SKILLS = {
    "pdf": """---
name: pdf
description: "PDF 文件处理。当用户需要对 PDF 进行操作时使用，包括读取、提取文本、提取表格、合并、拆分、旋转、水印、加密、OCR 识别。只要提到 .pdf 文件即使用本技能。"
---

# PDF 文档处理专家

## 前置依赖
```bash
pip install pypdf pdfplumber reportlab pymupdf
```

## 工具速查
| 任务 | 推荐库 | 说明 |
|------|--------|------|
| 合并/拆分/旋转/水印/加密 | pypdf | 轻量纯 Python |
| 提取文本/表格(结构化) | pdfplumber | 精度高支持坐标 |
| 创建排版 PDF | reportlab | 支持段落/表格/样式 |
| 渲染为图片/快速提取 | pymupdf | 速度最快 |

## pypdf 基础操作
```python
from pypdf import PdfReader, PdfWriter
reader = PdfReader("doc.pdf")
text = "".join(page.extract_text() for page in reader.pages)

writer = PdfWriter()
for path in ["a.pdf", "b.pdf"]:
    for page in PdfReader(path).pages:
        writer.add_page(page)
with open("merged.pdf", "wb") as f:
    writer.write(f)
```

## pdfplumber 表格提取
```python
import pdfplumber, pandas as pd
with pdfplumber.open("doc.pdf") as pdf:
    for t in pdf.pages[0].extract_tables():
        if t: df = pd.DataFrame(t[1:], columns=t[0])
```

## OCR 兜底
如果 pypdf/pdfplumber 提取文字为空或乱码，用 pymupdf 渲染为图片后 OCR 识别。
""",

    "docx": """---
name: docx
description: "Word 文档处理。创建或编辑 .docx 文件。当用户要求生成、导出 Word 文档，或对现有 .docx 编辑时使用本技能。最终交付物为文档时默认生成 .docx。"
---

# DOCX 文档创建与编辑

## 前置依赖
```bash
pip install python-docx beautifulsoup4
```

## 工作流 A：创建新文档 (HTML -> DOCX)

### 1. 分析内容基调，推演视觉风格
- 公文/法律/学术场景：仅用 #000000 和 #333333，衬线字体
- 现代文档：无衬线体，可适当使用彩色强调
- 行高 1.5-1.8，段落间距统一

### 2. 编写语义化 HTML（Word 渲染限制）
- 禁用 Flexbox/CSS Grid/float/position:absolute/fixed。分栏用无边框表格
- 禁用 CSS变量/calc()/clamp()/伪类/@media
- 字体大小用 pt 或 px，颜色用 Hex 值，禁用 rgba()/hsla()
- 字体声明：先英文后中文 `font-family: Arial, "Microsoft YaHei", SimSun, sans-serif;`
- 严格按 h1-h6 分配层级，代码用 <code> 标签

### 3. 转换
```python
from bs4 import BeautifulSoup
from docx import Document
def html_to_docx(html_path, docx_path):
    soup = BeautifulSoup(open(html_path, encoding="utf-8"), "html.parser")
    doc = Document()
    # 将 HTML 元素映射为 Word 段落/表格
    doc.save(docx_path)
```

## 工作流 B：编辑现有文档
```python
from docx import Document
doc = Document("input.docx")
for para in doc.paragraphs:
    para.text = para.text.replace("旧文本", "新文本")
doc.save("output.docx")
```

## Troubleshooting
| 问题 | 处理方式 |
|------|----------|
| flex/grid 布局错位 | 改用无边框表格 |
| 输出样式丢失 | 确认 CSS 选择器不嵌套过深 |
| 中文乱码 | 确认 HTML 头部有 <meta charset="UTF-8"> |
| 替换命中数为0 | 文本被Word拆成多个run，退回XML层面操作 |
""",

    "xlsx": """---
name: xlsx
description: "Excel 表格处理。创建、编辑或分析 .xlsx/.csv 文件。当用户要求生成、处理 Excel 表格或数据分析时使用。包括数据清洗、公式计算、图表生成、条件格式。"
---

# XLSX 电子表格处理

## 前置依赖
```bash
pip install openpyxl pandas xlsxwriter matplotlib
```

## 核心原则
1. 零公式错误：不得出现 #REF! #DIV/0! #VALUE!
2. 视觉美观：统一字体，表头层次分明，列宽适配
3. 图表配套：存在对比/趋势时生成图表
4. 保留已有模板：修改现有文件时匹配原有格式
5. 保护原表数据：汇总创建新文件，分析在原表新增Sheet

## 关键原则：使用公式，不要硬编码值
```python
sheet['B10'] = '=SUM(B2:B9)'    # 正确
sheet['C5'] = '=(C4-C2)/C2'     # 正确
sheet['B10'] = 5000              # 错误 - 不要硬编码
```

## 图表布局（TwoCellAnchor 网格系统）
```python
from openpyxl.chart import BarChart
from openpyxl.drawing.spreadsheet_drawing import TwoCellAnchor
CHART_START, COLS, ROWS, GAP_C, GAP_R = 19, 7, 15, 1, 2
def place_chart(ws, chart, grid_row, grid_col):
    a = TwoCellAnchor()
    a._from.col = grid_col * (COLS + GAP_C)
    a._from.row = CHART_START + grid_row * (ROWS + GAP_R)
    a.to.col = a._from.col + COLS
    a.to.row = a._from.row + ROWS
    chart.anchor = a
    ws._charts.append(chart)
```
禁止使用 ws.add_chart() + width/height，该方案单位是cm易重叠。

## 财务模型规范
- 硬编码值：蓝色文字(RGB:0,0,255)
- 公式结果：黑色文字
- 跨表引用：绿色文字
- 关键假设：黄色背景

## 公式验证
- 先在2-3个单元格测试，确认值正确再批量应用
- 检查除以零(#DIV/0!)、无效引用(#REF!)
""",

    "pptx": """---
name: pptx
description: "PPT 演示文稿处理。创建、读取、编辑 .pptx 文件。当用户需要做幻灯片、演示文稿、PPT时使用。支持 HTML 转 PPTX、模板套用、演讲稿生成。"
---

# PPTX 演示文稿

## 前置依赖
```bash
pip install python-pptx
```

## 创建新 PPT (HTML -> PPTX)
1. 分析内容基调，确定视觉风格（色板/字体/节奏）
2. 编写 HTML，每张幻灯片为独立 <section> 元素
3. 用 python-pptx 转换

```html
<section>
  <h1>项目进展汇报</h1>
  <p>2026年5月 | 产品部</p>
</section>
<section>
  <h2>核心指标</h2>
  <ul><li>DAU 突破 500 万</li></ul>
</section>
```

## 读取现有 PPT
```python
from pptx import Presentation
prs = Presentation("input.pptx")
for slide in prs.slides:
    for shape in slide.shapes:
        if shape.has_text_frame:
            print(shape.text)
```

## 编辑 PPT
```python
prs = Presentation("input.pptx")
for shape in prs.slides[0].shapes:
    if shape.has_text_frame:
        for para in shape.text_frame.paragraphs:
            para.text = para.text.replace("旧文本", "新文本")
prs.save("output.pptx")
```

## 设计原则
1. 一页一个观点
2. 图多文少，数据可视化优先
3. 色彩克制，主色+辅色不超过3种
""",

    "browser": """---
name: browser
description: "网页浏览与数据抓取。当需要访问网页、抓取信息、填写表单或搜索/API无法获取数据时使用。基于 nodriver + Chromium CDP。"
---

# Browser 浏览器自动化

## 加载方式
```python
import sys, os
sys.path.insert(0, os.path.join(os.getenv("SKILL_PATH"), "browser", "scripts"))
import browser
from logger import logger
```

## 基本用法
```python
print(browser.navigate("https://www.baidu.com"))
print(browser.click(1))          # 索引来自快照 Interactive elements
print(browser.fill(0, "搜索内容", press_enter=True))
print(browser.screenshot("page.jpg"))
print(browser.record_video("demo.mp4", duration=5))  # 需系统安装 ffmpeg
```

## 表单交互
通过快照中的元素索引操作，无需 CSS 选择器：
```python
browser.fill(0, "搜索内容", press_enter=True)
browser.select_option(3, option_text="选项一")
```

## 可信网站推荐
| 任务 | 推荐网站 |
|------|----------|
| 股票行情 | https://so.eastmoney.com |
| 基金净值 | https://fund.eastmoney.com/ |
| 天气预报 | https://www.nmc.cn/ |
| 学术搜索 | https://scholar.google.com/ |

## 注意事项
- 先进首页再搜索，不要拼接深层 URL
- 禁止一上来把关键词拼进地址栏 (?key=)
- 遇到验证码/登录调用 browser.request_manual() 弹出浏览器窗口
""",

    "deep_research": """---
name: deep_research
description: "深度研究。针对复杂主题的多来源深度调研，先界定问题再检索核验，生成有证据支撑的研究报告。适用于技术选型、行业分析、竞品调研、政策研究等。"
---

# Deep Research 深度研究

## 核心原则
1. 问题驱动：先确定要回答什么，再决定搜什么
2. 原始来源优先：官方文档、论文、财报、监管披露
3. 关键结论可溯源：每个判断都能找到支撑来源
4. 只对关键判断二次核验：数字、排名、争议点
5. 宁可少写不补空话：证据薄弱就缩短该节

## 工作流

### 1. 界定研究任务
最多补3个关键问题：最终解决什么？偏决策还是分析？限定范围？

### 2. 制定研究框架
拆成3-6个研究维度，每个维度写清核心问题、来源类型、关键词

### 3. 资料获取（按顺序）
先用搜索工具拉摘要 -> 再抓全文 -> 动态页面用 browser

### 4. 建立证据台账
| # | 结论 | 来源 | 类型 | 作者 | 时间 | 证据摘录 | 置信度 |
正文只允许使用台账里已记录过的判断。

### 5. 对关键判断定向核验
精确数字、排名、"行业第一"类表述、时间敏感数据必须二次核验

### 6. 综合分析
区分事实/解释/推测/建议，说明结论适用边界和局限

## 反空话约束
以下写法默认低质量：
- "近年来得到了广泛关注"
- "显著提升效率"
- "某头部机构测试显示"
优先改成事实句、比较句、限定句。
""",

    "web_builder": """---
name: web_builder
description: "网站构建器。从零构建网站和Web应用。当用户需要创建网站、做前端页面、搭建系统时使用。采用计划驱动工作流。"
---

# Web Builder 网站构建

## 项目定型（根据需求匹配原型）

| 用户说 | 推断 | 推荐方案 |
|--------|------|----------|
| "做产品介绍页" | 静态展示 | Vite + Tailwind |
| "做管理后台" | 复杂交互SPA | React + shadcn/ui + Zustand |
| "做博客" | 全栈需CMS | Next.js + MDX |
| "后端用Python" | 前后端分离 | Vite + FastAPI |

## 构建顺序（铁律）
1. 项目结构 -> 创建目录和配置文件
2. 全局样式 -> Tailwind 配置、CSS变量
3. 布局骨架 -> Header + Footer + 主内容区
4. 路由占位 -> 所有路由指向占位页面
5. 逐页实现 -> 按路由表顺序，一次一个页面
6. 数据对接 -> 接入真实API/数据库

## 代码质量基线
- 交互元素必须有 hover/active/focus 样式
- 不允许白屏，加载时必须有骨架屏或spinner
- 表单必须有输入验证+错误提示
- 手机端无横向滚动条，点击区域>=44px
- TypeScript strict模式，不用any
- 单组件不超过200行
""",

    "stock_analysis": """---
name: stock_analysis
description: "股票分析。获取A股/港股/美股实时数据，进行技术分析、公司研究、多股票对比。当用户提到股票代码、股价、涨跌、证券研究时使用。"
---

# Stock Analysis 股票分析

## 前置依赖
需要配合 browser 技能使用。

## 数据源
| 类型 | 来源 | URL |
|------|------|-----|
| 美股行情 | 东方财富美股 | https://quote.eastmoney.com/us/{SYMBOL}.html |
| A股详情 | 东方财富 | https://quote.eastmoney.com/{6位代码}.html |
| 基金 | 天天基金 | https://fund.eastmoney.com/ |
| SEC文件 | SEC EDGAR | https://www.sec.gov/cgi-bin/browse-edgar |

## 常用工作流

### 美股公司概览
browser -> 打开东方财富美股页面 -> 提取价格/涨跌幅/市值/PE/成交量/52周高低

### 多股票对比
依次访问各股票页面 -> 整理关键指标并排输出对比表格

### A股查询
先搜索确认代码 -> 进入详情页 -> 提取实时行情/换手率/市盈率

## 注意事项
- 批量获取历史数据用API而非逐天浏览
- 优先用搜索工具，搜不到再用 browser
""",

    "meeting_notes": """---
name: meeting_notes
description: "会议纪要生成。从会议录音或文字记录生成结构化会议纪要，提取决议和待办事项。当用户需要整理会议记录时使用。"
---

# Meeting Notes 会议纪要

## 能力
- 从文字记录生成结构化纪要
- 提取所有 Action Items
- 标注关键决策和时间节点
- 支持 Markdown/Docx 输出
- 对比历次会议追踪未完成事项

## 输出模板
```markdown
# 会议纪要 — [主题]
**日期**：YYYY-MM-DD
**参会人**：...
**记录人**：AI 生成

## 一、讨论要点
1. **要点** — 简述

## 二、决议事项
1. 通过 — ...

## 三、待办事项
| # | 负责人 | 任务 | 截止 | 优先级 |

## 四、下次会议
- 时间：...
- 议题：...
```
""",
}


class SkillLoader:
    def __init__(self):
        self._sync_repo_builtin_skills()
        self._ensure_builtin_skills()

    def _sync_repo_builtin_skills(self) -> None:
        """Copy repo backend/skills/builtin → ~/.local-agent/skills/builtin (incl. WPS cloud skills)."""
        if not REPO_BUILTIN_SKILLS.is_dir():
            return
        dst_root = config.SKILLS_DIR / "builtin"
        dst_root.mkdir(parents=True, exist_ok=True)
        for item in REPO_BUILTIN_SKILLS.iterdir():
            if not item.is_dir() or not (item / "SKILL.md").is_file():
                continue
            dst = dst_root / item.name
            shutil.copytree(item, dst, dirs_exist_ok=True)

    def _ensure_builtin_skills(self):
        builtin_dir = config.SKILLS_DIR / "builtin"
        for name, content in BUILTIN_SKILLS.items():
            skill_dir = builtin_dir / name
            skill_dir.mkdir(parents=True, exist_ok=True)
            skill_file = skill_dir / "SKILL.md"
            if not skill_file.exists():
                skill_file.write_text(content, encoding="utf-8")

    def list_skills(self) -> list[dict]:
        skills = []
        for source in ["builtin", "community", "user"]:
            source_dir = config.SKILLS_DIR / source
            if not source_dir.exists():
                continue
            for item in source_dir.iterdir():
                if item.is_dir():
                    skill = self._parse_skill(item / "SKILL.md", source)
                    if skill:
                        skills.append(skill)
        return skills

    def _parse_skill(self, path: Path, source: str) -> dict | None:
        if not path.exists():
            return None
        content = path.read_text(encoding="utf-8")
        meta = {}
        body = content
        if content.startswith("---"):
            match = re.match(r"^---\n(.*?)\n---\n(.*)", content, re.DOTALL)
            if match:
                try:
                    meta = yaml.safe_load(match.group(1)) or {}
                except yaml.YAMLError as e:
                    from config import log_warn
                    log_warn(f"SKILL.md YAML 解析失败 {path}: {e}")
                body = match.group(2)
        return {
            "name": str(meta.get("name", path.parent.name)),
            "dir_name": path.parent.name,
            "description": str(meta.get("description", "")),
            "source": source,
            "content": body.strip(),
        }

    def load_skill(self, name: str) -> dict | None:
        for source in ["builtin", "community", "user"]:
            path = config.SKILLS_DIR / source / name / "SKILL.md"
            skill = self._parse_skill(path, source)
            if skill:
                return skill
        normalized = name.replace("_", "-").lower()
        for skill in self.list_skills():
            aliases = {
                skill["name"].lower(),
                skill.get("dir_name", "").lower(),
                skill["name"].replace("_", "-").lower(),
                skill.get("dir_name", "").replace("_", "-").lower(),
            }
            if name.lower() in aliases or normalized in aliases:
                return self.load_skill(skill.get("dir_name") or skill["name"])
        return None

    def delete_skill(self, name: str) -> bool:
        """Delete user/community skills from disk. Builtin skills stay protected."""
        normalized = name.replace("_", "-").lower()
        for skill in self.list_skills():
            source = skill.get("source")
            if source == "builtin":
                continue
            aliases = {
                skill["name"].lower(),
                skill.get("dir_name", "").lower(),
                skill["name"].replace("_", "-").lower(),
                skill.get("dir_name", "").replace("_", "-").lower(),
            }
            if name.lower() in aliases or normalized in aliases:
                dir_name = skill.get("dir_name") or skill["name"]
                skill_dir = (config.SKILLS_DIR / source / dir_name).resolve()
                source_root = (config.SKILLS_DIR / source).resolve()
                if skill_dir == source_root or not str(skill_dir).startswith(str(source_root)):
                    return False
                if skill_dir.is_dir():
                    shutil.rmtree(skill_dir)
                    return True
        return False

    def install_skill(self, source_path: str, target_source: str = "user") -> dict:
        src = Path(source_path).expanduser().resolve()
        if target_source not in {"user", "community"}:
            raise ValueError("技能只能安装到 user 或 community")
        if not src.exists():
            raise ValueError("技能包路径不存在")

        temp_dir = None
        root = src
        try:
            if src.is_file():
                if src.suffix.lower() != ".zip":
                    raise ValueError("仅支持 zip 技能包或目录")
                temp_dir = Path(tempfile.mkdtemp(prefix="agentx_skill_"))
                with zipfile.ZipFile(src) as zf:
                    for item in zf.infolist():
                        target = (temp_dir / item.filename).resolve()
                        if not str(target).startswith(str(temp_dir.resolve())):
                            raise ValueError("技能包包含非法路径")
                    zf.extractall(temp_dir)
                root = temp_dir

            skill_file = root / "SKILL.md"
            if not skill_file.exists():
                candidates = [p for p in root.iterdir() if p.is_dir() and (p / "SKILL.md").exists()]
                if len(candidates) == 1:
                    root = candidates[0]
                    skill_file = root / "SKILL.md"
            if not skill_file.exists():
                raise ValueError("技能包必须包含 SKILL.md")

            skill = self._parse_skill(skill_file, target_source)
            if not skill:
                raise ValueError("SKILL.md 无法解析")
            dir_name = re.sub(r"[^a-zA-Z0-9_.-]+", "-", skill.get("name") or root.name).strip(".-").lower()
            if not dir_name:
                raise ValueError("技能名称无效")

            target_root = config.SKILLS_DIR / target_source
            target_root.mkdir(parents=True, exist_ok=True)
            dst = (target_root / dir_name).resolve()
            if not str(dst).startswith(str(target_root.resolve())):
                raise ValueError("技能安装路径非法")
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(root, dst)
            installed = self._parse_skill(dst / "SKILL.md", target_source) or {}
            installed["dir_name"] = dir_name
            return installed
        finally:
            if temp_dir and temp_dir.exists():
                shutil.rmtree(temp_dir, ignore_errors=True)

    def get_skill_descriptions(self) -> str:
        skills = self.list_skills()
        lines = []
        for s in skills:
            lines.append(f"- {s['name']}: {s['description']}")
        return "\n".join(lines)


        # ------------------------------------------------------------------
        # 云同步功能
        # ------------------------------------------------------------------

        def upload_skill(self, name: str, source: str = "user") -> dict:
            """
            将本地技能上传到云端。
        
            实现逻辑：
            1. 打包技能目录为 zip
            2. 通过配置的云端 API 上传
            3. 云端不存在则新建，已存在则覆盖更新
        
            当前为本地模拟实现，实际部署时替换为真实 API 调用。
            """
            skill_path = self._find_skill_path(name)
            if not skill_path:
                return {"error": f"技能 '{name}' 不存在于本地"}

            # TODO: 替换为真实云端 API 调用
            # 参考: manage_skills(action="upload", names=[name])
            # 实际实现需要:
            #   1. 打包 skill_path 目录为 zip
            #   2. POST 到云端 skills API
            #   3. 返回上传结果
            cloud_endpoint = os.getenv("AGENTX_SKILLS_CLOUD_URL", "")
            if not cloud_endpoint:
                # 本地模式：标记为已同步
                sync_file = os.path.join(skill_path, ".cloud_synced")
                with open(sync_file, "w") as f:
                    f.write(f"synced_at={__import__('time').time()}")
                return {"ok": True, "skill": name, "mode": "local", "path": skill_path}

            # 云端模式（待实现）
            return {"ok": False, "error": "云端同步 API 尚未配置 (AGENTX_SKILLS_CLOUD_URL)"}

        def delete_skill_cloud(self, name: str) -> dict:
            """从云端和本地同时移除技能"""
            cloud_endpoint = os.getenv("AGENTX_SKILLS_CLOUD_URL", "")
            # 先删除本地
            local_deleted = self.delete_skill(name)
            if not local_deleted:
                return {"error": f"技能 '{name}' 不存在或不可删除"}
        
            if not cloud_endpoint:
                return {"ok": True, "skill": name, "mode": "local"}
        
            # TODO: 调用云端删除 API
            return {"ok": True, "skill": name, "mode": "local", "cloud": "not_configured"}

        def get_cloud_status(self) -> dict:
            """获取云端同步状态"""
            cloud_endpoint = os.getenv("AGENTX_SKILLS_CLOUD_URL", "")
            skills = self.list_skills()
            synced = []
            for skill in skills:
                skill_path = self._find_skill_path(skill.get("name", ""))
                if skill_path:
                    sync_file = os.path.join(skill_path, ".cloud_synced")
                    if os.path.exists(sync_file):
                        synced.append(skill["name"])
        
            return {
                "connected": bool(cloud_endpoint),
                "endpoint": cloud_endpoint[:50] + "..." if cloud_endpoint else "",
                "total_skills": len(skills),
                "synced_skills": synced,
                "synced_count": len(synced),
            }

        def _find_skill_path(self, name: str) -> str:
            """查找技能的本地路径"""
            import config as _cfg
            skills_dir = getattr(_cfg, "SKILLS_DIR", None)
            if skills_dir and os.path.isdir(skills_dir):
                path = os.path.join(skills_dir, name)
                if os.path.isdir(path):
                    return path
            # 尝试默认路径
            for base in ["skills", "data/skills"]:
                path = os.path.join(base, name)
                if os.path.isdir(path):
                    return path
            return ""

    # ------------------------------------------------------------------
    # 云同步功能
    # ------------------------------------------------------------------

    def upload_skill(self, name: str, source: str = "user") -> dict:
        """将本地技能上传到云端。当前为本地模拟实现。"""
        skill_path = self._find_skill_path(name)
        if not skill_path:
            return {"error": f"技能 '{name}' 不存在于本地"}
        cloud_endpoint = os.getenv("AGENTX_SKILLS_CLOUD_URL", "")
        if not cloud_endpoint:
            sync_file = os.path.join(skill_path, ".cloud_synced")
            with open(sync_file, "w") as f:
                f.write(f"synced_at={__import__('time').time()}")
            return {"ok": True, "skill": name, "mode": "local", "path": skill_path}
        return {"ok": False, "error": "云端同步 API 尚未配置 (AGENTX_SKILLS_CLOUD_URL)"}

    def delete_skill_cloud(self, name: str) -> dict:
        """从云端和本地同时移除技能"""
        cloud_endpoint = os.getenv("AGENTX_SKILLS_CLOUD_URL", "")
        local_deleted = self.delete_skill(name)
        if not local_deleted:
            return {"error": f"技能 '{name}' 不存在或不可删除"}
        if not cloud_endpoint:
            return {"ok": True, "skill": name, "mode": "local"}
        return {"ok": True, "skill": name, "mode": "local", "cloud": "not_configured"}

    def get_cloud_status(self) -> dict:
        """获取云端同步状态"""
        cloud_endpoint = os.getenv("AGENTX_SKILLS_CLOUD_URL", "")
        skills = self.list_skills()
        synced = []
        for skill in skills:
            skill_path = self._find_skill_path(skill.get("name", ""))
            if skill_path:
                sync_file = os.path.join(skill_path, ".cloud_synced")
                if os.path.exists(sync_file):
                    synced.append(skill["name"])
        return {
            "connected": bool(cloud_endpoint),
            "endpoint": cloud_endpoint[:50] + "..." if cloud_endpoint else "",
            "total_skills": len(skills),
            "synced_skills": synced,
            "synced_count": len(synced),
        }

    def _find_skill_path(self, name: str) -> str:
        """查找技能的本地路径"""
        import config as _cfg
        skills_dir = getattr(_cfg, "SKILLS_DIR", None)
        if skills_dir and os.path.isdir(skills_dir):
            path = os.path.join(skills_dir, name)
            if os.path.isdir(path):
                return path
        for base in ["skills", "data/skills"]:
            path = os.path.join(base, name)
            if os.path.isdir(path):
                return path
        return ""



skill_loader = SkillLoader()

