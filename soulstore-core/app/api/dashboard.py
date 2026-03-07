"""Dashboard 统计数据 API"""
import uuid
from datetime import datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.access import org_scope, owner_scope
from app.auth.deps import get_current_user
from app.db.database import get_db
from app.models.chat import ChatSession
from app.models.chat import ChatMessage
from app.models.deploy_log import DeployLog
from app.models.ecs import EcsInstance
from app.models.openclaw_instance import OpenClawInstance
from app.models.soul import Soul
from app.models.soul_sync_event import SoulSyncEvent
from app.models.user import User

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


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
        - recent_activities: 最近活动列表
    """
    
    scoped_org_id = org_scope(current_user)
    scoped_owner_id = owner_scope(current_user)

    souls_query = select(func.count(Soul.id))
    if scoped_org_id is not None:
        souls_query = souls_query.where(Soul.org_id == scoped_org_id)
    if scoped_owner_id is not None:
        souls_query = souls_query.where(Soul.owner_id == scoped_owner_id)
    souls_count_result = await db.execute(souls_query)
    souls_count = souls_count_result.scalar() or 0
    
    instances_query = select(func.count(OpenClawInstance.id))
    if scoped_org_id is not None:
        instances_query = instances_query.where(OpenClawInstance.org_id == scoped_org_id)
    if scoped_owner_id is not None:
        instances_query = instances_query.where(OpenClawInstance.owner_id == scoped_owner_id)
    instances_count_result = await db.execute(instances_query)
    instances_count = instances_count_result.scalar() or 0
    
    online_query = select(func.count(OpenClawInstance.id)).where(
        OpenClawInstance.bridge_connected.is_(True)
    )
    if scoped_org_id is not None:
        online_query = online_query.where(OpenClawInstance.org_id == scoped_org_id)
    if scoped_owner_id is not None:
        online_query = online_query.where(OpenClawInstance.owner_id == scoped_owner_id)
    online_count_result = await db.execute(online_query)
    instances_online = online_count_result.scalar() or 0
    
    ecs_query = select(func.count(EcsInstance.id))
    if scoped_org_id is not None:
        ecs_query = ecs_query.where(EcsInstance.org_id == scoped_org_id)
    if scoped_owner_id is not None:
        ecs_query = ecs_query.where(EcsInstance.owner_id == scoped_owner_id)
    ecs_count_result = await db.execute(ecs_query)
    ecs_count = ecs_count_result.scalar() or 0
    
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
            "created_at": deploy.started_at.isoformat() if deploy.started_at else datetime.now().isoformat(),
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
            "created_at": sync.created_at.isoformat() if sync.created_at else datetime.now().isoformat(),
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
            "created_at": chat.created_at.isoformat() if chat.created_at else datetime.now().isoformat(),
        })
    
    # 按时间排序
    activities.sort(key=lambda x: x["created_at"], reverse=True)
    
    return {
        "souls_count": souls_count,
        "instances_count": instances_count,
        "instances_online": instances_online,
        "ecs_count": ecs_count,
        "recent_activities": activities[:10],
    }
