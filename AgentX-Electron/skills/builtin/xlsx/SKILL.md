---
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
