from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import require_admin_user
from app.db.database import get_db
from app.schemas.runtime_health import DatabaseRuntimeHealthResponse
from app.services import db_guard_service as db_guard_svc

router = APIRouter(prefix="/runtime-health", tags=["runtime-health"])


@router.get("/database", response_model=DatabaseRuntimeHealthResponse)
async def get_database_runtime_health(
    db: AsyncSession = Depends(get_db),
    _current_user=Depends(require_admin_user("monitor:read")),
):
    return await db_guard_svc.collect_runtime_health_snapshot(db)
