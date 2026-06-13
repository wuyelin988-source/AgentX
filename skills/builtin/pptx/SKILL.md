---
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
