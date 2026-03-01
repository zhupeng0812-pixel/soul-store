"""OpenClaw 实例部署编排服务。

生成 docker-compose.yml + openclaw.json，通过 SSH 推送到 ECS 并启动容器。
"""
from __future__ import annotations

import hashlib
import json
import logging
import uuid
from datetime import datetime, timezone
from textwrap import dedent

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.openclaw_instance import OpenClawInstance
from app.services import ecs_service as ecs_svc
from app.services import openclaw_service as oc_svc
from app.services import ssh_service
from app.utils.crypto import decrypt_credential

logger = logging.getLogger(__name__)

BASE_DIR = "/opt/soulstore/instances"
PLUGIN_DIR = "/opt/soulstore/plugins/soul-bridge"
IMAGE = "ghcr.io/openclaw/openclaw:latest"

PROVIDER_BASE_URLS: dict[str, str] = {
    "google": "https://generativelanguage.googleapis.com/v1beta",
    "anthropic": "https://api.anthropic.com",
    "openai": "https://api.openai.com/v1",
    "deepseek": "https://api.deepseek.com",
}


def _short_id(uid: uuid.UUID) -> str:
    return str(uid).split("-")[0]


# ── Config Generation ────────────────────────────────────────────


def generate_compose(instances: list[OpenClawInstance], ecs_id: uuid.UUID) -> str:
    """为一台 ECS 生成包含所有实例的 docker-compose.yml。"""
    ecs_short = _short_id(ecs_id)
    services: list[str] = []

    for inst in instances:
        inst_short = _short_id(inst.id)
        gateway_token = decrypt_credential(inst.gateway_token or "")
        api_key = decrypt_credential(inst.api_key_encrypted or "")

        env_lines = [
            f"      HOME: /home/node",
            f"      OPENCLAW_GATEWAY_TOKEN: {gateway_token}",
        ]
        if api_key and inst.model_provider:
            key_name = f"{inst.model_provider.upper()}_API_KEY"
            env_lines.append(f"      {key_name}: {api_key}")

        svc_block = dedent(f"""\
  openclaw-{inst_short}:
    image: {IMAGE}
    container_name: openclaw-{inst_short}
    restart: unless-stopped
    environment:
{chr(10).join(env_lines)}
    volumes:
      - {BASE_DIR}/{inst.id}/config:/home/node/.openclaw
      - {BASE_DIR}/{inst.id}/workspace:/home/node/.openclaw/workspace
      - {PLUGIN_DIR}:/app/plugins/soul-bridge:ro
    command: ["node", "openclaw.mjs", "gateway", "--bind", "lan", "--port", "18789"]
    networks:
      - soulstore-net
    healthcheck:
      test: ["CMD-SHELL", "node openclaw.mjs health --token \\"$OPENCLAW_GATEWAY_TOKEN\\" 2>/dev/null || exit 1"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 20s""")

        services.append(svc_block)

    compose = f"name: soulstore-openclaw-{ecs_short}\n\nservices:\n" + "\n\n".join(services)
    compose += "\n\nnetworks:\n  soulstore-net:\n    driver: bridge\n"
    return compose


def generate_openclaw_config(
    instance: OpenClawInstance,
    core_bridge_ws_url: str,
) -> dict:
    """生成 openclaw.json 配置。"""
    gateway_token = decrypt_credential(instance.gateway_token or "")
    api_key = decrypt_credential(instance.api_key_encrypted or "")
    inst_short = _short_id(instance.id)

    provider = (instance.model_provider or "").lower()

    config: dict = {
        "models": {"mode": "merge", "providers": {}},
        "agents": {
            "defaults": {
                "model": {"primary": instance.model_name or "anthropic/claude-sonnet-4-20250514"},
                "workspace": "/home/node/.openclaw/workspace",
                "compaction": {"mode": "safeguard"},
                "maxConcurrent": 4,
                "subagents": {"maxConcurrent": 8},
            },
            "list": [{"id": "main", "default": True, "subagents": {"allowAgents": ["*"]}}],
        },
        "gateway": {
            "port": 18789,
            "mode": "local",
            "bind": "lan",
            "auth": {"mode": "token", "token": gateway_token},
            "reload": {"mode": "off", "debounceMs": 300},
            "controlUi": {"dangerouslyAllowHostHeaderOriginFallback": True},
        },
        "plugins": {
            "load": {"paths": ["/app/plugins/soul-bridge"]},
            "entries": {
                "soul-bridge": {
                    "config": {
                        "bridge": {
                            "url": core_bridge_ws_url,
                            "token": instance.bridge_token or "",
                            "userId": str(instance.id),
                        },
                        "gateway": {
                            "url": "ws://127.0.0.1:18789",
                            "token": gateway_token,
                            "clientId": f"bridge-{inst_short}",
                        },
                        "retry": {"baseMs": 1000, "maxMs": 30000, "maxAttempts": 0},
                    }
                }
            },
        },
        "commands": {"native": "auto", "nativeSkills": "auto"},
    }

    if api_key and provider:
        provider_cfg: dict = {"apiKey": api_key}
        base_url = PROVIDER_BASE_URLS.get(provider)
        if base_url:
            provider_cfg["baseUrl"] = base_url
        model_id = (instance.model_name or "").split("/", 1)[-1] if "/" in (instance.model_name or "") else instance.model_name
        if model_id:
            provider_cfg["models"] = [{"id": model_id, "name": model_id}]
        config["models"]["providers"][provider] = provider_cfg

    return config


# ── Deployment ───────────────────────────────────────────────────


async def deploy_instance(
    db: AsyncSession,
    instance: OpenClawInstance,
    core_bridge_ws_url: str,
) -> bool:
    """部署单个 OpenClaw 实例到其所在的 ECS。"""
    if not instance.ecs_id:
        logger.error(f"[deploy] instance {instance.id} has no ecs_id")
        return False

    inst_id = str(instance.id)
    inst_short = _short_id(instance.id)

    # 1. Generate configs
    openclaw_config = generate_openclaw_config(instance, core_bridge_ws_url)
    config_json = json.dumps(openclaw_config, indent=2, ensure_ascii=False)

    # 2. Prepare directories and write config via SSH
    setup_cmds = " && ".join([
        f"mkdir -p {BASE_DIR}/{inst_id}/config",
        f"mkdir -p {BASE_DIR}/{inst_id}/workspace",
        f"cat > {BASE_DIR}/{inst_id}/config/openclaw.json << 'EOFCFG'\n{config_json}\nEOFCFG",
    ])

    result = await ssh_service.execute_command(db, instance.ecs_id, setup_cmds, timeout=30)
    if result.exit_code != 0:
        logger.error(f"[deploy] setup failed for {inst_id}: {result.stderr}")
        await oc_svc.update_deploy_status(db, instance, "failed")
        return False

    # 3. Generate compose for all instances on this ECS
    all_instances = await oc_svc.list_openclaw_instances(db, ecs_id=instance.ecs_id, limit=100)
    compose_content = generate_compose(all_instances, instance.ecs_id)
    compose_hash = hashlib.sha256(compose_content.encode()).hexdigest()[:16]

    write_compose_cmd = (
        f"cat > {BASE_DIR}/docker-compose-{_short_id(instance.ecs_id)}.yml << 'EOFCOMPOSE'\n"
        f"{compose_content}\nEOFCOMPOSE"
    )
    result = await ssh_service.execute_command(db, instance.ecs_id, write_compose_cmd, timeout=30)
    if result.exit_code != 0:
        logger.error(f"[deploy] write compose failed: {result.stderr}")
        await oc_svc.update_deploy_status(db, instance, "failed")
        return False

    # 4. Start container
    compose_file = f"{BASE_DIR}/docker-compose-{_short_id(instance.ecs_id)}.yml"
    start_cmd = f"docker compose -f {compose_file} up -d openclaw-{inst_short}"

    result = await ssh_service.execute_command(db, instance.ecs_id, start_cmd, timeout=120)
    if result.exit_code != 0:
        logger.error(f"[deploy] docker compose up failed: {result.stderr}")
        await oc_svc.update_deploy_status(db, instance, "failed")
        return False

    # 5. Update status
    instance.deploy_status = "deployed"
    instance.docker_compose_hash = compose_hash
    instance.deployed_at = datetime.now(timezone.utc)
    instance.openclaw_config = openclaw_config
    instance.health = {"status": "starting"}
    await db.flush()

    logger.info(f"[deploy] instance {inst_id} deployed successfully")
    return True


async def stop_instance(db: AsyncSession, instance: OpenClawInstance) -> bool:
    if not instance.ecs_id:
        return False
    inst_short = _short_id(instance.id)
    compose_file = f"{BASE_DIR}/docker-compose-{_short_id(instance.ecs_id)}.yml"
    cmd = f"docker compose -f {compose_file} stop openclaw-{inst_short}"

    result = await ssh_service.execute_command(db, instance.ecs_id, cmd, timeout=60)
    if result.exit_code != 0:
        logger.error(f"[deploy] stop failed: {result.stderr}")
        return False

    instance.deploy_status = "stopped"
    instance.health = {"status": "stopped"}
    instance.bridge_connected = False
    await db.flush()
    return True


async def restart_instance(db: AsyncSession, instance: OpenClawInstance) -> bool:
    if not instance.ecs_id:
        return False
    inst_short = _short_id(instance.id)
    compose_file = f"{BASE_DIR}/docker-compose-{_short_id(instance.ecs_id)}.yml"
    cmd = f"docker compose -f {compose_file} restart openclaw-{inst_short}"

    result = await ssh_service.execute_command(db, instance.ecs_id, cmd, timeout=60)
    if result.exit_code != 0:
        logger.error(f"[deploy] restart failed: {result.stderr}")
        return False

    instance.health = {"status": "restarting"}
    await db.flush()
    return True


async def get_instance_logs(
    db: AsyncSession,
    instance: OpenClawInstance,
    lines: int = 100,
) -> str:
    if not instance.ecs_id:
        return ""
    inst_short = _short_id(instance.id)
    compose_file = f"{BASE_DIR}/docker-compose-{_short_id(instance.ecs_id)}.yml"
    cmd = f"docker compose -f {compose_file} logs --tail={lines} openclaw-{inst_short} 2>&1"

    result = await ssh_service.execute_command(db, instance.ecs_id, cmd, timeout=30)
    return result.stdout or result.stderr or ""
