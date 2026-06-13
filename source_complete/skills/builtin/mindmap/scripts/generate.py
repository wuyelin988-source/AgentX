"""
Mindmap generator — produces Markdown, Mermaid, and HTML mind maps.
Usage: python generate.py --topic "Topic Name" --depth 3 --format mermaid
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any


# ── Core: tree structure ──

class MindMapNode:
    def __init__(self, text: str, icon: str = ""):
        self.text = text
        self.icon = icon
        self.children: list[MindMapNode] = []

    def add_child(self, child: MindMapNode) -> MindMapNode:
        self.children.append(child)
        return child

    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "icon": self.icon,
            "children": [c.to_dict() for c in self.children],
        }

    @classmethod
    def from_dict(cls, data: dict) -> MindMapNode:
        node = cls(data.get("text", ""), data.get("icon", ""))
        for child_data in data.get("children", []):
            node.children.append(cls.from_dict(child_data))
        return node


def build_from_outline(outline_text: str) -> MindMapNode:
    """Parse indented text outline into a MindMapNode tree.

    Example:
        核心主题
          子主题A
            细节1
            细节2
          子主题B
            细节3
    """
    lines = outline_text.strip().split("\n")
    root = MindMapNode("Root")
    stack: list[tuple[int, MindMapNode]] = [(-1, root)]

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        # Count leading spaces/tabs
        indent = len(line) - len(line.lstrip())
        # Strip common markers
        for prefix in ("- ", "* ", "+ ", "• ", "· ", "→ "):
            if stripped.startswith(prefix):
                stripped = stripped[len(prefix):]
                break

        # Find parent
        while stack and indent <= stack[-1][0]:
            stack.pop()
        if not stack:
            stack = [(-1, root)]

        parent_indent, parent_node = stack[-1]
        new_node = MindMapNode(stripped)
        parent_node.add_child(new_node)
        stack.append((indent, new_node))

    return root


# ── Output formatters ──

def to_markdown(node: MindMapNode, level: int = 0) -> str:
    """Nested Markdown list."""
    if not node.text and not node.children:
        return ""
    lines = []
    prefix = "  " * level
    if node.text:
        icon = f"{node.icon} " if node.icon else ""
        lines.append(f"{prefix}- {icon}{node.text}")
    for child in node.children:
        lines.append(to_markdown(child, level + 1))
    return "\n".join(lines)


def to_mermaid(node: MindMapNode) -> str:
    """Mermaid mindmap diagram."""
    lines = ["mindmap"]
    root_text = node.text.replace('"', "'")

    def _render(n: MindMapNode, depth: int):
        indent = "  " * depth
        text = n.text.replace('"', "'").replace("\n", " ")
        if n.icon:
            text = f"{n.icon} {text}"
        lines.append(f"{indent}{text}")
        for child in n.children:
            _render(child, depth + 1)

    if node.children:
        # Mermaid mindmap format: root then indented children
        lines.append(f"  {root_text}")
        for child in node.children:
            _render(child, 2)
    return "\n".join(lines)


def to_html(node: MindMapNode, title: str = "Mind Map") -> str:
    """Interactive HTML mind map using D3.js."""
    tree_data = json.dumps(node.to_dict(), ensure_ascii=False)
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: #0f172a; overflow: hidden; }}
  #mindmap {{ width: 100vw; height: 100vh; }}
  .node circle {{ fill: #6366f1; stroke: #818cf8; stroke-width: 2px; }}
  .node text {{ font-size: 13px; fill: #e2e8f0; font-weight: 500; }}
  .node.root circle {{ fill: #f59e0b; stroke: #fbbf24; r: 10; }}
  .node.root text {{ font-size: 16px; font-weight: 700; fill: #fbbf24; }}
  .link {{ fill: none; stroke: #334155; stroke-width: 1.5px; }}
</style>
</head>
<body>
<div id="mindmap"></div>
<script src="https://d3js.org/d3.v7.min.js"></script>
<script>
const data = {tree_data};

const width = window.innerWidth;
const height = window.innerHeight;

const svg = d3.select("#mindmap")
  .append("svg")
  .attr("width", width)
  .attr("height", height)
  .call(d3.zoom().scaleExtent([0.3, 3]).on("zoom", (event) => {{
    g.attr("transform", event.transform);
  }}));

const g = svg.append("g").attr("transform", `translate(${{width / 2}}, ${{height / 2}})`);

const root = d3.hierarchy(data);
const tree = d3.tree().size([2 * Math.PI * Math.min(width, height) / 5, Math.min(width, height) / 3]);
tree(root);

const link = g.selectAll(".link")
  .data(root.links())
  .join("path")
  .attr("class", "link")
  .attr("d", d3.linkRadial().angle(d => d.x).radius(d => d.y));

const node = g.selectAll(".node")
  .data(root.descendants())
  .join("g")
  .attr("class", d => "node" + (d.depth === 0 ? " root" : ""))
  .attr("transform", d => `rotate(${{d.x * 180 / Math.PI - 90}}) translate(${{d.y}}, 0)`);

node.append("circle").attr("r", d => d.depth === 0 ? 10 : 5);
node.append("text")
  .attr("dy", "0.31em")
  .attr("x", d => d.x < Math.PI ? 12 : -12)
  .attr("text-anchor", d => d.x < Math.PI ? "start" : "end")
  .text(d => d.data.text);
</script>
</body>
</html>"""


def to_xmind_compat(node: MindMapNode) -> str:
    """FreeMind-compatible XML (.mm format, importable by XMind)."""
    lines = ['<map version="1.0.1">']

    def _render_node(n: MindMapNode, depth: int):
        indent = "  " * depth
        text = n.text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        lines.append(f'{indent}<node TEXT="{text}">')
        for child in n.children:
            _render_node(child, depth + 1)
        lines.append(f"{indent}</node>")

    # Root node
    root_text = node.text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    lines.append(f'  <node TEXT="{root_text}">')
    for child in node.children:
        _render_node(child, 2)
    lines.append("  </node>")
    lines.append("</map>")
    return "\n".join(lines)


# ── AI-assisted expansion ──

def expand_node_with_ai(node: MindMapNode, depth: int = 2, llm_config: dict | None = None) -> MindMapNode:
    """Use LLM to expand a node's children based on its text."""
    if depth <= 0:
        return node

    try:
        import asyncio
        from services.llm import llm_router

        async def _expand():
            prompt = (
                f"Topic: {node.text}\n"
                f"Generate {min(5, 8 - len(node.children))} sub-topics for a mind map.\n"
                "Return ONLY an indented list (2-space indent), each line starting with '- '.\n"
                "Keep each sub-topic under 15 characters. Be specific and concrete."
            )
            result = ""
            async for chunk in llm_router.chat(
                messages=[{"role": "user", "content": prompt}],
                model_config=llm_config or {"provider": "ollama", "model_id": ""},
                stream=True,
            ):
                data = json.loads(chunk)
                if "content" in data:
                    result += data["content"]

            # Parse generated sub-topics
            for line in result.strip().split("\n"):
                line = line.strip()
                for prefix in ("- ", "* ", "+ "):
                    if line.startswith(prefix):
                        text = line[len(prefix):].strip()
                        if text and len(text) <= 20:
                            child = MindMapNode(text)
                            node.add_child(child)
                            expand_node_with_ai(child, depth - 1, llm_config)
                        break
            return node

        return asyncio.run(_expand())
    except Exception:
        return node


# ── CLI ──

def main():
    parser = argparse.ArgumentParser(description="Agent X Mindmap Generator")
    parser.add_argument("--topic", type=str, help="Central topic")
    parser.add_argument("--outline", type=str, help="Path to outline text file (indented list)")
    parser.add_argument("--outline-text", type=str, help="Inline outline text")
    parser.add_argument("--depth", type=int, default=3, help="Max depth (default: 3)")
    parser.add_argument("--format", type=str, default="mermaid",
                        choices=["markdown", "md", "mermaid", "html", "xmind", "all"],
                        help="Output format")
    parser.add_argument("--output", type=str, help="Output file path")
    parser.add_argument("--ai-expand", action="store_true", help="Use AI to expand nodes")
    args = parser.parse_args()

    # Build tree
    root: MindMapNode | None = None

    if args.outline:
        outline_text = Path(args.outline).read_text(encoding="utf-8")
        root = build_from_outline(outline_text)
    elif args.outline_text:
        root = build_from_outline(args.outline_text)
    elif args.topic:
        root = MindMapNode(args.topic)
        # Generate default sub-topics based on common patterns
        defaults = {
            "项目计划": ["目标", "时间线", "资源", "风险", "交付物"],
            "学习笔记": ["核心概念", "关键人物", "时间线", "应用场景", "参考资料"],
            "产品分析": ["市场定位", "核心功能", "竞品对比", "用户反馈", "改进建议"],
            "会议纪要": ["议题", "决策", "行动项", "负责人", "截止日期"],
            "读书笔记": ["核心观点", "论据支撑", "案例", "评价", "行动启发"],
        }
        for key, children in defaults.items():
            if key in args.topic:
                for c in children:
                    root.add_child(MindMapNode(c))
                break
        else:
            # Generic structure
            for c in ["定义", "原因", "影响", "解决方案", "未来趋势"]:
                root.add_child(MindMapNode(c))
    else:
        print("Error: provide --topic, --outline, or --outline-text")
        sys.exit(1)

    # AI expansion
    if args.ai_expand:
        root = expand_node_with_ai(root, args.depth)

    # Generate output
    if args.format in ("markdown", "md"):
        output = to_markdown(root)
    elif args.format == "mermaid":
        output = to_mermaid(root)
    elif args.format == "html":
        output = to_html(root, title=root.text)
    elif args.format == "xmind":
        output = to_xmind_compat(root)
    elif args.format == "all":
        base = args.output or "mindmap"
        for fmt, gen in [("md", to_markdown), ("mermaid", to_mermaid),
                          ("html", to_html), ("mm", to_xmind_compat)]:
            out_path = f"{base}.{fmt}"
            text = gen(root) if fmt != "html" else to_html(root, title=root.text)
            Path(out_path).write_text(text, encoding="utf-8")
            print(f"  → {out_path}")
        return
    else:
        output = to_mermaid(root)

    if args.output:
        Path(args.output).write_text(output, encoding="utf-8")
        print(f"Mindmap saved to: {args.output}")
    else:
        print(output)


if __name__ == "__main__":
    main()
