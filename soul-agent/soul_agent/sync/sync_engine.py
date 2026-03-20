"""Pull from Core, push local changes, status."""
import uuid
from pathlib import Path

from soul_agent.adapter import get_adapter
from soul_agent.adapter.base import SYNC_FIELDS
from soul_agent.client.api_client import CoreClient
from soul_agent.cache.local_cache import LocalCache


def _text_value(data: dict | None, field_name: str) -> str:
    if not isinstance(data, dict):
        return ""
    value = data.get(field_name)
    return value if isinstance(value, str) else ""


def _fields_to_refresh(adapter, target_path: Path, cached: dict | None, remote_soul: dict) -> list[str]:
    local_soul = adapter.import_soul(target_path)
    fields_to_write: list[str] = []

    for field_name in SYNC_FIELDS:
        remote_value = _text_value(remote_soul, field_name)
        local_value = _text_value(local_soul, field_name)
        file_exists = adapter.file_path_for_field(field_name, target_path).exists()

        if not cached:
            if not file_exists and remote_value:
                fields_to_write.append(field_name)
            continue

        cached_value = _text_value(cached, field_name)
        remote_changed = remote_value != cached_value
        local_changed = local_value != cached_value or (not file_exists and cached_value != "")

        if not remote_changed:
            if not file_exists and remote_value:
                fields_to_write.append(field_name)
            continue

        if not file_exists:
            if remote_value or cached_value:
                fields_to_write.append(field_name)
            continue

        if local_changed:
            continue

        fields_to_write.append(field_name)

    return fields_to_write


def pull_soul(
    client: CoreClient,
    cache: LocalCache,
    soul_id: uuid.UUID,
    adapter_name: str,
    target_path: Path,
) -> dict:
    """Fetch soul from Core and merge it into target_path without clobbering local edits."""
    adapter = get_adapter(adapter_name)
    target_path = target_path.expanduser().resolve()
    target_path.mkdir(parents=True, exist_ok=True)
    cached = cache.get_soul(soul_id)
    local_version = cached["version"] if cached else 0
    st = client.sync_status(soul_id, local_version)
    if st.get("has_update") or not cached:
        data = client.sync_pull(soul_id, from_version=local_version)
    else:
        data = client.get_soul(soul_id)
    soul = {
        "id": data.get("id") or soul_id,
        "name": data.get("name", ""),
        "version": data.get("version", 0),
        "soul": data.get("soul", ""),
        "identity": data.get("identity", ""),
        "user": data.get("user", ""),
        "agents": data.get("agents", ""),
        "bootstrap": data.get("bootstrap", ""),
        "tools": data.get("tools", ""),
        "heartbeat": data.get("heartbeat", ""),
        "memory": data.get("memory", ""),
    }
    sid = soul["id"]
    if isinstance(sid, uuid.UUID):
        sid = str(sid)
    fields_to_write = _fields_to_refresh(adapter, target_path, cached, soul)
    if fields_to_write:
        adapter.export_soul_fields(soul, target_path, fields_to_write)
    cache.set_soul(
        uuid.UUID(sid) if isinstance(sid, str) else soul_id,
        soul["version"],
        soul["name"],
        soul=soul["soul"],
        identity=soul["identity"],
        user=soul["user"],
        agents=soul["agents"],
        bootstrap=soul["bootstrap"],
        tools=soul["tools"],
        heartbeat=soul["heartbeat"],
        memory=soul["memory"],
    )
    cache.bind_soul_path(soul_id, str(target_path), adapter_name)
    return soul


def push_soul(
    client: CoreClient,
    cache: LocalCache,
    soul_id: uuid.UUID,
    adapter_name: str,
    local_path: Path,
    change_summary: str = "",
) -> dict:
    """Read local path via adapter, diff with cache, POST sync/push if changes."""
    adapter = get_adapter(adapter_name)
    local_path = local_path.expanduser().resolve()
    cached = cache.get_soul(soul_id)
    if not cached:
        raise ValueError(f"Soul {soul_id} not in cache; pull first")
    local_soul = adapter.import_soul(local_path)
    local_soul["id"] = soul_id
    local_soul["version"] = cached["version"]
    diff = adapter.diff(cached, local_path)
    if not diff.has_changes():
        return {"soul_id": str(soul_id), "new_version": cached["version"], "status": "ok"}
    diff.change_summary = change_summary or "soul-agent push"
    payload = diff.to_push_payload(str(soul_id), cached["version"])
    result = client.sync_push(payload)
    new_version = result.get("new_version", cached["version"])
    cache.set_soul(
        soul_id,
        new_version,
        local_soul.get("name", ""),
        soul=local_soul.get("soul", ""),
        identity=local_soul.get("identity", ""),
        user=local_soul.get("user", ""),
        agents=local_soul.get("agents", ""),
        bootstrap=local_soul.get("bootstrap", ""),
        tools=local_soul.get("tools", ""),
        heartbeat=local_soul.get("heartbeat", ""),
        memory=local_soul.get("memory", ""),
    )
    return result


def sync_status_list(
    client: CoreClient,
    cache: LocalCache,
) -> list[dict]:
    """Return list of {soul_id, local_path, adapter, cached_version, has_update}."""
    out = []
    for soul_id_str, local_path, adapter_name in cache.list_bindings():
        soul_id = uuid.UUID(soul_id_str)
        cached = cache.get_soul(soul_id)
        local_version = cached["version"] if cached else 0
        try:
            st = client.sync_status(soul_id, local_version)
            out.append({
                "soul_id": soul_id_str,
                "local_path": local_path,
                "adapter": adapter_name,
                "cached_version": local_version,
                "remote_version": st.get("version", 0),
                "has_update": st.get("has_update", False),
            })
        except Exception:
            out.append({
                "soul_id": soul_id_str,
                "local_path": local_path,
                "adapter": adapter_name,
                "cached_version": local_version,
                "remote_version": None,
                "has_update": None,
            })
    return out
