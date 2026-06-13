---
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
