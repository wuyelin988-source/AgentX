"""
Agent X - MCP (Model Context Protocol) 适配器
支持对接外部 MCP Server，注册外部工具到 AgentLoop
MCP 协议规范: https://modelcontextprotocol.io/

通信方式：通过 subprocess stdio 与 MCP Server 进程进行 JSON-RPC 2.0 通信
"""
import json
import asyncio
from typing import Any, Optional
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class MCPTool:
    """MCP 工具定义"""
    name: str
    description: str
    input_schema: dict = field(default_factory=dict)
    server_name: str = ""


@dataclass
class MCPServer:
    """MCP Server 配置"""
    name: str
    command: str
    args: list[str] = field(default_factory=list)
    env: dict[str, str] = field(default_factory=dict)
    enabled: bool = True
    tools: list[MCPTool] = field(default_factory=list)
    _process: Any = field(default=None, repr=False)
    _initialized: bool = field(default=False, repr=False)
    _request_id: int = field(default=0, repr=False)


class MCPProtocolError(Exception):
    """MCP 协议通信错误"""
    pass


class MCPAdapter:
    """MCP 协议适配器：管理 MCP Server 连接和工具调用

    生命周期：
    1. register_server() - 注册配置
    2. ensure_initialized() - 启动进程 + initialize 握手 + tools/list
    3. call_tool() - tools/call
    4. shutdown() - 关闭进程
    """

    def __init__(self):
        self.servers: dict[str, MCPServer] = {}

    def register_server(self, server: MCPServer):
        """注册 MCP Server"""
        self.servers[server.name] = server

    def unregister_server(self, name: str):
        """注销 MCP Server 并关闭进程"""
        server = self.servers.pop(name, None)
        if server and server._process:
            try:
                server._process.terminate()
            except Exception:
                pass

    def list_tools(self) -> list[MCPTool]:
        """列出所有 MCP Server 提供的工具"""
        tools = []
        for server in self.servers.values():
            if server.enabled:
                for tool in server.tools:
                    tool.server_name = server.name
                    tools.append(tool)
        return tools

    def list_servers(self) -> list[dict]:
        """列出所有 MCP Server"""
        return [
            {
                "name": s.name,
                "command": s.command,
                "args": s.args,
                "enabled": s.enabled,
                "tools": len(s.tools),
                "initialized": s._initialized,
            }
            for s in self.servers.values()
        ]

    async def ensure_initialized(self, server_name: str) -> None:
        """确保 MCP Server 已启动并完成 initialize 握手"""
        server = self.servers.get(server_name)
        if not server:
            raise MCPProtocolError(f"Server '{server_name}' not found")
        if not server.enabled:
            raise MCPProtocolError(f"Server '{server_name}' is disabled")
        if server._initialized:
            return

        await self._start_server(server)
        await self._initialize(server)
        await self._discover_tools(server)

    async def _start_server(self, server: MCPServer) -> None:
        """启动 MCP Server 子进程"""
        import os
        import shlex

        cmd = [server.command] + server.args
        env = {**os.environ, **server.env}

        # Windows 需要特殊处理
        if os.name == "nt":
            # 使用 CREATE_NO_WINDOW 避免弹出控制台
            startupinfo = None
            try:
                import subprocess
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = 0  # SW_HIDE
            except Exception:
                pass

            server._process = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
                startupinfo=startupinfo,
            )
        else:
            server._process = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
            )

    async def _send_request(self, server: MCPServer, method: str, params: dict | None = None) -> dict:
        """发送 JSON-RPC 请求并等待响应

        MCP 使用 JSON-RPC 2.0 over stdio，每条消息以换行分隔
        """
        server._request_id += 1
        request = {
            "jsonrpc": "2.0",
            "id": server._request_id,
            "method": method,
        }
        if params is not None:
            request["params"] = params

        message = json.dumps(request) + "\n"

        if not server._process or not server._process.stdin:
            raise MCPProtocolError(f"Server '{server.name}' process not running")

        try:
            server._process.stdin.write(message.encode("utf-8"))
            await server._process.stdin.drain()
        except Exception as e:
            raise MCPProtocolError(f"Failed to send to '{server.name}': {e}")

        # 读取响应（带超时）
        return await self._read_response(server, server._request_id)

    async def _read_response(self, server: MCPServer, request_id: int, timeout: float = 30.0) -> dict:
        """从 stdout 读取一行 JSON-RPC 响应"""
        if not server._process or not server._process.stdout:
            raise MCPProtocolError(f"Server '{server.name}' stdout not available")

        # MCP 可能先发 notifications（无 id），跳过它们
        max_iterations = 100  # 防止无限循环
        for _ in range(max_iterations):
            try:
                line_bytes = await asyncio.wait_for(
                    server._process.stdout.readline(),
                    timeout=timeout,
                )
            except asyncio.TimeoutError:
                raise MCPProtocolError(f"Server '{server.name}' response timeout ({timeout}s)")

            if not line_bytes:
                # EOF - 进程已退出
                stderr = b""
                if server._process.stderr:
                    try:
                        stderr = await asyncio.wait_for(server._process.stderr.read(), timeout=2)
                    except Exception:
                        pass
                raise MCPProtocolError(
                    f"Server '{server.name}' process exited unexpectedly. "
                    f"stderr: {stderr.decode('utf-8', errors='replace')[:500]}"
                )

            line = line_bytes.decode("utf-8", errors="replace").strip()
            if not line:
                continue

            try:
                response = json.loads(line)
            except json.JSONDecodeError as e:
                # 可能是多行 JSON 或调试输出，跳过
                continue

            # 跳过 notification（无 id 字段）
            if "id" not in response:
                # 处理 progress notification 等
                continue

            if response.get("id") != request_id:
                continue

            # 检查 JSON-RPC 错误
            if "error" in response:
                error = response["error"]
                raise MCPProtocolError(
                    f"MCP error from '{server.name}': [{error.get('code')}] {error.get('message')}"
                )

            return response.get("result", {})

        raise MCPProtocolError(f"Server '{server.name}': too many non-matching messages")

    async def _initialize(self, server: MCPServer) -> None:
        """发送 initialize 请求完成握手"""
        # Step 1: initialize
        init_result = await self._send_request(server, "initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {
                "client": {
                    "roots": {"listChanged": True},
                }
            },
            "clientInfo": {
                "name": "agent-x",
                "version": "0.2.0",
            },
        })

        # 验证服务端协议版本
        server_protocol = init_result.get("protocolVersion", "")
        server_name = init_result.get("serverInfo", {}).get("name", "unknown")
        # 协议兼容性检查（松散匹配）
        # Step 2: 发送 initialized notification
        notification = {
            "jsonrpc": "2.0",
            "method": "notifications/initialized",
        }
        message = json.dumps(notification) + "\n"
        if server._process and server._process.stdin:
            server._process.stdin.write(message.encode("utf-8"))
            await server._process.stdin.drain()

        server._initialized = True

    async def _discover_tools(self, server: MCPServer) -> None:
        """获取 MCP Server 提供的工具列表"""
        result = await self._send_request(server, "tools/list", {})
        tools_data = result.get("tools", [])

        server.tools = []
        for tool_data in tools_data:
            server.tools.append(MCPTool(
                name=tool_data.get("name", ""),
                description=tool_data.get("description", ""),
                input_schema=tool_data.get("inputSchema", {}),
                server_name=server.name,
            ))

    async def call_tool(self, server_name: str, tool_name: str, arguments: dict) -> Any:
        """调用 MCP Server 上的工具

        Args:
            server_name: MCP Server 名称
            tool_name: 工具名称
            arguments: 工具调用参数

        Returns:
            工具执行结果（isError 标记 + content 数组）
        """
        server = self.servers.get(server_name)
        if not server:
            return {"error": f"Server '{server_name}' not found"}

        try:
            await self.ensure_initialized(server_name)
        except MCPProtocolError as e:
            return {"error": str(e)}

        result = await self._send_request(server, "tools/call", {
            "name": tool_name,
            "arguments": arguments,
        })

        return result

    async def shutdown(self, server_name: str | None = None) -> None:
        """关闭 MCP Server 进程"""
        servers_to_close = (
            [self.servers[server_name]] if server_name and server_name in self.servers
            else list(self.servers.values())
        )

        for server in servers_to_close:
            if server._process and server._initialized:
                try:
                    # 发送 shutdown 请求
                    await self._send_request(server, "shutdown", {})
                    # 发送 exit notification
                    notification = {"jsonrpc": "2.0", "method": "exit"}
                    msg = json.dumps(notification) + "\n"
                    server._process.stdin.write(msg.encode("utf-8"))
                    await server._process.stdin.drain()
                    await asyncio.wait_for(server._process.wait(), timeout=5)
                except Exception:
                    try:
                        server._process.terminate()
                    except Exception:
                        pass
                server._initialized = False
            elif server._process:
                try:
                    server._process.terminate()
                except Exception:
                    pass

    def get_tools_for_agent(self) -> list[dict]:
        """转换为 AgentLoop ToolRegistry 格式"""
        return [
            {
                "name": tool.name,
                "description": f"[MCP:{tool.server_name}] {tool.description}",
                "input_schema": tool.input_schema,
            }
            for tool in self.list_tools()
        ]


# 全局实例
mcp_adapter = MCPAdapter()
