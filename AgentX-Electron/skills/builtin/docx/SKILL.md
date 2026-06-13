---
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
