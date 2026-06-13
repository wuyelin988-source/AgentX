"""Node.js 执行路由"""
from fastapi import APIRouter
from schemas import NodeExecuteRequest

router = APIRouter(prefix="/api/node", tags=["node"])

@router.post("/execute")
async def execute(body: NodeExecuteRequest):
    from services.node_service import execute_node
    return await execute_node(code=body.code, timeout=body.timeout)

@router.get("/version")
async def version():
    from services.node_service import node_version
    return node_version()
