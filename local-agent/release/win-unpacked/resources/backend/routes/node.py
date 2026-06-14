"""Node.js 执行路由"""
from fastapi import APIRouter
from pydantic import BaseModel
from logger import logger

router = APIRouter(prefix="/api/node", tags=["node"])

class ExecuteRequest(BaseModel):
    code: str
    timeout: int = 30

@router.post("/execute")
async def execute(body: ExecuteRequest):
    from services.node_service import execute_node
    return await execute_node(code=body.code, timeout=body.timeout)

@router.get("/version")
async def version():
    from services.node_service import node_version
    return node_version()
