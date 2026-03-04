"""模型供应商健康监控 API。"""
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.model import ProbeAllResult, ProviderHealthLog
from app.services import health_monitor_service as hm_svc
from app.services import model_provider_service as provider_svc

router = APIRouter(prefix="/model-providers", tags=["health-monitor"])


@router.post("/{provider_id}/probe", response_model=ProviderHealthLog)
async def probe_provider(
    provider_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """立即对指定供应商执行一次连通性探测。"""
    provider = await provider_svc.get_provider(db, provider_id)
    if not provider:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Provider not found")
    log = await hm_svc.probe_provider(db, provider)
    await db.commit()
    return log


@router.get("/{provider_id}/health-logs", response_model=list[ProviderHealthLog])
async def get_health_logs(
    provider_id: uuid.UUID,
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取供应商近期健康检测记录。"""
    provider = await provider_svc.get_provider(db, provider_id)
    if not provider:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Provider not found")
    return await hm_svc.get_provider_health_logs(db, provider_id, limit=limit)


@router.post("/probe-all", response_model=ProbeAllResult)
async def probe_all(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """对所有已启用且配置了 API Key 的供应商执行批量探测（admin only）。"""
    if current_user.type not in ("superadmin", "admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin only")
    return await hm_svc.probe_all_enabled(db)
