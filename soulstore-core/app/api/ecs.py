import time
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.access import org_scope, owner_scope
from app.auth.deps import get_current_user, require_permissions
from app.db.database import get_db
from app.models.user import User
from app.schemas.ecs import (
    EcsCreate,
    EcsListResponse,
    EcsResponse,
    EcsSshConfigResponse,
    EcsUpdate,
    SshExecRequest,
    SshExecResponse,
    SshTestResult,
)
from app.services import ecs_service as ecs_svc
from app.services import ssh_service as ssh_svc

# 简单内存缓存，避免高频 SSH 采集
_stats_cache: dict[str, tuple[dict, float]] = {}
_CACHE_TTL = 30  # 秒


class EcsResourceStats(BaseModel):
    ecs_id: uuid.UUID
    cpu_usage_percent: Optional[float] = None
    memory_total_mb: Optional[int] = None
    memory_used_mb: Optional[int] = None
    memory_usage_percent: Optional[float] = None
    disk_total_gb: Optional[float] = None
    disk_used_gb: Optional[float] = None
    disk_usage_percent: Optional[float] = None
    load_avg_1m: Optional[float] = None
    load_avg_5m: Optional[float] = None
    load_avg_15m: Optional[float] = None
    uptime_seconds: Optional[int] = None
    process_count: Optional[int] = None
    net_rx_mb: Optional[float] = None
    net_tx_mb: Optional[float] = None
    docker_running: Optional[int] = None
    collected_at: datetime
    from_cache: bool = False
    error: Optional[str] = None

router = APIRouter(prefix="/ecs", tags=["ecs"])


def _ecs_to_response(ecs) -> EcsResponse:
    return EcsResponse(
        id=ecs.id,
        name=ecs.name,
        description=ecs.description,
        provider=ecs.provider,
        region=ecs.region,
        instance_id=ecs.instance_id,
        instance_type=ecs.instance_type,
        image_id=ecs.image_id,
        network=ecs.network,
        hardware=ecs.hardware,
        ssh=EcsSshConfigResponse(
            host=ecs.ssh_host,
            port=ecs.ssh_port,
            username=ecs.ssh_username,
            auth_type=ecs.ssh_auth_type,
        ),
        status=ecs.status,
        shell_id=ecs.shell_id,
        org_id=ecs.org_id,
        owner_id=ecs.owner_id,
        tags=ecs.tags or [],
        created_at=ecs.created_at,
        updated_at=ecs.updated_at,
    )


def _ecs_to_list_response(ecs) -> EcsListResponse:
    return EcsListResponse(
        id=ecs.id,
        name=ecs.name,
        provider=ecs.provider,
        region=ecs.region,
        status=ecs.status,
        shell_id=ecs.shell_id,
        tags=ecs.tags or [],
        network=ecs.network,
        created_at=ecs.created_at,
        updated_at=ecs.updated_at,
    )


@router.post("", response_model=EcsResponse)
async def create_ecs(
    body: EcsCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("ecs:create")),
):
    ecs = await ecs_svc.create_ecs(
        db,
        body,
        owner_id=current_user.id,
        org_id=org_scope(current_user),
    )
    await db.commit()
    await db.refresh(ecs)
    return _ecs_to_response(ecs)


@router.get("", response_model=list[EcsListResponse])
async def list_ecs(
    limit: int = 20,
    offset: int = 0,
    status: str | None = None,
    tag: str | None = None,
    search: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("ecs:read")),
):
    scoped_org_id = org_scope(current_user)
    scoped_owner_id = owner_scope(current_user)
    ecs_list = await ecs_svc.list_ecs(
        db,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
        limit=min(limit, 100),
        offset=offset,
        status_filter=status,
        tag_filter=tag,
        search=search,
    )
    return [_ecs_to_list_response(e) for e in ecs_list]


@router.get("/{ecs_id}", response_model=EcsResponse)
async def get_ecs(
    ecs_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("ecs:read")),
):
    ecs = await ecs_svc.get_ecs(
        db,
        ecs_id,
        org_id=org_scope(current_user),
        owner_id=owner_scope(current_user),
    )
    if not ecs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ECS not found")
    return _ecs_to_response(ecs)


@router.put("/{ecs_id}", response_model=EcsResponse)
async def update_ecs(
    ecs_id: uuid.UUID,
    body: EcsUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("ecs:update")),
):
    ecs = await ecs_svc.get_ecs(
        db,
        ecs_id,
        org_id=org_scope(current_user),
        owner_id=owner_scope(current_user),
    )
    if not ecs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ECS not found")
    ecs = await ecs_svc.update_ecs(db, ecs, body)
    await db.commit()
    await db.refresh(ecs)
    return _ecs_to_response(ecs)


@router.delete("/{ecs_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_ecs(
    ecs_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("ecs:delete")),
):
    ecs = await ecs_svc.get_ecs(
        db,
        ecs_id,
        org_id=org_scope(current_user),
        owner_id=owner_scope(current_user),
    )
    if not ecs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ECS not found")
    await ecs_svc.delete_ecs(db, ecs)
    await db.commit()
    return None


@router.post("/{ecs_id}/ssh/test", response_model=SshTestResult)
async def ecs_ssh_test(
    ecs_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("ecs:read")),
):
    ecs = await ecs_svc.get_ecs(
        db,
        ecs_id,
        org_id=org_scope(current_user),
        owner_id=owner_scope(current_user),
    )
    if not ecs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ECS not found")
    return await ssh_svc.test_connection(db, ecs_id)


@router.post("/{ecs_id}/ssh/exec", response_model=SshExecResponse)
async def ecs_ssh_exec(
    ecs_id: uuid.UUID,
    body: SshExecRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("ecs:exec")),
):
    ecs = await ecs_svc.get_ecs(
        db,
        ecs_id,
        org_id=org_scope(current_user),
        owner_id=owner_scope(current_user),
    )
    if not ecs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ECS not found")
    return await ssh_svc.execute_command(
        db,
        ecs_id,
        command=body.command,
        timeout=body.timeout,
        working_directory=body.working_directory,
    )


@router.get("/{ecs_id}/stats", response_model=EcsResourceStats)
async def get_ecs_stats(
    ecs_id: uuid.UUID,
    force_refresh: bool = False,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("ecs:read")),
):
    """
    采集 ECS 宿主机资源监控数据（CPU/内存/磁盘/负载）。
    结果缓存 30s，可通过 force_refresh=true 强制刷新。
    """
    ecs = await ecs_svc.get_ecs(
        db,
        ecs_id,
        org_id=org_scope(current_user),
        owner_id=owner_scope(current_user),
    )
    if not ecs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ECS not found")

    cache_key = str(ecs_id)
    now_ts = time.monotonic()
    if not force_refresh and cache_key in _stats_cache:
        cached_data, cached_at = _stats_cache[cache_key]
        if now_ts - cached_at < _CACHE_TTL:
            return EcsResourceStats(**{**cached_data, "from_cache": True})

    stats = EcsResourceStats(
        ecs_id=ecs_id,
        collected_at=datetime.now(timezone.utc),
    )

    # 一次 SSH 执行，采集所有指标（CPU/内存/磁盘/负载/运行时间/进程数/网络/Docker）
    # 兼容 Linux（/proc 接口）和 macOS（sysctl/vm_stat/top），通过 uname 分支处理
    cmd = r"""OS=$(uname)
echo '---CPU---'
if [ "$OS" = "Darwin" ]; then
  top -l 2 -n 0 2>/dev/null | grep 'CPU usage' | tail -1 | awk '{gsub(/%/,""); print 100 - $(NF-1)}' || echo 0
else
  grep 'cpu ' /proc/stat 2>/dev/null | awk '{idle=$5; total=0; for(i=2;i<=NF;i++) total+=$i; print (total-idle)/total*100}' || echo 0
fi
echo '---MEM---'
if [ "$OS" = "Darwin" ]; then
  TOTAL_MB=$(( $(sysctl -n hw.memsize 2>/dev/null || echo 0) / 1048576 ))
  PAGE_SIZE=$(vm_stat 2>/dev/null | awk '/page size of/{print $8}')
  [ -z "$PAGE_SIZE" ] && PAGE_SIZE=4096
  FREE=$(vm_stat 2>/dev/null | awk '/^Pages free:/{gsub(/\./,"",$NF); print $NF+0}')
  INACTIVE=$(vm_stat 2>/dev/null | awk '/^Pages inactive:/{gsub(/\./,"",$NF); print $NF+0}')
  [ -z "$FREE" ] && FREE=0
  [ -z "$INACTIVE" ] && INACTIVE=0
  USED_MB=$(( TOTAL_MB - (FREE + INACTIVE) * PAGE_SIZE / 1048576 ))
  echo "$TOTAL_MB $USED_MB"
else
  free -m 2>/dev/null | awk 'NR==2{print $2,$3}' || echo "0 0"
fi
echo '---DISK---'
if [ "$OS" = "Darwin" ]; then
  df -k / 2>/dev/null | awk 'NR==2{total=$2/1048576; used=$3/1048576; pct=$5; gsub(/%/,"",pct); printf "%.1f %.1f %s\n", total, used, pct}' || echo "0 0 0"
else
  df -BG / 2>/dev/null | awk 'NR==2{gsub(/G/,"",$2); gsub(/G/,"",$3); gsub(/%/,"",$5); print $2,$3,$5}' || echo "0 0 0"
fi
echo '---LOAD---'
uptime 2>/dev/null | awk -F'load average[s]?: ' '{gsub(/,/," ",$2); print $2}' | awk '{print $1,$2,$3}' || echo "0 0 0"
echo '---UPTIME---'
if [ "$OS" = "Darwin" ]; then
  BOOT=$(sysctl -n kern.boottime 2>/dev/null | awk '{print $4}' | tr -d ',')
  [ -n "$BOOT" ] && echo $(( $(date +%s) - BOOT )) || echo 0
else
  awk '{print int($1)}' /proc/uptime 2>/dev/null || echo 0
fi
echo '---PROCS---'
if [ "$OS" = "Darwin" ]; then
  ps -ax 2>/dev/null | tail -n +2 | wc -l | tr -d ' ' || echo 0
else
  ls /proc 2>/dev/null | grep -c '^[0-9]' || echo 0
fi
echo '---NET---'
if [ "$OS" = "Darwin" ]; then
  netstat -ib 2>/dev/null | awk '/Link#/ && !/lo/{rx+=$7; tx+=$10} END{printf "%.2f %.2f\n", rx/1048576, tx/1048576}' || echo "0 0"
else
  awk 'NR>2{rx+=$2; tx+=$10} END{printf "%.2f %.2f\n", rx/1048576, tx/1048576}' /proc/net/dev 2>/dev/null || echo "0 0"
fi
echo '---DOCKER---'
docker ps -q 2>/dev/null | wc -l | tr -d ' ' || echo 0""".strip()

    result = await ssh_svc.execute_command(db, ecs_id, command=cmd, timeout=15)

    if result.exit_code != 0 and not result.stdout:
        stats.error = result.stderr or "SSH command failed"
    else:
        try:
            lines = result.stdout.strip().splitlines()
            sections: dict[str, list[str]] = {}
            cur = ""
            for line in lines:
                if line.startswith("---") and line.endswith("---"):
                    cur = line.strip("-")
                else:
                    sections.setdefault(cur, []).append(line.strip())

            if "CPU" in sections and sections["CPU"]:
                stats.cpu_usage_percent = round(float(sections["CPU"][0]), 1)

            if "MEM" in sections and sections["MEM"]:
                parts = sections["MEM"][0].split()
                stats.memory_total_mb = int(parts[0])
                stats.memory_used_mb = int(parts[1])
                if stats.memory_total_mb > 0:
                    stats.memory_usage_percent = round(
                        stats.memory_used_mb / stats.memory_total_mb * 100, 1
                    )

            if "DISK" in sections and sections["DISK"]:
                parts = sections["DISK"][0].split()
                stats.disk_total_gb = float(parts[0])
                stats.disk_used_gb = float(parts[1])
                stats.disk_usage_percent = float(parts[2])

            if "LOAD" in sections and sections["LOAD"]:
                load_parts = sections["LOAD"][0].split()
                if len(load_parts) >= 1:
                    stats.load_avg_1m = float(load_parts[0])
                if len(load_parts) >= 2:
                    stats.load_avg_5m = float(load_parts[1])
                if len(load_parts) >= 3:
                    stats.load_avg_15m = float(load_parts[2])

            if "UPTIME" in sections and sections["UPTIME"]:
                stats.uptime_seconds = int(sections["UPTIME"][0])

            if "PROCS" in sections and sections["PROCS"]:
                stats.process_count = int(sections["PROCS"][0])

            if "NET" in sections and sections["NET"]:
                net_parts = sections["NET"][0].split()
                if len(net_parts) >= 2:
                    stats.net_rx_mb = float(net_parts[0])
                    stats.net_tx_mb = float(net_parts[1])

            if "DOCKER" in sections and sections["DOCKER"]:
                stats.docker_running = int(sections["DOCKER"][0])

        except Exception as e:
            stats.error = f"Parse error: {e}"
        # 如果有 stderr 但也有部分数据，记录为警告
        if result.stderr and not stats.error:
            stats.error = result.stderr[:200]

    cache_data = stats.model_dump()
    cache_data["ecs_id"] = str(cache_data["ecs_id"])
    _stats_cache[cache_key] = (cache_data, now_ts)

    return stats
