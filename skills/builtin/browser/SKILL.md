---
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
