"""
Token 用量统计 API (F7-15)
提供按用户/实例维度的 Token 消耗汇总与明细查询。
"""
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user
from app.db.database import get_db
from app.models.token_usage import TokenUsage
from app.models.user import User

router = APIRouter(prefix="/token-usage", tags=["token-usage"])


def _is_admin(user: User) -> bool:
    return getattr(user, "is_superadmin", False) or (
        user.role in ("admin", "superadmin") if hasattr(user, "role") else False
    )


class TokenUsageRecord(BaseModel):
    id: uuid.UUID
    instance_id: Optional[uuid.UUID] = None
    user_id: Optional[uuid.UUID] = None
    session_key: Optional[str] = None
    model: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenUsageSummary(BaseModel):
    total_prompt_tokens: int
    total_completion_tokens: int
    total_tokens: int
    call_count: int
    model_breakdown: dict[str, int]
    daily_usage: list[dict]
    period_start: datetime
    period_end: datetime


class TokenUsageByInstance(BaseModel):
    instance_id: uuid.UUID
    total_tokens: int
    call_count: int


async def record_token_usage(
    db: AsyncSession,
    *,
    instance_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
    session_key: str | None = None,
    model: str = "unknown",
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
) -> TokenUsage:
    """内部调用：写入一条 Token 用量记录。"""
    record = TokenUsage(
        instance_id=instance_id,
        user_id=user_id,
        session_key=session_key,
        model=model,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=prompt_tokens + completion_tokens,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return record


@router.get("/my", response_model=list[TokenUsageRecord])
async def list_my_usage(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """返回当前用户的 Token 用量明细（最近 N 条）。"""
    result = await db.execute(
        select(TokenUsage)
        .where(TokenUsage.user_id == current_user.id)
        .order_by(TokenUsage.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return result.scalars().all()


@router.get("/summary", response_model=TokenUsageSummary)
async def get_summary(
    days: int = Query(7, ge=1, le=90, description="统计最近 N 天"),
    instance_id: Optional[uuid.UUID] = Query(None, description="按实例过滤"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """返回 Token 用量汇总（支持按实例过滤，admin 可查所有用户）。"""
    now = datetime.now(timezone.utc)
    period_start = now - timedelta(days=days)

    base_q = select(TokenUsage).where(TokenUsage.created_at >= period_start)

    # 非 admin 只能查自己的
    if not _is_admin(current_user):
        base_q = base_q.where(TokenUsage.user_id == current_user.id)

    if instance_id:
        base_q = base_q.where(TokenUsage.instance_id == instance_id)

    rows = (await db.execute(base_q)).scalars().all()

    total_prompt = sum(r.prompt_tokens for r in rows)
    total_completion = sum(r.completion_tokens for r in rows)
    total = sum(r.total_tokens for r in rows)

    # 按模型分组
    model_breakdown: dict[str, int] = {}
    for r in rows:
        model_breakdown[r.model] = model_breakdown.get(r.model, 0) + r.total_tokens

    # 按天统计
    daily: dict[str, int] = {}
    for r in rows:
        day_key = r.created_at.strftime("%Y-%m-%d")
        daily[day_key] = daily.get(day_key, 0) + r.total_tokens
    daily_usage = [{"date": k, "total_tokens": v} for k, v in sorted(daily.items())]

    return TokenUsageSummary(
        total_prompt_tokens=total_prompt,
        total_completion_tokens=total_completion,
        total_tokens=total,
        call_count=len(rows),
        model_breakdown=model_breakdown,
        daily_usage=daily_usage,
        period_start=period_start,
        period_end=now,
    )


@router.get("/by-instance", response_model=list[TokenUsageByInstance])
async def summary_by_instance(
    days: int = Query(7, ge=1, le=90),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """返回各实例的 Token 用量排行（admin 查所有，否则查自己）。"""
    now = datetime.now(timezone.utc)
    period_start = now - timedelta(days=days)

    q = (
        select(
            TokenUsage.instance_id,
            func.sum(TokenUsage.total_tokens).label("total_tokens"),
            func.count(TokenUsage.id).label("call_count"),
        )
        .where(
            TokenUsage.created_at >= period_start,
            TokenUsage.instance_id.is_not(None),
        )
        .group_by(TokenUsage.instance_id)
        .order_by(func.sum(TokenUsage.total_tokens).desc())
    )

    if not _is_admin(current_user):
        q = q.where(TokenUsage.user_id == current_user.id)

    rows = (await db.execute(q)).all()
    return [
        TokenUsageByInstance(
            instance_id=r.instance_id,
            total_tokens=r.total_tokens,
            call_count=r.call_count,
        )
        for r in rows
    ]


class TokenUsageByUser(BaseModel):
    user_id: Optional[uuid.UUID]
    total_tokens: int
    prompt_tokens: int
    completion_tokens: int
    call_count: int


@router.get("/by-user", response_model=list[TokenUsageByUser])
async def summary_by_user(
    days: int = Query(7, ge=1, le=90),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """管理员专属：按用户维度汇总 Token 用量排行。"""
    if not _is_admin(current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin only")

    now = datetime.now(timezone.utc)
    period_start = now - timedelta(days=days)

    q = (
        select(
            TokenUsage.user_id,
            func.sum(TokenUsage.total_tokens).label("total_tokens"),
            func.sum(TokenUsage.prompt_tokens).label("prompt_tokens"),
            func.sum(TokenUsage.completion_tokens).label("completion_tokens"),
            func.count(TokenUsage.id).label("call_count"),
        )
        .where(TokenUsage.created_at >= period_start)
        .group_by(TokenUsage.user_id)
        .order_by(func.sum(TokenUsage.total_tokens).desc())
    )

    rows = (await db.execute(q)).all()
    return [
        TokenUsageByUser(
            user_id=r.user_id,
            total_tokens=r.total_tokens,
            prompt_tokens=r.prompt_tokens,
            completion_tokens=r.completion_tokens,
            call_count=r.call_count,
        )
        for r in rows
    ]
