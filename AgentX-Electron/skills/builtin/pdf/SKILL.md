---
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
