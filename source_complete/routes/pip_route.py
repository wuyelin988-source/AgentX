"""pip 依赖管理路由"""
from fastapi import APIRouter, HTTPException
from schemas import PipInstallRequest, PipCheckRequest
from logger import logger

router = APIRouter(prefix="/api/pip", tags=["pip"])

@router.post("/install")
async def install(body: PipInstallRequest):
    from services.pip_service import pip_install
    return await pip_install(packages=body.packages, upgrade=body.upgrade)

@router.get("/list")
async def list_packages():
    from services.pip_service import pip_list
    return {"packages": await pip_list()}

@router.post("/check")
async def check(body: PipCheckRequest):
    from services.pip_service import pip_check
    return await pip_check(package=body.package)
