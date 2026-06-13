"""
Tool decorator registry — replaces hardcoded registry.register() calls.

Usage:
    @tool(
        name="python_exec",
        description="Execute Python code in sandbox",
        parameters={"type": "object", "properties": {"code": {"type": "string"}}, "required": ["code"]},
    )
    def python_exec(code: str, **kwargs) -> dict:
        ...
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any, Callable, ParamSpec, TypeVar

logger = logging.getLogger(__name__)

P = ParamSpec("P")
R = TypeVar("R")


@dataclass
class ToolDef:
    """Metadata for a single tool."""
    name: str
    description: str = ""
    parameters: dict[str, Any] = field(default_factory=lambda: {
        "type": "object", "properties": {}, "required": []
    })
    handler: Callable[..., Any] | None = None
    category: str = "builtin"  # builtin / mcp / custom
    tags: list[str] = field(default_factory=list)

    def to_openai_schema(self) -> dict:
        """Convert to OpenAI function-calling schema format."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            }
        }


class ToolRegistry:
    """
    Central registry for all tools — supports both decorator and manual registration.
    Replaces the previous _shared.ToolRegistry.
    """
    _instance: ToolRegistry | None = None

    def __init__(self):
        self._tools: dict[str, ToolDef] = {}

    @classmethod
    def get_global(cls) -> ToolRegistry:
        """Singleton access for convenience."""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def reset_global(cls):
        """Reset the global singleton (useful for testing)."""
        cls._instance = None

    def register(self, *, name: str, description: str = "", parameters: dict = None,
                 handler: Callable = None, category: str = "builtin", tags: list = None) -> ToolDef:
        """Register a tool manually (backward compat)."""
        tool_def = ToolDef(
            name=name,
            description=description,
            parameters=parameters or {"type": "object", "properties": {}, "required": []},
            handler=handler,
            category=category,
            tags=tags or [],
        )
        self._tools[name] = tool_def
        logger.debug("Registered tool: %s", name)
        return tool_def

    def register_def(self, tool_def: ToolDef) -> ToolDef:
        """Register a pre-built ToolDef (used by decorator)."""
        self._tools[tool_def.name] = tool_def
        return tool_def

    def get(self, name: str) -> ToolDef | None:
        return self._tools.get(name)

    def list_tools(self) -> list[dict[str, Any]]:
        return [
            {"name": t.name, "description": t.description, "category": t.category}
            for t in self._tools.values()
        ]

    def get_openai_schemas(self) -> list[dict]:
        return [t.to_openai_schema() for t in self._tools.values()]

    def __len__(self):
        return len(self._tools)

    def __contains__(self, name: str) -> bool:
        return name in self._tools

    def __iter__(self):
        return iter(self._tools.values())

    def names(self) -> list[str]:
        return list(self._tools.keys())


def tool(
    *,
    name: str,
    description: str = "",
    parameters: dict = None,
    category: str = "builtin",
    tags: list[str] = None,
):
    """
    Decorator to register a function as a tool.

    Example:
        @tool(name="python_exec", description="Execute Python code",
              parameters={"type": "object", "properties": {"code": {"type": "string"}}, "required": ["code"]})
        def python_exec(code: str, **kwargs) -> dict:
            return {"result": eval(code)}
    """
    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        tool_def = ToolDef(
            name=name,
            description=description,
            parameters=parameters or {"type": "object", "properties": {}, "required": []},
            handler=func,
            category=category,
            tags=tags or [],
        )
        # Auto-register into global registry
        ToolRegistry.get_global().register_def(tool_def)
        # Also store on the function for introspection
        func._tool_def = tool_def
        func.__name__ = name  # Override name for cleaner repr
        return func
    return decorator


def collect_tools() -> list[ToolDef]:
    """Collect all tools from the global registry."""
    return list(ToolRegistry.get_global())
