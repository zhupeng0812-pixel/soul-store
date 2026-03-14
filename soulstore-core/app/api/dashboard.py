"""Dashboard 统计数据 API"""
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.access import org_scope, owner_scope
from app.auth.deps import get_current_user
from app.db.database import get_db
from app.models.chat import ChatMessage, ChatSession
from app.models.deploy_log import DeployLog
from app.models.ecs import EcsInstance
from app.models.openclaw_instance import OpenClawInstance
from app.models.soul import Soul
from app.models.soul_sync_event import SoulSyncEvent
from app.models.user import User

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

HEALTHY_ECS_STATUSES = {"running", "online", "active", "available", "ok"}
BRIDGE_REQUIRED_STATUSES = {"online", "deployed", "connecting"}


def _serialize_dt(value: datetime | None) -> str:
    return (value or datetime.now(timezone.utc)).isoformat()


def _normalize_status(value: str | None) -> str:
    normalized = (value or "unknown").strip().lower()
    return normalized or "unknown"


def _is_healthy_ecs_status(value: str | None) -> bool:
    return _normalize_status(value) in HEALTHY_ECS_STATUSES


def _instance_attention_reason(instance: OpenClawInstance) -> str | None:
    status = _normalize_status(instance.deploy_status)
    if status == "failed":
        return "最近部署失败"
    if not instance.bridge_connected and status in BRIDGE_REQUIRED_STATUSES:
        return "Bridge 离线"
    if status == "needs_redeploy":
        return "配置变更待重部署"
    if status == "stopped":
        return "实例已停止"
    return None


def _instance_attention_priority(instance: OpenClawInstance) -> int:
    status = _normalize_status(instance.deploy_status)
    if status == "failed":
        return 0
    if not instance.bridge_connected and status in BRIDGE_REQUIRED_STATUSES:
        return 1
    if status == "needs_redeploy":
        return 2
    if status == "stopped":
        return 3
    return 9


def _breakdown(counter: Counter[str]) -> list[dict[str, Any]]:
    return [
        {"status": status, "count": count}
        for status, count in sorted(counter.items(), key=lambda item: (-item[1], item[0]))
    ]


@router.get("/stats")
async def get_dashboard_stats(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """获取 Dashboard 统计数据。

    返回:
        - souls_count: 灵魂总数
        - instances_count: 实例总数
        - instances_online: 在线实例数
        - ecs_count: ECS 数量
        - status_summary: 首屏关注的健康度/风险摘要
        - deploy_status_breakdown: 实例部署状态分布
        - ecs_status_breakdown: ECS 状态分布
        - model_breakdown: 模型分布
        - attention_instances: 待处理实例列表
        - ecs_overview: 重点宿主机列表
        - recent_activity_summary: 最近 24 小时活动摘要
        - recent_activities: 最近活动列表
    """
    scoped_org_id = org_scope(current_user)
    scoped_owner_id = owner_scope(current_user)
    now = datetime.now(timezone.utc)
    recent_window_start = now - timedelta(hours=24)

    souls_query = select(func.count(Soul.id))
    if scoped_org_id is not None:
        souls_query = souls_query.where(Soul.org_id == scoped_org_id)
    if scoped_owner_id is not None:
        souls_query = souls_query.where(Soul.owner_id == scoped_owner_id)
    souls_count_result = await db.execute(souls_query)
    souls_count = souls_count_result.scalar() or 0

    instances_query = select(OpenClawInstance)
    if scoped_org_id is not None:
        instances_query = instances_query.where(OpenClawInstance.org_id == scoped_org_id)
    if scoped_owner_id is not None:
        instances_query = instances_query.where(OpenClawInstance.owner_id == scoped_owner_id)
    instances_result = await db.execute(instances_query)
    instances = instances_result.scalars().all()
    instances_count = len(instances)
    instances_online = sum(1 for instance in instances if instance.bridge_connected)

    ecs_query = select(EcsInstance)
    if scoped_org_id is not None:
        ecs_query = ecs_query.where(EcsInstance.org_id == scoped_org_id)
    if scoped_owner_id is not None:
        ecs_query = ecs_query.where(EcsInstance.owner_id == scoped_owner_id)
    ecs_result = await db.execute(ecs_query)
    ecs_list = ecs_result.scalars().all()
    ecs_count = len(ecs_list)

    deploy_status_counter = Counter(_normalize_status(instance.deploy_status) for instance in instances)
    ecs_status_counter = Counter(_normalize_status(ecs.status) for ecs in ecs_list)
    model_counter = Counter(
        instance.model_name or instance.model_provider
        for instance in instances
        if (instance.model_name or instance.model_provider)
    )

    offline_instances = sum(
        1
        for instance in instances
        if not instance.bridge_connected
        and _normalize_status(instance.deploy_status) in BRIDGE_REQUIRED_STATUSES
    )

    attention_entries: list[tuple[int, float, dict[str, Any]]] = []
    for instance in instances:
        reason = _instance_attention_reason(instance)
        if not reason:
            continue
        updated_at = instance.updated_at or instance.created_at or now
        attention_entries.append((
            _instance_attention_priority(instance),
            -updated_at.timestamp(),
            {
                "id": str(instance.id),
                "name": instance.name,
                "reason": reason,
                "deploy_status": _normalize_status(instance.deploy_status),
                "bridge_connected": instance.bridge_connected,
                "model_name": instance.model_name,
                "updated_at": _serialize_dt(updated_at),
            },
        ))
    attention_entries.sort(key=lambda item: (item[0], item[1]))
    attention_instances = [item[2] for item in attention_entries[:6]]

    instance_count_by_ecs = Counter(str(instance.ecs_id) for instance in instances if instance.ecs_id)
    ecs_overview_entries: list[tuple[int, int, float, dict[str, Any]]] = []
    for ecs in ecs_list:
        updated_at = ecs.updated_at or ecs.created_at or now
        instance_count = instance_count_by_ecs.get(str(ecs.id), 0)
        ecs_overview_entries.append((
            0 if not _is_healthy_ecs_status(ecs.status) else 1,
            -instance_count,
            -updated_at.timestamp(),
            {
                "id": str(ecs.id),
                "name": ecs.name,
                "status": _normalize_status(ecs.status),
                "provider": ecs.provider,
                "region": ecs.region,
                "instance_count": instance_count,
                "updated_at": _serialize_dt(updated_at),
            },
        ))
    ecs_overview_entries.sort(key=lambda item: (item[0], item[1], item[2], item[3]["name"]))
    ecs_overview = [item[3] for item in ecs_overview_entries[:5]]

    deploy_count_query = (
        select(func.count(DeployLog.id))
        .join(OpenClawInstance, DeployLog.instance_id == OpenClawInstance.id)
        .where(DeployLog.started_at >= recent_window_start)
    )
    if scoped_org_id is not None:
        deploy_count_query = deploy_count_query.where(OpenClawInstance.org_id == scoped_org_id)
    if scoped_owner_id is not None:
        deploy_count_query = deploy_count_query.where(OpenClawInstance.owner_id == scoped_owner_id)
    deploy_count_result = await db.execute(deploy_count_query)
    deploy_count_24h = deploy_count_result.scalar() or 0

    sync_count_query = (
        select(func.count(SoulSyncEvent.id))
        .join(Soul, SoulSyncEvent.soul_id == Soul.id)
        .where(SoulSyncEvent.created_at >= recent_window_start)
    )
    if scoped_org_id is not None:
        sync_count_query = sync_count_query.where(Soul.org_id == scoped_org_id)
    if scoped_owner_id is not None:
        sync_count_query = sync_count_query.where(Soul.owner_id == scoped_owner_id)
    sync_count_result = await db.execute(sync_count_query)
    sync_count_24h = sync_count_result.scalar() or 0

    chat_count_query = (
        select(func.count(ChatMessage.id))
        .join(OpenClawInstance, ChatMessage.instance_id == OpenClawInstance.id)
        .where(
            ChatMessage.role == "user",
            ChatMessage.created_at >= recent_window_start,
        )
    )
    if scoped_org_id is not None:
        chat_count_query = chat_count_query.where(OpenClawInstance.org_id == scoped_org_id)
    if scoped_owner_id is not None:
        chat_count_query = (
            chat_count_query.join(
                ChatSession,
                (ChatSession.instance_id == ChatMessage.instance_id)
                & (ChatSession.session_key == ChatMessage.session_key),
            )
            .where(ChatSession.owner_id == scoped_owner_id)
        )
    chat_count_result = await db.execute(chat_count_query)
    chat_count_24h = chat_count_result.scalar() or 0

    # 最近活动列表（合并各种操作记录）
    activities: list[dict[str, Any]] = []

    # 最近部署记录
    deploy_query = (
        select(DeployLog, OpenClawInstance.name.label("instance_name"))
        .join(OpenClawInstance, DeployLog.instance_id == OpenClawInstance.id)
        .order_by(DeployLog.started_at.desc())
        .limit(5)
    )
    if scoped_org_id is not None:
        deploy_query = deploy_query.where(OpenClawInstance.org_id == scoped_org_id)
    if scoped_owner_id is not None:
        deploy_query = deploy_query.where(OpenClawInstance.owner_id == scoped_owner_id)
    deploy_result = await db.execute(deploy_query)
    for row in deploy_result.all():
        deploy, instance_name = row
        activities.append({
            "id": str(deploy.id),
            "type": "deploy",
            "title": f"{instance_name or '实例'} - {deploy.action}",
            "description": f"状态: {deploy.status}",
            "created_at": _serialize_dt(deploy.started_at),
        })

    # 最近同步记录
    sync_query = (
        select(SoulSyncEvent, Soul.name.label("soul_name"))
        .join(Soul, SoulSyncEvent.soul_id == Soul.id)
        .order_by(SoulSyncEvent.created_at.desc())
        .limit(5)
    )
    if scoped_org_id is not None:
        sync_query = sync_query.where(Soul.org_id == scoped_org_id)
    if scoped_owner_id is not None:
        sync_query = sync_query.where(Soul.owner_id == scoped_owner_id)
    sync_result = await db.execute(sync_query)
    for row in sync_result.all():
        sync, soul_name = row
        activities.append({
            "id": str(sync.id),
            "type": "sync",
            "title": f"{soul_name or '灵魂'} - {sync.direction}",
            "description": f"字段: {sync.field or '全部'}" if sync.field else None,
            "created_at": _serialize_dt(sync.created_at),
        })

    # 最近聊天记录（按 session 分组，取最后一条）
    chat_query = (
        select(
            ChatMessage,
            OpenClawInstance.name.label("instance_name"),
        )
        .join(OpenClawInstance, ChatMessage.instance_id == OpenClawInstance.id)
        .where(ChatMessage.role == "user")
        .order_by(ChatMessage.created_at.desc())
        .limit(5)
    )
    if scoped_org_id is not None:
        chat_query = chat_query.where(OpenClawInstance.org_id == scoped_org_id)
    if scoped_owner_id is not None:
        chat_query = (
            chat_query.join(
                ChatSession,
                (ChatSession.instance_id == ChatMessage.instance_id)
                & (ChatSession.session_key == ChatMessage.session_key),
            )
            .where(ChatSession.owner_id == scoped_owner_id)
        )
    chat_result = await db.execute(chat_query)
    for row in chat_result.all():
        chat, instance_name = row
        activities.append({
            "id": str(chat.id),
            "type": "chat",
            "title": f"{instance_name or '实例'} - 新消息",
            "description": chat.content[:50] + "..." if chat.content and len(chat.content) > 50 else chat.content,
            "created_at": _serialize_dt(chat.created_at),
        })

    # 按时间排序
    activities.sort(key=lambda x: x["created_at"], reverse=True)

    return {
        "souls_count": souls_count,
        "instances_count": instances_count,
        "instances_online": instances_online,
        "ecs_count": ecs_count,
        "status_summary": {
            "online_rate": round((instances_online / instances_count) * 100, 1) if instances_count else 0,
            "healthy_instances": instances_online,
            "attention_instances": len(attention_entries),
            "failed_instances": deploy_status_counter.get("failed", 0),
            "offline_instances": offline_instances,
            "redeploy_required": deploy_status_counter.get("needs_redeploy", 0),
            "stopped_instances": deploy_status_counter.get("stopped", 0),
            "deploying_instances": sum(
                deploy_status_counter.get(status, 0)
                for status in ("configuring", "deploying", "connecting")
            ),
            "active_models": len(model_counter),
            "ecs_abnormal": sum(1 for ecs in ecs_list if not _is_healthy_ecs_status(ecs.status)),
            "ecs_running": sum(1 for ecs in ecs_list if _is_healthy_ecs_status(ecs.status)),
        },
        "deploy_status_breakdown": _breakdown(deploy_status_counter),
        "ecs_status_breakdown": _breakdown(ecs_status_counter),
        "model_breakdown": [
            {"name": name, "count": count}
            for name, count in sorted(model_counter.items(), key=lambda item: (-item[1], item[0]))[:6]
        ],
        "attention_instances": attention_instances,
        "ecs_overview": ecs_overview,
        "recent_activity_summary": {
            "deploy_count_24h": deploy_count_24h,
            "sync_count_24h": sync_count_24h,
            "chat_count_24h": chat_count_24h,
        },
        "recent_activities": activities[:10],
    }
