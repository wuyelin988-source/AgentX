---
name: desktop_control
description: "Windows 桌面操控和本机排障。当用户需要修电脑、操控鼠标键盘、窗口管理、截图OCR、语音输出、进程管理时使用。"
---

# Windows Desktop Control

## 前置依赖
已在虚拟环境中安装：pyautogui, pygetwindow, pyperclip, psutil, easyocr, edge-tts

## 使用方式
优先调用 `python_exec` 执行 `desktop_automation.execute_action()`，不要只给用户静态建议。

Python 桌面自动化 API（通过 `execute_action(action, params)` 调用）：

### 屏幕信息
```python
from services.desktop_automation import get_screen_info
info = get_screen_info()
# {"width": 1920, "height": 1080, "mouse_x": 500, "mouse_y": 300, ...}
```

### 鼠标操作
```python
from services.desktop_automation import (
    mouse_move, mouse_click, mouse_double_click, mouse_right_click,
    mouse_drag, mouse_scroll
)
mouse_move(500, 300)              # 移动鼠标
mouse_click(500, 300)             # 左键单击
mouse_double_click(500, 300)      # 双击
mouse_right_click(500, 300)       # 右键
mouse_drag(100, 100, 500, 500)    # 拖拽
mouse_scroll(-3)                  # 向下滚动3格
```

### 键盘操作
```python
from services.desktop_automation import keyboard_type, keyboard_hotkey
keyboard_type("Hello World")       # 输入文本
keyboard_hotkey("ctrl", "c")       # 复制
keyboard_hotkey("ctrl", "v")       # 粘贴
keyboard_hotkey("alt", "tab")      # 切换窗口
keyboard_hotkey("win", "d")        # 显示桌面
```

### 剪贴板
```python
from services.desktop_automation import clipboard_get, clipboard_set
clipboard_set("要复制的内容")
text = clipboard_get()["text"]
```

### 窗口管理
```python
from services.desktop_automation import window_list, window_focus, window_move, window_minimize, window_close
windows = window_list()            # 列出所有窗口
window_focus("Chrome")             # 激活Chrome窗口
window_move("Chrome", 0, 0, 800, 600)  # 移动+调整大小
window_minimize("Chrome")          # 最小化
window_close("Chrome")             # 关闭
```

### 截图 + OCR
```python
from services.desktop_automation import screenshot, ocr_image, screenshot_ocr
# 截全屏
result = screenshot()
# 截指定区域 (left, top, width, height)
result = screenshot(region=(100, 100, 800, 600))
# 截屏+OCR
result = await screenshot_ocr()
print(result["text"])  # 识别出的文字
# 对已有图片OCR
result = await ocr_image("screenshot.png")
```

### 语音输出
```python
from services.desktop_automation import text_to_speech
await text_to_speech("你好，我是Agent X", voice="zh-CN-XiaoxiaoNeural")
# 支持多种语音：zh-CN-XiaoxiaoNeural(女), zh-CN-YunxiNeural(男)
```

### 进程管理
```python
from services.desktop_automation import process_list, process_kill
procs = process_list("chrome")     # 过滤Chrome进程
process_kill(1234)                  # 终止PID=1234的进程
```

## 综合入口（推荐）
```python
from services.desktop_automation import execute_action
result = await execute_action("mouse_click", {"x": 500, "y": 300})
result = await execute_action("screenshot_ocr", {"region": [0, 0, 800, 600]})
result = await execute_action("text_to_speech", {"text": "操作完成"})
```

## 风险分层
- 低风险：查询屏幕信息、截图、OCR、剪贴板、窗口列表、进程列表。可直接执行。
- 中风险：鼠标点击、键盘输入、窗口操作、剪贴板写入、进程终止。用户明确要求后执行。
- 高风险：关闭用户窗口、终止系统进程、批量文件操作。解释风险并等待确认。

## 回复要求
- 聊天区用自然语言说明正在做什么和最终结论
- 具体操作通过 `python_exec` 调用 `desktop_automation` 执行
- 每个操作拆成独立步骤，分步执行
