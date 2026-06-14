"""pip 依赖管理路由"""
from fastapi import APIRouter
from pydantic import BaseModel
from logger import logger

router = APIRouter(prefix="/api/pip", tags=["pip"])

class InstallRequest(BaseModel):
    packages: list[str]
    upgrade: bool = False

class CheckRequest(BaseModel):
    package: str

@router.post("/install")
async def install(body: InstallRequest):
    from services.pip_service import pip_install
    return await pip_install(packages=body.packages, upgrade=body.upgrade)

@router.get("/list")
async def list_packages():
    from services.pip_service import pip_list
    return {"packages": await pip_list()}

@router.post("/check")
async def check(body: CheckRequest):
    from services.pip_service import pip_check
    return await pip_check(package=body.package)
