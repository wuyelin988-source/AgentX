"""系统提示词构建 + 格式化辅助 Mixin — 从 data/prompts/ 外部模板加载"""

import json
from services.skill_executor._shared import _TOOLS_DEF, _cfg, datetime, json, os, re
from typing import Any

# 正则：匹配引号包裹的文本（含中文引号）
_QUOTE_RE = r'[`"\u201c\u201d\'\u2018\u2019]'


class PromptBuilderMixin:
    """系统提示词组装、意图摘要、显示标题、格式化回复 — 模板来自 data/prompts/"""

    def _build_system_prompt(self, mode: str, skill: dict | None, work_dir: str, simple_search: bool = False) -> str:
        """Build system prompt from external template files."""
        today = datetime.now().strftime("%Y年%m月%d日")
        if skill:
            base = f"今天是 {today}。\n{skill['content']}\n\n当前工作目录: {work_dir}"
            if skill.get("name") == "desktop_control" or skill.get("dir_name") == "desktop-control":
                from services.prompt_loader import desktop_control_rules
                base += desktop_control_rules()
            if skill.get("name") in {"wps365", "wps_docs", "dbsheet"} or skill.get("dir_name") in {"wps365", "wps_docs", "dbsheet"}:
                from services.prompt_loader import wps_skill_rules
                base += wps_skill_rules(str(_cfg.SKILLS_DIR / "builtin"))
        else:
            base = f"今天是 {today}。\n你是一个智能助手，帮助用户完成各种任务。"

        if simple_search:
            base += "\n\n" + self._get_se_mode_instructions("search_summary")
        elif mode == "ask":
            base += "\n\n" + self._get_se_mode_instructions("ask")
        elif mode == "plan":
            base += "\n\n" + self._get_se_mode_instructions("plan")
        else:
            craft_text = self._get_se_mode_instructions("craft")
            craft_text = craft_text.replace("{date}", today)
            tools_json = json.dumps(_TOOLS_DEF, ensure_ascii=False, indent=2)
            craft_text = craft_text.replace(
                "## 核心行为规则",
                f"可用工具：\n{tools_json}\n\n## 核心行为规则"
            )
            base += "\n\n" + craft_text
            # Inject verification rules for accuracy
            from services.harness import Verifier
            v = Verifier(work_dir)
            base += "\n\n" + v.generate_verification_prompt(work_dir)

        return base

    def _get_se_mode_instructions(self, mode: str) -> str:
        """Load skill_executor mode instructions from external JSON."""
        from services.prompt_loader import se_mode_instructions
        return se_mode_instructions(mode)

    def _intent_summary(self, user_input: str) -> str:
        text = user_input.strip().replace("\n", " ")
        if self._is_desktop_control_request(text):
            return "分析用户问题：这是需要操作本机系统的任务，我会先判断风险，再选择合适工具执行。"
        if self._is_simple_search(text):
            count = self._requested_search_count(text)
            return f"分析用户问题：这是联网检索和整理任务，用户要求约 {count} 条结果；我会先搜索最新来源，再按来源归纳总结。"
        return f"分析用户问题：{text[:80]}"

    def _skill_display_title(self, skill_name: str | None, simple_search: bool = False) -> str:
        if simple_search:
            return "选择执行流程：联网搜索与信息整理"
        if skill_name in {"desktop-control", "desktop_control"}:
            return "选择执行流程：本机系统修复与桌面控制"
        if skill_name:
            return f"选择执行流程：{skill_name}"
        return "选择执行流程：通用对话"

    def _clean_skill_query(self, text: str) -> str:
        cleaned = re.sub(r"^(帮我|请|给我|我想|我要|需要)", "", text.strip())
        cleaned = re.sub(r"(分析|研究|查询|检索|浏览|抓取|创建|生成|做一个|做个)", "", cleaned).strip()
        return cleaned or text.strip()

    def _extract_project_name(self, text: str) -> str:
        """从文本中提取引号包裹的项目名"""
        import re as _re
        _QUOTES = chr(0x201c) + chr(0x201d) + "`" + chr(39) + chr(34)
        _pat = "[" + _QUOTES + "]([^" + _QUOTES + "]{2,40})[" + _QUOTES + "]"
        m = _re.search(_pat, text)
        if m:
            return m.group(1)
        if chr(0x540e) + chr(0x53f0) in text or chr(0x7ba1) + chr(0x7406) in text:
            return "agent-x-dashboard"
        if chr(0x5b98) + chr(0x7f51) in text:
            return "agent-x-website"
        return "agent-x-web-app"

    def _extract_skill_name(self, text: str) -> str:
        """从文本中提取技能名"""
        import re as _re
        _SKILL_KW = "(?:skill|" + chr(0x6280) + chr(0x80fd) + ")[" + chr(0xff1a) + ":\\s`" + chr(39) + chr(34) + "]"
        _SKILL_KW += "([a-zA-Z0-9_\\-" + chr(0x4e00) + "-" + chr(0x9fa5) + "]{2,40})"
        m = _re.search(_SKILL_KW, text, _re.I)
        if m:
            return m.group(1)
        _QUOTES = chr(0x201c) + chr(0x201d) + "`" + chr(39) + chr(34)
        _pat = "[" + _QUOTES + "]([a-zA-Z0-9_\\-" + chr(0x4e00) + "-" + chr(0x9fa5) + "]{2,40})[" + _QUOTES + "]"
        m = _re.search(_pat, text)
        return m.group(1) if m else "custom-business-skill"
    def _format_stock_analysis_reply(self, query: str, search_result: dict[str, Any]) -> str:
        results = search_result.get("results") or []
        lines = [
            f"已为 `{query}` 启动 `stock_analysis`。",
            "",
            "## 当前能做到",
            "- 联网检索行情、新闻、公司/品种资料和财报线索",
            "- 在右侧产物面板展示来源，便于继续深挖",
            "- 对加密货币已接入实时 Binance 行情；股票/期货先走公开网页来源",
            "",
            "## 本次检索结果",
        ]
        for idx, item in enumerate(results[:8], 1):
            title = item.get("title", "")
            snippet = item.get("snippet", "")
            lines.append(f"{idx}. **{title}**：{snippet[:120]}")
        if not results:
            lines.append("未检索到可靠结果。")
        return "\n".join(lines)

    def _format_research_reply(self, query: str, search_result: dict[str, Any]) -> str:
        results = search_result.get("results") or []
        lines = [
            f"已围绕 `{query}` 完成多来源检索。",
            "",
            "## 初步资料线索",
        ]
        for idx, item in enumerate(results[:10], 1):
            lines.append(f"{idx}. **{item.get('title', '')}**：{(item.get('snippet') or '')[:140]}")
        lines.extend([
            "",
            "下一步可以让我继续做：证据交叉核验、观点对比、输出 Word/PPT/表格报告。",
        ])
        return "\n".join(lines)

    def _skill_template(self, name: str, user_input: str) -> str:
        return f"""---
name: {name}
description: "Agent X 用户自定义技能。用于：{user_input[:120]}"
---

# {name}

## 何时使用
当用户提出与本技能业务流程相关的任务时使用。

## 输入
- 用户自然语言需求
- 可选附件、文件路径或业务数据

## 执行流程
1. 明确用户目标和约束
2. 收集必要输入
3. 调用 `scripts/run.py` 或按本文件流程执行
4. 输出结果和产物位置

## 验收标准
- 能说明执行了什么
- 能产出明确结果或文件
- 失败时给出缺少的输入或修复建议
"""

    def _format_tool_preview(self, name: str, args: dict, output: str) -> str:
        if name == "powershell_exec":
            return f"```powershell\n{args.get('command', '')}\n```\n\nOutput\n{output}"
        if name == "python_exec":
            return f"```python\n{args.get('code', '')}\n```\n\nOutput\n{output}"
        return output