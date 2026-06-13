"""MCP 协议 API 路由"""
from fastapi import APIRouter
from services.mcp_adapter import mcp_adapter, MCPServer
from schemas import MCPServerRegister

router = APIRouter(prefix="/api/mcp", tags=["mcp"])

@router.get("/servers")
async def list_mcp_servers():
    return {"servers": mcp_adapter.list_servers()}

@router.get("/tools")
async def list_mcp_tools():
    return {"tools": mcp_adapter.get_tools_for_agent()}

@router.post("/servers")
async def register_mcp_server(body: MCPServerRegister):
    server = MCPServer(
        name=body.name,
        command=body.command,
        args=body.args,
        env=body.env,
        enabled=body.enabled,
    )
    mcp_adapter.register_server(server)
    return {"status": "ok"}

@router.delete("/servers/{name}")
async def unregister_mcp_server(name: str):
    mcp_adapter.unregister_server(name)
    return {"status": "ok"}
