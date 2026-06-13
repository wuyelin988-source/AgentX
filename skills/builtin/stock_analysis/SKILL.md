---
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
