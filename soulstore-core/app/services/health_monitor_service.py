"""模型供应商健康监控服务 —— 定时探测 + 历史记录。"""
from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.model_health import ModelProviderHealthLog
from app.models.model_provider import ModelProvider
from app.services.llm_adapter import llm_adapter
from app.utils.crypto import decrypt_credential

logger = logging.getLogger(__name__)


async def probe_provider(db: AsyncSession, provider: ModelProvider) -> ModelProviderHealthLog:
    """对单个供应商执行连通性探测，写入 health_log，更新 provider 状态。"""
    api_key = decrypt_credential(provider.api_key_encrypted) if provider.api_key_encrypted else ""
    result = await llm_adapter.test_connection(provider.api_type, provider.base_url, api_key)

    log = ModelProviderHealthLog(
        provider_id=provider.id,
        success=result.success,
        latency_ms=result.latency_ms,
        error=str(result.error) if result.error else None,
    )
    db.add(log)

    provider.last_check_at = datetime.now(timezone.utc)
    provider.last_check_ok = result.success
    await db.flush()
    return log


async def probe_all_enabled(db: AsyncSession) -> dict:
    """探测所有启用供应商（且已配置 API Key 的）。返回统计信息。"""
    result = await db.execute(
        select(ModelProvider).where(
            ModelProvider.enabled.is_(True),
            ModelProvider.api_key_encrypted.isnot(None),
        )
    )
    providers = list(result.scalars().all())
    ok = 0
    fail = 0
    for p in providers:
        try:
            log = await probe_provider(db, p)
            if log.success:
                ok += 1
            else:
                fail += 1
        except Exception as e:
            logger.warning(f"[health] probe failed for {p.name}: {e}")
            fail += 1
    await db.commit()
    return {"probed": len(providers), "ok": ok, "fail": fail}


async def get_provider_health_logs(
    db: AsyncSession,
    provider_id: uuid.UUID,
    limit: int = 20,
) -> list[ModelProviderHealthLog]:
    result = await db.execute(
        select(ModelProviderHealthLog)
        .where(ModelProviderHealthLog.provider_id == provider_id)
        .order_by(ModelProviderHealthLog.checked_at.desc())
        .limit(limit)
    )
    return list(result.scalars().all())
