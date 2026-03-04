"""会话-用户映射注册表（进程内内存缓存）。

Chat API 在用户发送消息时，将 (instance_id, session_key) → user_id 写入本注册表。
Bridge 事件处理器收到 AI 回复时，通过此表查询对应用户 ID，以便将 Token 用量
归属到正确的用户。

容量上限 _MAX_SIZE 条（超出时 LRU 式淘汰旧记录），足够支撑几万条并发会话。
"""
from __future__ import annotations

import uuid
from collections import OrderedDict
from typing import Optional

_MAX_SIZE = 20_000

# OrderedDict 保持插入顺序，方便 LRU 淘汰
_registry: OrderedDict[str, uuid.UUID] = OrderedDict()


def _make_key(instance_id: str, session_key: str) -> str:
    return f"{instance_id}:{session_key}"


def register(instance_id: str, session_key: str, user_id: uuid.UUID) -> None:
    """在用户发送消息时注册 session → user_id 映射。"""
    key = _make_key(instance_id, session_key)
    if key in _registry:
        # 已存在则刷新到末尾（最近使用）
        _registry.move_to_end(key)
        return
    _registry[key] = user_id
    if len(_registry) > _MAX_SIZE:
        # 淘汰最久未使用的条目
        _registry.popitem(last=False)


def get_user_id(instance_id: str, session_key: str) -> Optional[uuid.UUID]:
    """查询 session 对应的用户 ID，不存在时返回 None。"""
    key = _make_key(instance_id, session_key)
    user_id = _registry.get(key)
    if user_id is not None:
        _registry.move_to_end(key)
    return user_id
