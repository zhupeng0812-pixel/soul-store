"""OpenClaw 实例部署编排服务。

生成 docker-compose.yml + openclaw.json，通过 SSH 推送到 ECS 并启动容器。
"""
from __future__ import annotations

import asyncio
import hashlib
import io
import json
import logging
import os
import re
import shlex
import tarfile
import tempfile
import uuid
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from urllib import request as urllib_request
from urllib.parse import urlparse, urlunparse
from sqlalchemy.ext.asyncio import AsyncSession

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.models.deploy_log import DeployLog
from app.models.openclaw_instance import OpenClawInstance
from app.models.skill import InstanceSkill, SkillRelease
from app.schemas.apikey import ApiKeyCreate
from app.services import apikey_service
from app.services import ecs_service as ecs_svc
from app.services import llm_client_key_service as llm_key_svc
from app.services import model_service as model_svc
from app.services import openclaw_config_service as config_svc
from app.services import openclaw_image_service as image_svc
from app.services import openclaw_secret_env_service as secret_env_svc
from app.services import openclaw_service as oc_svc
from app.services import org_openclaw_web_search_service as org_web_search_svc
from app.services import soul_service
from app.services import ssh_service
from app.utils.acr_registry import (
    extract_registry_host,
    preferred_public_registry_host,
    registry_host_aliases,
    rewrite_image_ref_to_public_host,
)
from app.utils.crypto import decrypt_credential, encrypt_credential
from app.utils.model_names import derive_instance_runtime_model_refs, derive_openclaw_model_ref

MAX_LOG_SIZE = 65536  # 64KB

SOUL_AGENT_IMAGE = "soulstore/soul-agent:latest"

SOUL_FIELD_FILE_MAP = {
    "soul": "SOUL.md",
    "identity": "IDENTITY.md",
    "user": "USER.md",
    "agents": "AGENTS.md",
    "bootstrap": "BOOTSTRAP.md",
    "tools": "TOOLS.md",
    "heartbeat": "HEARTBEAT.md",
    "memory": "MEMORY.md",
}

logger = logging.getLogger(__name__)

DEFAULT_BASE_DIR = "/opt/soulstore/instances"
FALLBACK_BASE_DIR = "$HOME/.soulstore/instances"
DEFAULT_PLUGIN_DIR = "/opt/soulstore/plugins/soul-bridge"
METASO_PLUGIN_ID = "metaso"
METASO_PLUGIN_PATH = "/app/plugins/metaso"
GATEWAY_PROVIDER_ALIAS = "platform"
IMAGE = "ghcr.io/openclaw/openclaw:latest"
RUNTIME_ENV_NAME = "runtime.env"
SIDECAR_ENV_NAME = "soul-agent.env"
DEFAULT_OPENCLAW_MEM_LIMIT = "2G"
FEISHU_OPENCLAW_MEM_LIMIT = "4G"
FEISHU_NODE_OPTIONS = "--max-old-space-size=3072"

SSH_PATH_PREFIX = "export PATH=/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:$PATH"

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "host.docker.internal"}
RUNNING_DEPLOY_STATUSES = {"deployed", "connecting", "online"}

PROVIDER_BASE_URLS: dict[str, str] = {
    "google": "https://generativelanguage.googleapis.com/v1beta",
    "anthropic": "https://api.anthropic.com",
    "openai": "https://api.openai.com/v1",
    "deepseek": "https://api.deepseek.com",
}

# OpenClaw 内置识别的 provider，不需要显式指定 api 类型
BUILTIN_PROVIDERS = {"google", "anthropic", "openai"}
BUILTIN_PROVIDER_ENV_VARS = {
    "anthropic": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
    "deepseek": "DEEPSEEK_API_KEY",
    "google": "GEMINI_API_KEY",
}

# 自定义 provider 默认使用 OpenAI Chat Completions 协议
# 合法值: openai-completions, openai-responses, anthropic-messages,
#         google-generative-ai, ollama, bedrock-converse-stream, github-copilot
DEFAULT_CUSTOM_API = "openai-completions"
ENV_PLACEHOLDER_RE = re.compile(r"^\$\{([A-Z0-9_]+)\}$")


def _short_id(uid: uuid.UUID) -> str:
    return str(uid).split("-")[0]


def _inst_short_id(uid: uuid.UUID) -> str:
    """12-char short id (no hyphens) used for soul-agent container names."""
    return str(uid).replace("-", "")[:12]


def _is_kimi_web_search_enabled(instance: OpenClawInstance) -> bool:
    return bool(
        ((getattr(instance, "provision", None) or {}).get("openclaw_settings") or {})
        .get("runtime", {})
        .get("kimi_web_search_enabled", False)
    )


def _ecs_network_name(uid: uuid.UUID) -> str:
    """Single Docker bridge network shared by all instances on one ECS."""
    del uid
    return "soulstore-net"


def _sidecar_host_port(uid: uuid.UUID) -> int:
    """Deterministic host port for soul-agent sidecar HTTP server (20000–29999).

    Derived from the first 2 bytes of the UUID so the port is stable across
    redeploys and computable anywhere without DB storage.  The sidecar
    compose block maps this port to the Docker host so that SSH direct-tcpip
    (which runs on the host's sshd, outside Docker's internal DNS) can reach
    the container via 127.0.0.1:{host_port} instead of the unresolvable
    container hostname.

    Collision probability per ECS: ~0.45% for 10 instances, ~4% for 30.
    """
    return 20000 + (int.from_bytes(uid.bytes[:2], "big") % 10000)


def _resolve_instance_image_ref(instance: OpenClawInstance) -> str:
    from app.config import settings as app_settings

    image_ref = instance.image.image_ref if instance.image and instance.image.image_ref else IMAGE
    return rewrite_image_ref_to_public_host(image_ref, app_settings.acr_openclaw_registry_host)


def _extract_registry_host(image_ref: str) -> str | None:
    return extract_registry_host(image_ref)


def _should_auto_login_registry(image_ref: str) -> bool:
    from app.config import settings as app_settings

    configured_host = app_settings.acr_openclaw_registry_host.strip()
    aliases = registry_host_aliases(configured_host)
    if not aliases:
        return False
    normalized_image_ref = rewrite_image_ref_to_public_host(image_ref, configured_host)
    registry_host = _extract_registry_host(normalized_image_ref)
    if registry_host not in aliases and registry_host != preferred_public_registry_host(configured_host):
        return False
    return bool(
        app_settings.acr_openclaw_registry_username.strip()
        and app_settings.acr_openclaw_registry_password.strip()
    )


async def _deploy_execute_command(
    db: AsyncSession,
    ecs_id: uuid.UUID,
    command: str,
    timeout: int = 30,
    working_directory: str | None = None,
):
    return await ssh_service.execute_command(
        db,
        ecs_id,
        command,
        timeout=timeout,
        working_directory=working_directory,
        isolated_credential_lookup=True,
    )


async def _deploy_upload_file(
    db: AsyncSession,
    ecs_id: uuid.UUID,
    local_path: str,
    remote_path: str,
) -> None:
    await ssh_service.upload_file(
        db,
        ecs_id,
        local_path,
        remote_path,
        isolated_credential_lookup=True,
    )


async def _deploy_upload_directory(
    db: AsyncSession,
    ecs_id: uuid.UUID,
    local_path: str,
    remote_path: str,
) -> None:
    await ssh_service.upload_directory(
        db,
        ecs_id,
        local_path,
        remote_path,
        isolated_credential_lookup=True,
    )


async def _commit_deploy_checkpoint(db: AsyncSession | None) -> None:
    # Deploys can block on remote SSH/docker work for minutes. End the current
    # transaction before those waits so PostgreSQL idle-in-transaction timeout
    # does not invalidate the session mid-deploy.
    if db is None:
        return
    await db.commit()


async def _ensure_registry_login_on_ecs(
    db: AsyncSession,
    ecs_id: uuid.UUID,
    image_ref: str,
) -> None:
    from app.config import settings as app_settings

    normalized_image_ref = rewrite_image_ref_to_public_host(
        image_ref,
        app_settings.acr_openclaw_registry_host,
    )

    if not _should_auto_login_registry(normalized_image_ref):
        return

    registry_host = _extract_registry_host(normalized_image_ref)
    if not registry_host:
        return

    username = app_settings.acr_openclaw_registry_username.strip()
    password = app_settings.acr_openclaw_registry_password
    quoted_host = shlex.quote(registry_host)
    quoted_user = shlex.quote(username)
    quoted_password = shlex.quote(password)

    login_cmd = (
        f"{SSH_PATH_PREFIX} && "
        f"printf '%s' {quoted_password} | "
        f"docker login {quoted_host} --username {quoted_user} --password-stdin"
    )
    result = await _deploy_execute_command(
        db,
        ecs_id,
        login_cmd,
        timeout=60,
    )
    if result.exit_code != 0:
        raise RuntimeError(f"docker login failed: {result.stderr[-300:]}")


def _bridge_url_requires_external_access(url: str) -> bool:
    """Whether a bridge URL points at a host-local address unusable from Linux containers."""
    try:
        return (urlparse(url).hostname or "").lower() in {"localhost", "127.0.0.1", "::1"}
    except Exception:
        return False


def _normalize_bridge_ws_url_for_local_ecs(bridge_ws_url: str) -> str:
    """Rewrite loopback bridge URLs to host.docker.internal for local Docker ECS."""
    try:
        parsed = urlparse(bridge_ws_url)
    except Exception:
        return bridge_ws_url

    hostname = (parsed.hostname or "").lower()
    if hostname not in {"localhost", "127.0.0.1", "::1"}:
        return bridge_ws_url

    host = "host.docker.internal"
    if parsed.port is not None:
        host = f"{host}:{parsed.port}"

    return urlunparse(parsed._replace(netloc=host))


def _provider_api_override(provider, provider_key: str) -> str | None:
    raw_name = (provider.name or "").strip().lower()
    if getattr(provider, "is_builtin", False) and raw_name == provider_key and provider_key in BUILTIN_PROVIDERS:
        return None
    return provider.api_type or DEFAULT_CUSTOM_API


def _build_enabled_instance_skill_entries(
    instance_skills: list[InstanceSkill] | None,
) -> dict[str, dict]:
    entries: dict[str, dict] = {}
    for inst_skill in instance_skills or []:
        skill = getattr(inst_skill, "skill", None)
        slug = str(getattr(skill, "slug", "") or "").strip()
        if not slug or not getattr(inst_skill, "enabled", False):
            continue
        entry: dict[str, object] = {"enabled": True}
        if isinstance(inst_skill.config, dict) and inst_skill.config:
            entry["config"] = deepcopy(inst_skill.config)
        entries[slug] = entry
    return entries


def _build_bundled_skill_entries(
    instance: OpenClawInstance,
) -> dict[str, dict]:
    entries = config_svc.get_bundled_skill_entries(instance)
    if "summarize" not in entries:
        entries["summarize"] = {"enabled": True}
    return entries


def _builtin_provider_env_var(provider_name: str | None) -> str | None:
    return BUILTIN_PROVIDER_ENV_VARS.get((provider_name or "").strip().lower())


def _collect_openclaw_builtin_env(
    instance: OpenClawInstance,
    instance_models: list | None = None,
) -> dict[str, str]:
    env_map: dict[str, str] = {}

    legacy_env_var = _builtin_provider_env_var(instance.model_provider)
    legacy_api_key = decrypt_credential(instance.api_key_encrypted or "")
    if legacy_env_var and legacy_api_key:
        env_map[legacy_env_var] = legacy_api_key

    for instance_model in instance_models or []:
        model = getattr(instance_model, "model", None)
        provider = getattr(model, "provider", None)
        if not model or not provider:
            continue

        model_ref = derive_openclaw_model_ref(
            getattr(provider, "name", None),
            getattr(model, "model_id", None),
            provider_is_builtin=getattr(provider, "is_builtin", None),
        )
        env_var = _builtin_provider_env_var(model_ref.provider_key)
        if not env_var or env_var in env_map:
            continue

        api_key = ""
        if getattr(instance_model, "api_key_encrypted", None):
            api_key = decrypt_credential(instance_model.api_key_encrypted)
        elif getattr(provider, "api_key_encrypted", None):
            api_key = decrypt_credential(provider.api_key_encrypted)

        if api_key:
            env_map[env_var] = api_key

    return env_map


def _env_placeholder(name: str) -> str:
    return f"${{{name}}}"


def _sanitize_env_name(name: str) -> str:
    cleaned = "".join(ch if ch.isalnum() else "_" for ch in name.upper())
    cleaned = cleaned.strip("_") or "VALUE"
    if cleaned[0].isdigit():
        cleaned = f"VALUE_{cleaned}"
    return cleaned


def _provider_api_key_env_name(provider_name: str) -> str:
    return f"{_sanitize_env_name(provider_name)}_API_KEY"


def _collect_env_placeholder_names(value: object) -> set[str]:
    names: set[str] = set()

    def visit(node: object) -> None:
        if isinstance(node, dict):
            for child in node.values():
                visit(child)
            return
        if isinstance(node, list):
            for child in node:
                visit(child)
            return
        if not isinstance(node, str):
            return
        match = ENV_PLACEHOLDER_RE.fullmatch(node.strip())
        if match:
            names.add(match.group(1))

    visit(value)
    return names


def _merge_seed_runtime_env(
    runtime_env: dict[str, str],
    config: dict,
    *seed_env_maps: dict[str, str] | None,
) -> None:
    placeholder_names = _collect_env_placeholder_names(config)
    if not placeholder_names:
        return

    for seed_env in seed_env_maps:
        if not isinstance(seed_env, dict):
            continue
        for env_name in placeholder_names:
            if env_name in runtime_env:
                continue
            value = seed_env.get(env_name)
            if isinstance(value, str) and value:
                runtime_env[env_name] = value


def _extract_runtime_secret_values(
    runtime_config: dict,
    runtime_env: dict[str, str],
) -> None:
    providers = runtime_config.get("models", {}).get("providers", {})
    if isinstance(providers, dict):
        for provider_name, provider_cfg in providers.items():
            if not isinstance(provider_cfg, dict):
                continue
            api_key = provider_cfg.get("apiKey")
            if not isinstance(api_key, str) or not api_key or api_key.startswith("${"):
                continue
            env_name = _provider_api_key_env_name(provider_name)
            runtime_env[env_name] = api_key
            provider_cfg["apiKey"] = _env_placeholder(env_name)

    channels = runtime_config.get("channels", {})
    if not isinstance(channels, dict):
        return

    feishu = channels.get("feishu")
    if isinstance(feishu, dict):
        accounts = feishu.get("accounts", {})
        if isinstance(accounts, dict):
            for account_name, account_cfg in accounts.items():
                if not isinstance(account_cfg, dict):
                    continue
                suffix = _sanitize_env_name(account_name)
                app_secret = account_cfg.get("appSecret")
                if isinstance(app_secret, str) and app_secret and not app_secret.startswith("${"):
                    env_name = f"OPENCLAW_FEISHU_{suffix}_APP_SECRET"
                    runtime_env[env_name] = app_secret
                    account_cfg["appSecret"] = _env_placeholder(env_name)
                verification_token = account_cfg.get("verificationToken")
                if isinstance(verification_token, str) and verification_token and not verification_token.startswith("${"):
                    env_name = f"OPENCLAW_FEISHU_{suffix}_VERIFICATION_TOKEN"
                    runtime_env[env_name] = verification_token
                    account_cfg["verificationToken"] = _env_placeholder(env_name)
                encrypt_key = account_cfg.get("encryptKey")
                if isinstance(encrypt_key, str) and encrypt_key and not encrypt_key.startswith("${"):
                    env_name = f"OPENCLAW_FEISHU_{suffix}_ENCRYPT_KEY"
                    runtime_env[env_name] = encrypt_key
                    account_cfg["encryptKey"] = _env_placeholder(env_name)

    discord = channels.get("discord")
    if isinstance(discord, dict):
        token = discord.get("token")
        if isinstance(token, str) and token and not token.startswith("${"):
            runtime_env["OPENCLAW_DISCORD_TOKEN"] = token
            discord["token"] = _env_placeholder("OPENCLAW_DISCORD_TOKEN")

    dingtalk = channels.get(config_svc.DINGTALK_CONNECTOR_NAME)
    if isinstance(dingtalk, dict):
        client_secret = dingtalk.get("clientSecret")
        if isinstance(client_secret, str) and client_secret and not client_secret.startswith("${"):
            runtime_env["OPENCLAW_DINGTALK_CLIENT_SECRET"] = client_secret
            dingtalk["clientSecret"] = _env_placeholder("OPENCLAW_DINGTALK_CLIENT_SECRET")
        gateway_token_value = dingtalk.get("gatewayToken")
        if isinstance(gateway_token_value, str) and gateway_token_value and not gateway_token_value.startswith("${"):
            runtime_env.setdefault("OPENCLAW_GATEWAY_TOKEN", gateway_token_value)
            dingtalk["gatewayToken"] = _env_placeholder("OPENCLAW_GATEWAY_TOKEN")

    plugins = runtime_config.get("plugins", {})
    if isinstance(plugins, dict):
        entries = plugins.get("entries", {})
        if isinstance(entries, dict):
            for entry in entries.values():
                if not isinstance(entry, dict):
                    continue
                entry_config = entry.get("config")
                if not isinstance(entry_config, dict):
                    continue
                web_search = entry_config.get("webSearch")
                if not isinstance(web_search, dict):
                    continue
                api_key = web_search.get("apiKey")
                if not isinstance(api_key, str) or not api_key or api_key.startswith("${"):
                    continue
                provider_env_name = web_search.get("apiKeyEnv") or "WEB_SEARCH_API_KEY"
                env_name = _sanitize_env_name(str(provider_env_name))
                runtime_env[env_name] = api_key
                web_search["apiKey"] = _env_placeholder(env_name)
                web_search["apiKeyEnv"] = env_name


def _set_nested_value(mapping: dict, path: tuple[str, ...], value: str) -> bool:
    current: object = mapping
    for key in path[:-1]:
        if not isinstance(current, dict):
            return False
        current = current.get(key)
    if not isinstance(current, dict):
        return False
    leaf = path[-1]
    if not isinstance(current.get(leaf), str):
        return False
    current[leaf] = value
    return True


def _build_runtime_config_artifacts(
    instance: OpenClawInstance,
    config: dict,
    mode: str,
    *,
    seed_runtime_env: dict[str, str] | None = None,
) -> tuple[dict, dict[str, str]]:
    """Return (runtime_config, runtime_env) for remote deployment."""
    runtime_config = deepcopy(config)
    runtime_env: dict[str, str] = {}
    secret_env_values = secret_env_svc.get_secret_env_values(instance)

    gateway_token = decrypt_credential(instance.gateway_token or "")
    if gateway_token:
        runtime_env["OPENCLAW_GATEWAY_TOKEN"] = gateway_token

    if instance.bridge_token:
        runtime_env["SOULSTORE_BRIDGE_TOKEN"] = instance.bridge_token

    if mode != "generated":
        _merge_seed_runtime_env(
            runtime_env,
            runtime_config,
            seed_runtime_env,
            secret_env_values,
        )
        _extract_runtime_secret_values(runtime_config, runtime_env)
        for env_name, env_value in secret_env_values.items():
            if env_name not in runtime_env and env_value:
                runtime_env[env_name] = env_value
        return runtime_config, runtime_env

    if gateway_token:
        _set_nested_value(
            runtime_config,
            ("gateway", "auth", "token"),
            _env_placeholder("OPENCLAW_GATEWAY_TOKEN"),
        )
        _set_nested_value(
            runtime_config,
            ("plugins", "entries", "soul-bridge", "config", "gateway", "token"),
            _env_placeholder("OPENCLAW_GATEWAY_TOKEN"),
        )

    if instance.bridge_token:
        _set_nested_value(
            runtime_config,
            ("plugins", "entries", "soul-bridge", "config", "bridge", "token"),
            _env_placeholder("SOULSTORE_BRIDGE_TOKEN"),
        )

    _extract_runtime_secret_values(runtime_config, runtime_env)
    _merge_seed_runtime_env(runtime_env, runtime_config, seed_runtime_env, secret_env_values)
    for env_name, env_value in secret_env_values.items():
        if env_name not in runtime_env and env_value:
            runtime_env[env_name] = env_value

    return runtime_config, runtime_env


def derive_manual_secret_env(
    instance: OpenClawInstance,
    manual_config: dict | None,
    generated_config: dict,
) -> dict[str, str]:
    if not isinstance(manual_config, dict):
        return {}

    placeholder_names = _collect_env_placeholder_names(manual_config)
    if not placeholder_names:
        return {}

    _, generated_runtime_env = _build_runtime_config_artifacts(
        instance,
        generated_config,
        "generated",
    )
    existing_manual_env = secret_env_svc.get_secret_env_values(instance)

    manual_env: dict[str, str] = {}
    for env_name in sorted(placeholder_names):
        if env_name in {"OPENCLAW_GATEWAY_TOKEN", "SOULSTORE_BRIDGE_TOKEN"}:
            continue
        value = existing_manual_env.get(env_name) or generated_runtime_env.get(env_name)
        if value:
            manual_env[env_name] = value
    return manual_env


def update_manual_secret_env(
    instance: OpenClawInstance,
    manual_config: dict | None,
    generated_config: dict,
) -> dict[str, str]:
    manual_env = derive_manual_secret_env(instance, manual_config, generated_config)
    secret_env_svc.replace_secret_env_values(instance, manual_env)
    return manual_env


def build_redacted_config_view(
    instance: OpenClawInstance,
    config: dict,
    mode: str,
) -> dict:
    """Return a config view safe for DB caching / API responses."""
    if mode != "generated":
        return deepcopy(config)
    redacted_config, _ = _build_runtime_config_artifacts(instance, config, "generated")
    return redacted_config


def _build_sidecar_runtime_env(
    instance: OpenClawInstance,
    plain_token: str,
    core_url_for_sidecar: str,
) -> dict[str, str]:
    env = {
        "SOUL_AGENT_INSTANCE_ID": str(instance.id),
    }
    if core_url_for_sidecar:
        env["SOULSTORE_SERVER_URL"] = core_url_for_sidecar
    if instance.soul_id and plain_token:
        env["SOUL_AGENT_APIKEY"] = plain_token
        env["SOUL_AGENT_SOUL_ID"] = str(instance.soul_id)
        env["SOUL_AGENT_SYNC_INTERVAL"] = "30"
    return env


def _render_env_file(env_values: dict[str, str]) -> str:
    lines: list[str] = []
    for key in sorted(env_values):
        value = env_values[key]
        if any(ch in value for ch in ('"', "\\", "\n", "\r")):
            escaped = value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r")
            lines.append(f'{key}="{escaped}"')
        elif any(ch.isspace() for ch in value) or "#" in value:
            lines.append(f'{key}="{value}"')
        else:
            lines.append(f"{key}={value}")
    return "\n".join(lines) + ("\n" if lines else "")


def _parse_env_file(content: str) -> dict[str, str]:
    env_values: dict[str, str] = {}
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if not key:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] == '"':
            try:
                value = json.loads(value)
            except Exception:
                value = value[1:-1]
        env_values[key] = value
    return env_values


def _flush_temp_file(handle) -> None:
    handle.flush()
    os.fsync(handle.fileno())


# ── soul-agent Image Build & Transfer ────────────────────────────


def _soul_agent_source_dir() -> Path | None:
    """Locate the soul-agent source directory (must contain a Dockerfile).

    Checks SOULSTORE_SOUL_AGENT_SOURCE_DIR config first, then falls back to
    the monorepo layout: {repo_root}/soul-agent.
    """
    from app.config import settings as _cfg
    candidate = Path(_cfg.soul_agent_source_dir)
    if (candidate / "Dockerfile").exists():
        return candidate
    return None


def _soul_agent_source_hash() -> str:
    """Compute a short SHA-256 digest of all .py files + pyproject.toml in soul-agent.

    The digest is embedded as a Docker image label (org.soulstore.source-hash) at
    build time and re-computed at deploy time to detect whether a rebuild is needed.
    Returns '' if the source directory cannot be found.
    """
    src = _soul_agent_source_dir()
    if not src:
        return ""
    h = hashlib.sha256()
    pkg = src / "soul_agent"
    for f in sorted(pkg.rglob("*.py")):
        h.update(f.read_bytes())
    toml = src / "pyproject.toml"
    if toml.exists():
        h.update(toml.read_bytes())
    return h.hexdigest()[:16]


async def _docker_image_id_local(image: str) -> str:
    """Return the full image ID (sha256:...) from the local Docker daemon, or ''."""
    try:
        proc = await asyncio.create_subprocess_exec(
            "docker", "inspect", "--format", "{{.Id}}", image,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=15)
        return stdout.decode().strip()
    except Exception:
        return ""


async def _docker_image_label(image: str, label: str) -> str:
    """Read a single label value from a local Docker image. Returns '' if missing."""
    try:
        proc = await asyncio.create_subprocess_exec(
            "docker", "inspect",
            "--format", f"{{{{index .Config.Labels \"{label}\"}}}}",
            image,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=15)
        return stdout.decode().strip()
    except Exception:
        return ""


async def _build_soul_agent_image() -> None:
    """Build SOUL_AGENT_IMAGE from the local soul-agent source directory.

    Embeds the current source hash as label ``org.soulstore.source-hash`` so that
    subsequent deploys can skip rebuilding when the source hasn't changed.
    """
    src = _soul_agent_source_dir()
    if not src:
        raise RuntimeError(
            "soul-agent source directory not found. "
            "Set SOULSTORE_SOUL_AGENT_SOURCE_DIR to the directory containing the Dockerfile."
        )
    from app.config import settings as _cfg
    src_hash = _soul_agent_source_hash()
    timeout_seconds = max(int(_cfg.soul_agent_docker_build_timeout_seconds or 300), 60)
    logger.info(f"[soul-agent] building image {SOUL_AGENT_IMAGE} from {src} (hash={src_hash}) …")
    proc = await asyncio.create_subprocess_exec(
        "docker", "build",
        "--label", f"org.soulstore.source-hash={src_hash}",
        "-t", SOUL_AGENT_IMAGE, str(src),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        _, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout_seconds)
    except asyncio.TimeoutError:
        proc.kill()
        raise RuntimeError(f"docker build timed out ({timeout_seconds}s)")
    if proc.returncode != 0:
        raise RuntimeError(f"docker build failed:\n{stderr.decode()[-600:]}")
    logger.info(f"[soul-agent] image {SOUL_AGENT_IMAGE} built successfully")


async def _ensure_soul_agent_image_local() -> None:
    """Ensure the local Docker image is up-to-date with the current source.

    Compares the source hash embedded in the image label with the hash of the
    current source files.  Rebuilds automatically if they differ (or if the image
    is missing entirely).  This means developers never need to run ``docker build``
    manually — Core detects code changes on every deploy.
    """
    src_hash = _soul_agent_source_hash()
    if not src_hash:
        # Can't determine source → fall through to existence check below
        pass
    else:
        image_hash = await _docker_image_label(SOUL_AGENT_IMAGE, "org.soulstore.source-hash")
        if image_hash != src_hash:
            logger.info(
                f"[soul-agent] source changed (image={image_hash or 'none'} → current={src_hash}), rebuilding …"
            )
            await _build_soul_agent_image()
            return

    # Fallback: rebuild only if image is completely missing
    local_id = await _docker_image_id_local(SOUL_AGENT_IMAGE)
    if not local_id:
        logger.info("[soul-agent] image not found locally, building …")
        await _build_soul_agent_image()


async def _ensure_soul_agent_image_on_ecs(
    db: AsyncSession,
    ecs_id: uuid.UUID,
    is_local: bool,
) -> None:
    """Ensure the soul-agent Docker image is available on the target ECS.

    Flow:
      1. Auto-rebuild local image if source hash changed (or image is missing).
      2. Local ECS: shares the same Docker daemon as Core → done.
      3. Remote ECS: compare local vs remote image ID.
         If different (or missing on remote) → save tar locally, SFTP to
         ECS, docker load, clean up.  Re-uses the cached image on subsequent
         deploys when the ID hasn't changed.
    """
    # 1. Ensure local image is up-to-date with source
    await _ensure_soul_agent_image_local()
    local_id = await _docker_image_id_local(SOUL_AGENT_IMAGE)
    if not local_id:
        raise RuntimeError("soul-agent image missing even after build")

    if is_local:
        # Local ECS = same Docker daemon; image is already available
        logger.info(f"[soul-agent] local ECS — using existing image ({local_id[:19]})")
        return

    # 2. Compare with remote image ID
    remote_result = await _deploy_execute_command(
        db, ecs_id,
        f"{SSH_PATH_PREFIX} && docker inspect --format '{{{{.Id}}}}' {SOUL_AGENT_IMAGE} 2>/dev/null || true",
        timeout=15,
    )
    remote_id = remote_result.stdout.strip()
    if remote_id and remote_id == local_id:
        logger.info(f"[soul-agent] ECS {ecs_id} already has up-to-date image, skipping transfer")
        return

    # 3. Save image to a local temp file
    logger.info(f"[soul-agent] saving {SOUL_AGENT_IMAGE} to temp archive …")
    fd, tmp_path = tempfile.mkstemp(suffix=".tar", prefix="soul-agent-")
    os.close(fd)
    try:
        proc = await asyncio.create_subprocess_exec(
            "docker", "save", "-o", tmp_path, SOUL_AGENT_IMAGE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            _, stderr = await asyncio.wait_for(proc.communicate(), timeout=180)
        except asyncio.TimeoutError:
            proc.kill()
            raise RuntimeError("docker save timed out (3 min)")
        if proc.returncode != 0:
            raise RuntimeError(f"docker save failed: {stderr.decode()[-300:]}")

        size_mb = os.path.getsize(tmp_path) // 1024 // 1024
        remote_tmp = f"/tmp/soul-agent-{ecs_id.hex[:8]}.tar"
        logger.info(f"[soul-agent] uploading image archive ({size_mb} MB) to ECS {ecs_id} …")

        # 4. Transfer via SFTP
        await _deploy_upload_file(db, ecs_id, tmp_path, remote_tmp)

        # 5. Load on remote and clean up remote temp file
        load = await _deploy_execute_command(
            db, ecs_id,
            f"{SSH_PATH_PREFIX} && docker load -i {remote_tmp} && rm -f {remote_tmp}",
            timeout=180,
        )
        if load.exit_code != 0:
            raise RuntimeError(f"docker load failed: {load.stderr[-300:]}")
        logger.info(f"[soul-agent] image loaded on ECS {ecs_id}")
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)


def _decode_soul_agent_token(encrypted: str) -> tuple[uuid.UUID | None, str]:
    """Decode soul_agent_token field: returns (apikey_id, raw_key).

    New format: encrypt_credential(json.dumps({"id": "...", "key": "sk_..."}))
    Old format: encrypt_credential(random_string)  — returns (None, raw_string)
    """
    raw = decrypt_credential(encrypted)
    try:
        data = json.loads(raw)
        return uuid.UUID(data["id"]), data["key"]
    except Exception:
        return None, raw


async def _resolve_soul_agent_owner_id(
    db: AsyncSession,
    instance: OpenClawInstance,
    ecs_owner_id: uuid.UUID | None = None,
) -> uuid.UUID | None:
    """Resolve the user identity the sidecar should authenticate as."""
    if instance.owner_id is not None:
        return instance.owner_id

    if instance.soul_id is not None:
        from app.models.soul import Soul

        soul = await db.get(Soul, instance.soul_id)
        if soul and soul.owner_id is not None:
            instance.owner_id = soul.owner_id
            await db.flush()
            return soul.owner_id

    return ecs_owner_id


async def _delete_soul_agent_apikey_if_present(
    db: AsyncSession,
    encrypted_token: str | None,
) -> None:
    if not encrypted_token:
        return
    old_key_id, _ = _decode_soul_agent_token(encrypted_token)
    if not old_key_id:
        return
    old_ak = await apikey_service.get_apikey(db, old_key_id)
    if old_ak:
        await apikey_service.delete_apikey(db, old_ak)


def _derive_core_url(bridge_ws_url: str) -> str:
    """Derive the HTTP Core URL from the bridge WS URL.

    ws://host.docker.internal:8000/api/v1/bridge/ws → http://host.docker.internal:8000
    wss://example.com/api/v1/bridge/ws              → https://example.com
    """
    url = bridge_ws_url
    if url.startswith("wss://"):
        url = "https://" + url[6:]
    elif url.startswith("ws://"):
        url = "http://" + url[5:]
    # Strip path — keep only scheme + host[:port]
    if "://" in url:
        scheme, rest = url.split("://", 1)
        host_part = rest.split("/")[0]
        return f"{scheme}://{host_part}"
    return url


# ── Config Generation ────────────────────────────────────────────


def generate_compose(
    instances: list[OpenClawInstance],
    ecs_id: uuid.UUID,
    base_dir: str = DEFAULT_BASE_DIR,
    plugin_dir: str = DEFAULT_PLUGIN_DIR,
    soul_agent_tokens: dict[uuid.UUID, str] | None = None,
    core_url_for_sidecar: str = "",
    runtime_platform: str | None = None,
) -> str:
    """为一台 ECS 生成包含所有实例的 docker-compose.yml。

    A file sidecar service is added for every instance. soul_agent_tokens
    controls whether the sidecar also enables Soul sync for that instance.
    """
    if soul_agent_tokens is None:
        soul_agent_tokens = {}

    ecs_short = _short_id(ecs_id)
    services: list[str] = []
    shared_network = _ecs_network_name(ecs_id)

    for inst in instances:
        inst_short = _short_id(inst.id)
        runtime_image = _resolve_instance_image_ref(inst)
        instance_network = shared_network
        has_feishu = _instance_has_enabled_feishu_channel(inst)
        runtime_mem_limit = FEISHU_OPENCLAW_MEM_LIMIT if has_feishu else DEFAULT_OPENCLAW_MEM_LIMIT
        node_options_line = f"\n      NODE_OPTIONS: {json.dumps(FEISHU_NODE_OPTIONS)}" if has_feishu else ""
        healthcheck_cmd = (
            "node -e "
            "\"const net=require('node:net');"
            "const socket=net.connect({host:'127.0.0.1',port:18789},()=>{socket.end();process.exit(0)});"
            "socket.on('error',()=>process.exit(1));"
            "setTimeout(()=>process.exit(1),3000);\""
        )
        platform_line = f"    platform: {runtime_platform}\n" if runtime_platform else ""
        svc_block = f"""\
  openclaw-{inst_short}:
    image: {json.dumps(runtime_image)}
{platform_line}    container_name: openclaw-{inst_short}
    restart: unless-stopped
    init: true
    env_file:
      - {base_dir}/{inst.id}/{RUNTIME_ENV_NAME}
    environment:
      HOME: /home/node
      TERM: xterm-256color
      NODE_ENV: production{node_options_line}
    volumes:
      - {base_dir}/{inst.id}/config:/home/node/.openclaw
      - {base_dir}/{inst.id}/config/openclaw.json:/home/node/.openclaw/openclaw.json:ro
      - {base_dir}/{inst.id}/workspace:/home/node/.openclaw/workspace
      - {plugin_dir}:/app/plugins/soul-bridge:ro
    command: ["node", "openclaw.mjs", "gateway", "--bind", "loopback", "--port", "18789"]
    networks:
      - {instance_network}
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    cpus: 2.0
    mem_limit: {runtime_mem_limit}
    memswap_limit: {runtime_mem_limit}
    stop_grace_period: 30s
    deploy:
      resources:
        limits:
          cpus: "2.0"
          memory: {runtime_mem_limit}
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
    healthcheck:
      test: ["CMD-SHELL", {json.dumps(healthcheck_cmd)}]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 45s"""

        services.append(svc_block)

        if soul_agent_tokens is not None:
            container_inst_short = _inst_short_id(inst.id)
            host_port = _sidecar_host_port(inst.id)
            sidecar_command = ["serve", "--path", "/workspace", "--adapter", "openclaw"]
            if inst.soul_id and inst.id in soul_agent_tokens:
                sidecar_command.extend(["--soul-id", str(inst.soul_id)])
            sidecar_block = f"""\
  soul-agent-{container_inst_short}:
    image: {SOUL_AGENT_IMAGE}
    pull_policy: never
    container_name: soul-agent-{container_inst_short}
    restart: unless-stopped
    init: true
    env_file:
      - {base_dir}/{inst.id}/{SIDECAR_ENV_NAME}
    volumes:
      - {base_dir}/{inst.id}/workspace:/workspace
    ports:
      - "127.0.0.1:{host_port}:8081"
    command: {json.dumps(sidecar_command)}
    networks:
      - {instance_network}
    cpus: 0.5
    mem_limit: 256M
    memswap_limit: 256M
    deploy:
      resources:
        limits:
          cpus: "0.5"
          memory: 256M"""
            services.append(sidecar_block)

    compose = f"name: soulstore-openclaw-{ecs_short}\n\nservices:\n" + "\n\n".join(services)
    network_blocks = f"  {shared_network}:\n    driver: bridge"
    compose += f"\n\nnetworks:\n{network_blocks}\n"
    return compose


def _instance_has_enabled_feishu_channel(instance: OpenClawInstance) -> bool:
    for raw in (
        getattr(instance, "openclaw_config", None),
        getattr(instance, "provision", None),
    ):
        if not isinstance(raw, dict):
            continue

        channels = raw.get("channels")
        if not isinstance(channels, dict):
            settings = raw.get(config_svc.OPENCLAW_SETTINGS_KEY)
            if isinstance(settings, dict):
                channels = settings.get("channels")
        if not isinstance(channels, dict):
            continue

        feishu = channels.get("feishu")
        if isinstance(feishu, dict) and feishu.get("enabled") is True:
            return True

    return False


def _build_gateway_provider_config(
    *,
    llm_client_key_secret: str,
    gateway_base_url: str,
    gateway_headers: dict[str, str],
) -> dict:
    return {
        "apiKey": llm_client_key_secret,
        "baseUrl": gateway_base_url,
        "api": "openai-completions",
        "headers": dict(gateway_headers),
        "models": [],
    }


def _gateway_published_name(binding, fallback_full_name: str) -> str:
    config = getattr(binding, "config", None)
    if isinstance(config, dict):
        published_name = str(config.get("gateway_published_name") or "").strip()
        if published_name:
            return published_name
    return fallback_full_name


def generate_openclaw_config(
    instance: OpenClawInstance,
    core_bridge_ws_url: str,
    instance_models: list | None = None,
    llm_client_key_secret: str | None = None,
    instance_skills: list[InstanceSkill] | None = None,
    web_search_config: org_web_search_svc.ResolvedOpenClawWebSearchConfig | None = None,
) -> dict:
    """生成 openclaw.json 配置。

    instance_models: list of InstanceModel ORM objects (with .model and .model.provider loaded).
    When provided (and non-empty), uses the new multi-provider multi-model format.
    Falls back to the legacy single-provider format when empty or None.
    """
    gateway_token = decrypt_credential(instance.gateway_token or "")
    inst_short = _short_id(instance.id)
    from app.config import settings

    web_provider = (
        (web_search_config.provider if web_search_config else settings.openclaw_web_search_provider)
        or org_web_search_svc.DEFAULT_PROVIDER
    ).strip().lower() or org_web_search_svc.DEFAULT_PROVIDER
    kimi_web_search_enabled = _is_kimi_web_search_enabled(instance)

    config: dict = {
        "models": {"mode": "merge", "providers": {}},
        "agents": {
            "defaults": {
                "model": {"primary": instance.model_name or "anthropic/claude-sonnet-4-20250514"},
                "workspace": "/home/node/.openclaw/workspace",
                "compaction": {"mode": "safeguard"},
                "maxConcurrent": 4,
                "subagents": {"maxConcurrent": 8},
                "timeoutSeconds": 300,
                "sandbox": {"mode": "off"},
            },
            "list": [{"id": "main", "default": True, "subagents": {"allowAgents": ["*"]}}],
        },
        "session": {
            "reset": {"mode": "idle", "idleMinutes": 120},
            "maintenance": {"mode": "enforce", "pruneAfter": "7d", "maxEntries": 200},
        },
        "tools": {
            "loopDetection": {
                "enabled": True,
                "warningThreshold": 10,
                "criticalThreshold": 20,
                "globalCircuitBreakerThreshold": 30,
            },
        },
        "browser": {
            "enabled": (
                (instance.provision or {})
                .get("openclaw_settings", {})
                .get("agent_defaults", {})
                .get("browser_enabled", False)
            ),
            "noSandbox": True,
            "headless": True,
        },
        "gateway": {
            "port": 18789,
            "mode": "local",
            "bind": "loopback",
            "auth": {"mode": "token", "token": gateway_token},
            "reload": {"mode": "off", "debounceMs": 300},
            "controlUi": {"enabled": False},
        },
        "plugins": {
            "allow": ["soul-bridge"],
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
                },
            },
        },
        "commands": {"native": "auto", "nativeSkills": "auto"},
    }

    if kimi_web_search_enabled:
        plugin_id = web_search_config.plugin_id if web_search_config else METASO_PLUGIN_ID
        plugin_allow = config["plugins"].setdefault("allow", [])
        if plugin_id not in plugin_allow:
            plugin_allow.append(plugin_id)
        plugin_load = config["plugins"].setdefault("load", {}).setdefault("paths", [])
        if METASO_PLUGIN_PATH not in plugin_load:
            plugin_load.append(METASO_PLUGIN_PATH)
        config["tools"]["web"] = {
            "search": {
                "enabled": True,
                "provider": web_provider,
            }
        }
        plugin_entry = config["plugins"]["entries"].setdefault(plugin_id, {})
        plugin_entry["enabled"] = True
        plugin_config = plugin_entry.setdefault("config", {})
        web_search_plugin_config: dict[str, object] = {}
        if web_search_config and web_search_config.api_env_name and web_search_config.api_key:
            web_search_plugin_config["apiKey"] = _env_placeholder(web_search_config.api_env_name)
        if web_search_config and web_search_config.base_url:
            web_search_plugin_config["baseUrl"] = web_search_config.base_url
        if web_search_config and web_search_config.model:
            web_search_plugin_config["model"] = web_search_config.model
        if web_search_plugin_config:
            plugin_config["webSearch"] = web_search_plugin_config

    diagnostics_enabled = (
        settings.openclaw_diagnostics_enabled
        and bool(settings.openclaw_diagnostics_otlp_endpoint.strip())
    )
    if diagnostics_enabled:
        plugins = config["plugins"]
        allow = plugins["allow"]
        if "diagnostics-otel" not in allow:
            allow.append("diagnostics-otel")
        entries = plugins.setdefault("entries", {})
        entries["diagnostics-otel"] = {"enabled": True}
        config["diagnostics"] = {
            "enabled": True,
            "otel": {
                "enabled": True,
                "endpoint": settings.openclaw_diagnostics_otlp_endpoint.strip(),
                "protocol": settings.openclaw_diagnostics_otlp_protocol,
                "serviceName": f"{settings.openclaw_diagnostics_service_name_prefix}:{instance.id}",
                "traces": settings.openclaw_diagnostics_export_traces,
                "metrics": settings.openclaw_diagnostics_export_metrics,
                "logs": settings.openclaw_diagnostics_export_logs,
                "sampleRate": settings.openclaw_diagnostics_sample_rate,
            },
        }

    llm_access_mode = getattr(instance, "llm_access_mode", "gateway") or "gateway"
    gateway_mode = llm_access_mode == "gateway" and bool(llm_client_key_secret)
    gateway_base_url = f"{_derive_core_url(core_bridge_ws_url).rstrip('/')}/api/v1/llm-gateway/v1"
    owner_id = getattr(instance, "owner_id", None)
    org_id = getattr(instance, "org_id", None)
    gateway_headers = {
        "X-SoulStore-Source-Type": "openclaw",
        "X-SoulStore-Instance-Id": str(instance.id),
    }
    if owner_id:
        gateway_headers["X-SoulStore-Owner-Id"] = str(owner_id)
    if org_id:
        gateway_headers["X-SoulStore-Org-Id"] = str(org_id)

    if instance_models:
        # New multi-provider multi-model format
        providers_map: dict[str, dict] = {}
        default_full_name: str | None = None
        fallback_names: list[str] = []
        gateway_seen_models: set[str] = set()

        if gateway_mode:
            if not llm_client_key_secret:
                raise RuntimeError("gateway mode requires llm client key secret")
            providers_map[GATEWAY_PROVIDER_ALIAS] = _build_gateway_provider_config(
                llm_client_key_secret=llm_client_key_secret,
                gateway_base_url=gateway_base_url,
                gateway_headers=gateway_headers,
            )

        for runtime_ref in derive_instance_runtime_model_refs(
            instance_models,
            llm_access_mode=instance.llm_access_mode,
        ):
            im = runtime_ref.binding
            model = im.model
            if not model or not model.provider:
                continue
            provider = model.provider
            provider_name = runtime_ref.provider_alias
            published_name = _gateway_published_name(
                im,
                runtime_ref.model_id if gateway_mode else runtime_ref.full_name,
            )
            model_entry_id = published_name if gateway_mode else runtime_ref.model_id

            if gateway_mode:
                provider_name = GATEWAY_PROVIDER_ALIAS
            elif provider_name not in providers_map:
                p_cfg: dict = {}
                # API Key priority: instance_level > provider_level
                if im.api_key_encrypted:
                    api_key = decrypt_credential(im.api_key_encrypted)
                elif provider.api_key_encrypted:
                    api_key = decrypt_credential(provider.api_key_encrypted)
                else:
                    api_key = ""
                if api_key:
                    p_cfg["apiKey"] = api_key
                if provider.base_url:
                    p_cfg["baseUrl"] = provider.base_url
                provider_api = _provider_api_override(provider, provider_name)
                if provider_api:
                    p_cfg["api"] = provider_api
                p_cfg["models"] = []
                providers_map[provider_name] = p_cfg

            if gateway_mode and model_entry_id in gateway_seen_models:
                if im.is_default:
                    default_full_name = f"{GATEWAY_PROVIDER_ALIAS}/{model_entry_id}"
                else:
                    fallback_full_name = f"{GATEWAY_PROVIDER_ALIAS}/{model_entry_id}"
                    if fallback_full_name not in fallback_names:
                        fallback_names.append(fallback_full_name)
                continue

            model_entry: dict = {"id": model_entry_id}
            if model.display_name:
                model_entry["name"] = (
                    published_name if gateway_mode else model.display_name
                )
            if model.reasoning:
                model_entry["reasoning"] = True
            if model.input_modalities:
                model_entry["input"] = model.input_modalities
            if model.context_window:
                model_entry["contextWindow"] = model.context_window
            if model.max_tokens:
                model_entry["maxTokens"] = model.max_tokens
            cost: dict = {}
            if model.cost_input is not None:
                cost["input"] = float(model.cost_input)
            if model.cost_output is not None:
                cost["output"] = float(model.cost_output)
            if model.cost_cache_read is not None:
                cost["cacheRead"] = float(model.cost_cache_read)
            if model.cost_cache_write is not None:
                cost["cacheWrite"] = float(model.cost_cache_write)
            if cost:
                model_entry["cost"] = cost
            providers_map[provider_name]["models"].append(model_entry)

            if im.is_default:
                default_full_name = (
                    f"{GATEWAY_PROVIDER_ALIAS}/{model_entry_id}"
                    if gateway_mode
                    else runtime_ref.full_name
                )
            else:
                fallback_names.append(
                    f"{GATEWAY_PROVIDER_ALIAS}/{model_entry_id}"
                    if gateway_mode
                    else runtime_ref.full_name
                )
            if gateway_mode:
                gateway_seen_models.add(model_entry_id)

        config["models"]["providers"] = providers_map
        if default_full_name:
            config["agents"]["defaults"]["model"]["primary"] = default_full_name
        if fallback_names:
            config["agents"]["defaults"]["model"]["fallbacks"] = fallback_names

    else:
        # Legacy single-provider fallback
        provider = (instance.model_provider or "").lower()
        if provider:
            provider_cfg: dict = {}
            if gateway_mode:
                if not llm_client_key_secret:
                    raise RuntimeError("gateway mode requires llm client key secret")
                provider_cfg = _build_gateway_provider_config(
                    llm_client_key_secret=llm_client_key_secret,
                    gateway_base_url=gateway_base_url,
                    gateway_headers=gateway_headers,
                )
            else:
                api_key = decrypt_credential(instance.api_key_encrypted or "")
                if api_key:
                    provider_cfg["apiKey"] = api_key
                if provider not in BUILTIN_PROVIDERS:
                    provider_cfg["api"] = DEFAULT_CUSTOM_API
                base_url = PROVIDER_BASE_URLS.get(provider) or (instance.endpoints or {}).get("model_base_url")
                if base_url:
                    provider_cfg["baseUrl"] = base_url
            model_id = (
                (instance.model_name or "").strip()
                if gateway_mode
                else (
                    (instance.model_name or "").split("/", 1)[-1]
                    if "/" in (instance.model_name or "")
                    else instance.model_name
                )
            )
            if model_id:
                provider_cfg["models"] = [{"id": model_id, "name": model_id}]
                if gateway_mode:
                    config["agents"]["defaults"]["model"]["primary"] = (
                        f"{GATEWAY_PROVIDER_ALIAS}/{model_id}"
                    )
            config["models"]["providers"][
                GATEWAY_PROVIDER_ALIAS if gateway_mode else provider
            ] = provider_cfg

    skill_entries = _build_bundled_skill_entries(instance)
    skill_entries.update(_build_enabled_instance_skill_entries(instance_skills))
    if skill_entries:
        config["skills"] = {"entries": skill_entries}
    else:
        config.pop("skills", None)

    return config_svc.apply_saved_channel_settings(config, instance)


async def _resolve_instance_llm_client_key_secret(
    db: AsyncSession,
    instance: OpenClawInstance,
    *,
    create_if_missing: bool,
) -> str | None:
    llm_client_key = None
    if instance.llm_client_key_id:
        llm_client_key = await llm_key_svc.get_key(db, key_id=instance.llm_client_key_id)
        if llm_client_key is not None and instance.owner_id is None:
            instance.owner_id = llm_client_key.user_id
            await db.flush()

    if llm_client_key is None:
        llm_client_key = await llm_key_svc.find_managed_openclaw_key_for_instance(
            db,
            instance_id=instance.id,
        )
        if llm_client_key is not None:
            instance.llm_client_key_id = llm_client_key.id
            if instance.owner_id is None:
                instance.owner_id = llm_client_key.user_id
            await db.flush()

    if llm_client_key is None and instance.owner_id is None and instance.soul_id is not None:
        from app.models.soul import Soul

        soul = await db.get(Soul, instance.soul_id)
        if soul and soul.owner_id is not None:
            instance.owner_id = soul.owner_id
            await db.flush()

    if llm_client_key is None and create_if_missing and instance.owner_id is not None:
        llm_client_key = await llm_key_svc.ensure_managed_openclaw_key(
            db,
            user_id=instance.owner_id,
            instance_id=instance.id,
            instance_name=instance.name,
        )
        instance.llm_client_key_id = llm_client_key.id
        await db.flush()

    if llm_client_key is None:
        return None
    return llm_key_svc.decrypt_client_key_secret(llm_client_key)


async def build_generated_openclaw_config(
    db: AsyncSession,
    instance: OpenClawInstance,
    core_bridge_ws_url: str,
) -> dict:
    im_list = await model_svc.get_instance_models(db, instance.id)
    skill_result = await db.execute(
        select(InstanceSkill)
        .options(
            selectinload(InstanceSkill.skill),
            selectinload(InstanceSkill.release).selectinload(SkillRelease.artifacts),
        )
        .where(InstanceSkill.instance_id == instance.id)
        .order_by(InstanceSkill.installed_at.desc())
    )
    instance_skills = list(skill_result.scalars().all())
    llm_client_key_secret = None
    if (instance.llm_access_mode or "gateway") == "gateway":
        llm_client_key_secret = await _resolve_instance_llm_client_key_secret(
            db,
            instance,
            create_if_missing=True,
        )
    if (instance.llm_access_mode or "gateway") == "gateway" and not llm_client_key_secret:
        raise RuntimeError("gateway mode requires an instance owner and managed llm client key")
    web_search_config = await org_web_search_svc.resolve_effective_config(
        db,
        getattr(instance, "org_id", None),
    )
    return generate_openclaw_config(
        instance,
        core_bridge_ws_url,
        im_list or None,
        llm_client_key_secret=llm_client_key_secret,
        instance_skills=instance_skills,
        web_search_config=web_search_config,
    )


async def resolve_effective_openclaw_config(
    db: AsyncSession,
    instance: OpenClawInstance,
    core_bridge_ws_url: str,
) -> tuple[str, dict, dict | None, dict]:
    generated_config = await build_generated_openclaw_config(db, instance, core_bridge_ws_url)
    manual_config = config_svc.get_manual_config(instance)
    mode = config_svc.get_config_mode(instance)
    if mode == "manual" and manual_config is not None:
        return "manual", generated_config, manual_config, manual_config
    return "generated", generated_config, manual_config, generated_config


async def resolve_instance_runtime_seed_env(
    db: AsyncSession,
    instance: OpenClawInstance,
    *,
    mode: str,
    generated_config: dict,
    effective_config: dict,
) -> dict[str, str] | None:
    web_search_config = await org_web_search_svc.resolve_effective_config(
        db,
        getattr(instance, "org_id", None),
    )
    web_search_env = org_web_search_svc.build_runtime_env(web_search_config)
    secret_env = secret_env_svc.get_secret_env_values(instance)

    merged_env = dict(web_search_env)
    merged_env.update(secret_env)
    if mode == "manual":
        manual_env = update_manual_secret_env(instance, effective_config, generated_config)
        merged_env.update(manual_env)
    return merged_env or None


def _instance_runtime_paths(base_dir: str, instance_id: uuid.UUID) -> dict[str, str]:
    instance_root = f"{base_dir}/{instance_id}"
    config_dir = f"{instance_root}/config"
    return {
        "instance_root": instance_root,
        "config_dir": config_dir,
        "workspace_dir": f"{instance_root}/workspace",
        "openclaw_json": f"{config_dir}/openclaw.json",
        "plugin_bootstrap_json": f"{config_dir}/openclaw.plugins-bootstrap.json",
        "runtime_env": f"{instance_root}/{RUNTIME_ENV_NAME}",
        "sidecar_env": f"{instance_root}/{SIDECAR_ENV_NAME}",
    }


def _build_channel_plugin_bootstrap_config(
    config: dict,
    *,
    plugin_ids: list[str],
) -> dict:
    bootstrap = deepcopy(config)
    if plugin_ids:
        bootstrap.pop("channels", None)
        bootstrap.pop("plugins", None)
    return bootstrap

def _resolve_required_channel_plugins(config: dict) -> list[tuple[str, str | None]]:
    channels = config.get("channels", {})
    if not isinstance(channels, dict):
        return []
    required: list[tuple[str, str | None]] = []
    if isinstance(channels.get(config_svc.DINGTALK_CONNECTOR_NAME), dict):
        required.append((config_svc.DINGTALK_CONNECTOR_NAME, config_svc.DINGTALK_CONNECTOR_SPEC))
    return required


def _channel_plugin_install_path(plugin_id: str) -> str | None:
    if plugin_id == config_svc.DINGTALK_CONNECTOR_NAME:
        return config_svc.DINGTALK_CONNECTOR_PATH
    return None


async def _remove_channel_plugin_dir_on_ecs(
    db: AsyncSession,
    instance: OpenClawInstance,
    *,
    config_dir: str,
    plugin_id: str,
) -> None:
    if not instance.ecs_id:
        return
    quoted_plugin_dir = shlex.quote(f"{config_dir}/extensions/{plugin_id}")
    cleanup_cmd = f"{SSH_PATH_PREFIX} && rm -rf {quoted_plugin_dir}"
    await _deploy_execute_command(db, instance.ecs_id, cleanup_cmd, timeout=30)


def _build_plugin_cli_container_cmd(
    *,
    config_dir: str,
    runtime_env_path: str,
    plugin_dir: str,
    runtime_image: str,
    cli_args: str,
    bootstrap_config_path: str | None = None,
) -> str:
    quoted_config_dir = shlex.quote(config_dir)
    quoted_runtime_env = shlex.quote(runtime_env_path)
    quoted_plugin_dir = shlex.quote(plugin_dir)
    quoted_image = shlex.quote(runtime_image)
    inner = shlex.quote(f"node openclaw.mjs {cli_args}")
    docker_cmd = (
        f"docker run --rm -e HOME=/home/node --env-file {quoted_runtime_env} -w /app "
        f"-v {quoted_config_dir}:/home/node/.openclaw "
        f"-v {quoted_plugin_dir}:/app/plugins/soul-bridge:ro "
        f"--entrypoint sh {quoted_image} -lc {inner}"
    )
    if not bootstrap_config_path:
        return f"{SSH_PATH_PREFIX} && {docker_cmd}"

    quoted_openclaw_json = shlex.quote(f"{config_dir}/openclaw.json")
    quoted_bootstrap_json = shlex.quote(bootstrap_config_path)
    quoted_backup_json = shlex.quote(f"{config_dir}/openclaw.plugins-live.bak")
    swap_cmd = shlex.quote(
        "\n".join(
            [
                f"orig={quoted_openclaw_json}",
                f"bootstrap={quoted_bootstrap_json}",
                f"backup={quoted_backup_json}",
                "cleanup() {",
                '  if [ -f "$backup" ]; then mv -f "$backup" "$orig"; fi',
                "}",
                "trap cleanup EXIT",
                'rm -f "$backup"',
                'if [ -f "$orig" ]; then cp "$orig" "$backup"; fi',
                'cp "$bootstrap" "$orig"',
                docker_cmd,
            ]
        )
    )
    return f"{SSH_PATH_PREFIX} && sh -lc {swap_cmd}"


async def _write_channel_plugin_bootstrap_config_to_remote(
    db: AsyncSession,
    instance: OpenClawInstance,
    *,
    config: dict,
    config_path: str,
    plugin_ids: list[str],
) -> None:
    bootstrap_config = _build_channel_plugin_bootstrap_config(
        config,
        plugin_ids=plugin_ids,
    )
    temp_paths: list[str] = []
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as handle:
            json.dump(bootstrap_config, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
            _flush_temp_file(handle)
            temp_paths.append(handle.name)
            await _deploy_upload_file(db, instance.ecs_id, handle.name, config_path)
    finally:
        for temp_path in temp_paths:
            if temp_path and os.path.exists(temp_path):
                os.unlink(temp_path)


async def _remove_remote_channel_plugin_bootstrap_config(
    db: AsyncSession,
    instance: OpenClawInstance,
    *,
    config_path: str,
) -> None:
    if not instance.ecs_id:
        return
    quoted_path = shlex.quote(config_path)
    await _deploy_execute_command(
        db,
        instance.ecs_id,
        f"{SSH_PATH_PREFIX} && rm -f {quoted_path}",
        timeout=30,
    )


async def _is_channel_plugin_available_on_ecs(
    db: AsyncSession,
    instance: OpenClawInstance,
    *,
    config_dir: str,
    plugin_id: str,
) -> bool:
    if not instance.ecs_id:
        return False
    quoted_manifest_path = shlex.quote(f"{config_dir}/extensions/{plugin_id}/openclaw.plugin.json")
    probe_cmd = (
        f"{SSH_PATH_PREFIX} && "
        f"test -f {quoted_manifest_path}"
    )
    result = await _deploy_execute_command(db, instance.ecs_id, probe_cmd, timeout=60)
    return result.exit_code == 0


async def ensure_channel_plugins_ready(
    db: AsyncSession,
    instance: OpenClawInstance,
    *,
    config: dict,
    base_dir: str | None = None,
    plugin_dir: str | None = None,
) -> str:
    if not instance.ecs_id:
        return ""

    channels = config.get("channels", {})
    if not isinstance(channels, dict):
        channels = {}

    lines: list[str] = []
    if isinstance(channels.get("feishu"), dict):
        resolved_base_dir = base_dir or await _resolve_base_dir(db, instance.ecs_id)
        paths = _instance_runtime_paths(resolved_base_dir, instance.id)
        await _remove_channel_plugin_dir_on_ecs(
            db,
            instance,
            config_dir=paths["config_dir"],
            plugin_id=config_svc.FEISHU_PLUGIN_ID,
        )
        lines.append("feishu: bundled")

    required_plugins = _resolve_required_channel_plugins(config)
    if not required_plugins:
        return "\n".join(lines) if lines else "no channel plugins required"

    resolved_base_dir = base_dir or await _resolve_base_dir(db, instance.ecs_id)
    paths = _instance_runtime_paths(resolved_base_dir, instance.id)
    config_dir = paths["config_dir"]
    runtime_env_path = paths["runtime_env"]
    bootstrap_config_path = paths["plugin_bootstrap_json"]
    if plugin_dir is None:
        is_local = await _is_local_ecs(db, instance.ecs_id)
        plugin_dir = await _resolve_plugin_dir(db, instance.ecs_id, is_local)
    runtime_image = _resolve_instance_image_ref(instance)

    await _write_channel_plugin_bootstrap_config_to_remote(
        db,
        instance,
        config=config,
        config_path=bootstrap_config_path,
        plugin_ids=[plugin_id for plugin_id, _ in required_plugins],
    )
    try:
        for plugin_id, plugin_spec in required_plugins:
            available = await _is_channel_plugin_available_on_ecs(
                db,
                instance,
                config_dir=config_dir,
                plugin_id=plugin_id,
            )
            if available:
                lines.append(f"{plugin_id}: available")
                continue

            install_cmd = _build_plugin_cli_container_cmd(
                config_dir=config_dir,
                runtime_env_path=runtime_env_path,
                plugin_dir=plugin_dir,
                runtime_image=runtime_image,
                cli_args=f"plugins install --pin {plugin_spec}",
                bootstrap_config_path=bootstrap_config_path,
            )
            result = await _deploy_execute_command(db, instance.ecs_id, install_cmd, timeout=300)
            output = (result.stdout or "") + (result.stderr or "")
            lines.append(f"{plugin_id}: install attempted")
            if result.exit_code != 0:
                install_path = _channel_plugin_install_path(plugin_id)
                if install_path and "plugin already exists:" in output:
                    await _remove_channel_plugin_dir_on_ecs(
                        db,
                        instance,
                        config_dir=config_dir,
                        plugin_id=plugin_id,
                    )
                    retry = await _deploy_execute_command(db, instance.ecs_id, install_cmd, timeout=300)
                    retry_output = (retry.stdout or "") + (retry.stderr or "")
                    lines.append(f"{plugin_id}: install retried after cleanup")
                    if retry.exit_code == 0:
                        output = retry_output
                    else:
                        raise RuntimeError(f"install plugin {plugin_id} failed: {(retry_output or '').strip()[:500]}")
                else:
                    raise RuntimeError(f"install plugin {plugin_id} failed: {(output or '').strip()[:500]}")

            available = await _is_channel_plugin_available_on_ecs(
                db,
                instance,
                config_dir=config_dir,
                plugin_id=plugin_id,
            )
            if not available:
                raise RuntimeError(f"plugin {plugin_id} is still unavailable after install")
            lines.append(f"{plugin_id}: installed")
    finally:
        await _remove_remote_channel_plugin_bootstrap_config(
            db,
            instance,
            config_path=bootstrap_config_path,
        )

    return "\n".join(lines)


async def _write_instance_runtime_files_to_remote(
    db: AsyncSession,
    instance: OpenClawInstance,
    config: dict,
    mode: str,
    *,
    sidecar_env: dict[str, str] | None = None,
    seed_runtime_env: dict[str, str] | None = None,
) -> tuple[str | None, str | None]:
    if not instance.ecs_id:
        return None, "instance has no ECS assigned"

    base_dir = await _resolve_base_dir(db, instance.ecs_id)
    paths = _instance_runtime_paths(base_dir, instance.id)
    runtime_config, runtime_env = _build_runtime_config_artifacts(
        instance,
        config,
        mode,
        seed_runtime_env=seed_runtime_env,
    )
    remote_path = paths["openclaw_json"]

    quoted_instance_root = shlex.quote(paths["instance_root"])
    quoted_config_dir = shlex.quote(paths["config_dir"])
    quoted_workspace_dir = shlex.quote(paths["workspace_dir"])
    quoted_remote_path = shlex.quote(remote_path)
    quoted_runtime_env = shlex.quote(paths["runtime_env"])
    quoted_sidecar_env = shlex.quote(paths["sidecar_env"])

    prep_parts = [
        f"{SSH_PATH_PREFIX}",
        f"mkdir -p {quoted_config_dir}",
        f"mkdir -p {quoted_workspace_dir}",
        f"touch {quoted_remote_path}",
        f"touch {quoted_runtime_env}",
    ]
    if sidecar_env is not None:
        prep_parts.append(f"touch {quoted_sidecar_env}")
    prep = await _deploy_execute_command(
        db,
        instance.ecs_id,
        " && ".join(prep_parts),
        timeout=20,
    )
    if prep.exit_code != 0:
        return remote_path, prep.stderr.strip() or prep.stdout.strip() or "prepare remote runtime files failed"

    temp_paths: list[str] = []
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as handle:
            json.dump(runtime_config, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
            _flush_temp_file(handle)
            temp_paths.append(handle.name)
            await _deploy_upload_file(db, instance.ecs_id, handle.name, remote_path)

        with tempfile.NamedTemporaryFile("w", suffix=".env", delete=False, encoding="utf-8") as handle:
            handle.write(_render_env_file(runtime_env))
            _flush_temp_file(handle)
            temp_paths.append(handle.name)
            await _deploy_upload_file(db, instance.ecs_id, handle.name, paths["runtime_env"])

        if sidecar_env is not None:
            with tempfile.NamedTemporaryFile("w", suffix=".env", delete=False, encoding="utf-8") as handle:
                handle.write(_render_env_file(sidecar_env))
                _flush_temp_file(handle)
                temp_paths.append(handle.name)
                await _deploy_upload_file(db, instance.ecs_id, handle.name, paths["sidecar_env"])

        finalize_parts = [
            f"{SSH_PATH_PREFIX}",
            "OWNER_UID=$(id -u)",
            "OWNER_GID=$(id -g)",
            f"chown \"$OWNER_UID:$OWNER_GID\" {quoted_instance_root} 2>/dev/null || true",
            f"chown \"$OWNER_UID:$OWNER_GID\" {quoted_runtime_env} 2>/dev/null || true",
            f"chown -R 1000:1000 {quoted_config_dir} {quoted_workspace_dir} 2>/dev/null || true",
            f"chmod 700 {quoted_instance_root} 2>/dev/null || true",
            f"chmod 700 {quoted_config_dir} 2>/dev/null || true",
            f"chmod 700 {quoted_workspace_dir} 2>/dev/null || true",
            f"chmod 600 {quoted_remote_path} 2>/dev/null || true",
            f"chmod 600 {quoted_runtime_env} 2>/dev/null || true",
        ]
        if sidecar_env is not None:
            finalize_parts.append(f"chown \"$OWNER_UID:$OWNER_GID\" {quoted_sidecar_env} 2>/dev/null || true")
            finalize_parts.append(f"chmod 600 {quoted_sidecar_env} 2>/dev/null || true")
        finalize = await _deploy_execute_command(
            db,
            instance.ecs_id,
            " && ".join(finalize_parts),
            timeout=20,
        )
        if finalize.exit_code != 0:
            return remote_path, finalize.stderr.strip() or finalize.stdout.strip() or "finalize remote runtime files failed"
    except Exception as exc:
        return remote_path, str(exc)
    finally:
        for temp_path in temp_paths:
            if temp_path and os.path.exists(temp_path):
                os.unlink(temp_path)

    return remote_path, None


async def sync_effective_openclaw_config_to_remote(
    db: AsyncSession,
    instance: OpenClawInstance,
    config: dict,
    *,
    seed_runtime_env: dict[str, str] | None = None,
    ensure_plugins: bool = False,
) -> tuple[str | None, str | None]:
    remote_path, remote_error = await _write_instance_runtime_files_to_remote(
        db,
        instance,
        config,
        config_svc.get_config_mode(instance),
        seed_runtime_env=seed_runtime_env,
    )
    if remote_path and not remote_error and ensure_plugins:
        try:
            await ensure_channel_plugins_ready(db, instance, config=config)
        except Exception as exc:
            remote_error = str(exc)
    if (instance.llm_access_mode or "gateway") == "gateway":
        instance.llm_last_synced_at = datetime.now(timezone.utc)
        instance.llm_sync_error = remote_error
        await db.flush()
    return remote_path, remote_error


# ── Deployment ───────────────────────────────────────────────────


async def _is_local_ecs(db: AsyncSession, ecs_id: uuid.UUID) -> bool:
    """Check whether the ECS points to the local machine."""
    ecs = await ecs_svc.get_ecs(db, ecs_id)
    return (ecs.ssh_host or "").lower() in LOCAL_HOSTS if ecs else False


def _resolve_local_plugin_build_dir() -> Path | None:
    from app.config import settings as app_settings

    candidates: list[Path] = []
    configured = str(app_settings.plugin_dir or "").strip()
    if configured:
        candidates.append(Path(configured))

    default_dir = Path(__file__).resolve().parents[3] / "soul-bridge-plugin" / "dist"
    try:
        default_resolved = default_dir.resolve()
    except OSError:
        default_resolved = default_dir
    if all(
        (candidate.resolve() if candidate.exists() else candidate) != default_resolved
        for candidate in candidates
    ):
        candidates.append(default_dir)

    for plugin_dir in candidates:
        if not plugin_dir.is_dir():
            continue
        if not (plugin_dir / "index.js").exists():
            continue
        if not (plugin_dir / "openclaw.plugin.json").exists():
            continue
        return plugin_dir
    return None


async def _sync_remote_plugin_dir(
    db: AsyncSession,
    ecs_id: uuid.UUID,
    local_plugin_dir: Path,
) -> str:
    remote_parent = DEFAULT_PLUGIN_DIR
    remote_dir = f"{remote_parent}/{local_plugin_dir.name}"
    sync_cmd = (
        f"{SSH_PATH_PREFIX} && "
        f"mkdir -p {shlex.quote(remote_parent)} && "
        f"rm -rf {shlex.quote(remote_dir)}"
    )
    await _deploy_execute_command(db, ecs_id, sync_cmd, timeout=30)
    await _deploy_upload_directory(db, ecs_id, str(local_plugin_dir), remote_parent)
    logger.info("[deploy] refreshed remote plugin dir %s from %s", remote_dir, local_plugin_dir)
    return remote_dir


async def _resolve_plugin_dir(db: AsyncSession, ecs_id: uuid.UUID, is_local: bool) -> str:
    """Resolve plugin directory on the target ECS.

    For local ECS: use settings.plugin_dir (host path mounted via Docker Desktop).
    For remote ECS: always refresh the staged plugin build when available so
    redeploys pick up the latest bridge-plugin code; otherwise fall back to an
    existing well-known path.
    """
    local_plugin_dir = _resolve_local_plugin_build_dir()
    if is_local and local_plugin_dir is not None:
        return str(local_plugin_dir)
    if is_local:
        raise RuntimeError(
            "local soul-bridge plugin build not found; expected soul-bridge-plugin/dist with index.js and openclaw.plugin.json"
        )
    if not is_local and local_plugin_dir is not None:
        return await _sync_remote_plugin_dir(db, ecs_id, local_plugin_dir)

    candidates = [
        DEFAULT_PLUGIN_DIR,
        f"{DEFAULT_PLUGIN_DIR}/dist",
        "/root/soul-bridge-plugin/dist",
    ]

    for candidate in candidates:
        probe = await _deploy_execute_command(
            db, ecs_id,
            f'{SSH_PATH_PREFIX} && eval D="{candidate}" && test -f "$D/openclaw.plugin.json" && test -f "$D/index.js" && echo "$D"',
            timeout=10,
        )
        if probe.exit_code == 0 and probe.stdout.strip():
            return probe.stdout.strip()

    return DEFAULT_PLUGIN_DIR


async def _resolve_base_dir(db: AsyncSession, ecs_id: uuid.UUID) -> str:
    """Probe ECS to determine writable base directory.

    Prefers /opt/soulstore/instances (server convention); falls back to
    $HOME/.soulstore/instances for non-root users.
    """
    probe = await _deploy_execute_command(
        db, ecs_id,
        f"{SSH_PATH_PREFIX} && mkdir -p {DEFAULT_BASE_DIR} 2>/dev/null && echo OK",
        timeout=10,
    )
    if probe.exit_code == 0 and "OK" in probe.stdout:
        return DEFAULT_BASE_DIR
    fallback = await _deploy_execute_command(
        db, ecs_id,
        f'{SSH_PATH_PREFIX} && eval DIR="{FALLBACK_BASE_DIR}" && mkdir -p "$DIR" && echo "$DIR"',
        timeout=10,
    )
    if fallback.exit_code == 0 and fallback.stdout.strip():
        return fallback.stdout.strip()
    return DEFAULT_BASE_DIR


def _select_main_skill_artifact(release: SkillRelease):
    for artifact in release.artifacts or []:
        if str(getattr(artifact, "artifact_type", "") or "").strip() == "main_bundle":
            return artifact
    raise RuntimeError(
        f"skill release {getattr(release, 'id', 'unknown')} is missing a main bundle artifact"
    )


def _load_skill_release_bundle_bytes(release: SkillRelease) -> bytes:
    from app.services import skill_storage_service

    artifact = _select_main_skill_artifact(release)
    if getattr(artifact, "storage_backend", "") == "local":
        return skill_storage_service.open_local_artifact(artifact).read_bytes()

    download_url = skill_storage_service.generate_download_url(artifact)
    if not download_url:
        raise RuntimeError("skill release bundle is not available for download")

    with urllib_request.urlopen(download_url, timeout=60) as response:
        return response.read()


def _build_skill_workspace_archive(release: SkillRelease, slug: str) -> Path:
    from app.services import skill_bundle_service

    bundle_bytes = _load_skill_release_bundle_bytes(release)
    parsed = skill_bundle_service.parse_bundle_archive(
        filename=f"{slug or 'skill'}.zip",
        body=bundle_bytes,
    )

    fd, archive_path = tempfile.mkstemp(
        suffix=".tar.gz",
        prefix=f"skill-{(slug or 'skill')[:32]}-",
    )
    os.close(fd)
    with tarfile.open(archive_path, "w:gz") as tar:
        root = str(slug or "").strip() or "skill"
        entries: list[tuple[str, bytes]] = [("SKILL.md", parsed.skill_content.encode("utf-8"))]
        entries.extend((bundle_file.path, bundle_file.body) for bundle_file in parsed.bundle_files)
        for relative_path, body in sorted(entries, key=lambda item: item[0]):
            normalized = str(relative_path or "").strip().lstrip("/")
            if not normalized:
                continue
            tar_info = tarfile.TarInfo(name=f"{root}/{normalized}")
            tar_info.size = len(body)
            tar_info.mode = 0o644
            tar.addfile(tar_info, io.BytesIO(body))
    return Path(archive_path)


async def sync_instance_skill_to_workspace(
    db: AsyncSession,
    instance: OpenClawInstance,
    *,
    slug: str,
    release: SkillRelease,
) -> str:
    normalized_slug = str(slug or "").strip()
    if not normalized_slug:
        raise RuntimeError("skill slug is required for workspace sync")

    base_dir = await _resolve_base_dir(db, instance.ecs_id)
    archive_path = _build_skill_workspace_archive(release, normalized_slug)
    remote_tmp = f"/tmp/skill-{uuid.uuid4().hex[:12]}.tar.gz"
    workspace_skills_dir = f"{base_dir}/{instance.id}/workspace/skills"
    skill_dir = f"{workspace_skills_dir}/{normalized_slug}"
    try:
        await _deploy_upload_file(db, instance.ecs_id, str(archive_path), remote_tmp)
        sync_cmd = (
            f"{SSH_PATH_PREFIX} && "
            f"mkdir -p {shlex.quote(workspace_skills_dir)} && "
            f"rm -rf {shlex.quote(skill_dir)} && "
            f"tar -xzf {shlex.quote(remote_tmp)} -C {shlex.quote(workspace_skills_dir)} && "
            f"rm -f {shlex.quote(remote_tmp)} && "
            f"(chown -R 1000:1000 {shlex.quote(skill_dir)} 2>/dev/null || true)"
        )
        result = await _deploy_execute_command(db, instance.ecs_id, sync_cmd, timeout=120)
    finally:
        try:
            archive_path.unlink()
        except FileNotFoundError:
            pass

    if result.exit_code != 0:
        raise RuntimeError(f"skill workspace sync failed for {normalized_slug}: {result.stderr[-300:]}")
    return skill_dir


async def remove_instance_skill_from_workspace(
    db: AsyncSession,
    instance: OpenClawInstance,
    *,
    slug: str,
) -> str:
    normalized_slug = str(slug or "").strip()
    if not normalized_slug:
        raise RuntimeError("skill slug is required for workspace cleanup")

    base_dir = await _resolve_base_dir(db, instance.ecs_id)
    skill_dir = f"{base_dir}/{instance.id}/workspace/skills/{normalized_slug}"
    cleanup_cmd = (
        f"{SSH_PATH_PREFIX} && rm -rf {shlex.quote(skill_dir)}"
    )
    result = await _deploy_execute_command(db, instance.ecs_id, cleanup_cmd, timeout=30)
    if result.exit_code != 0:
        raise RuntimeError(f"skill workspace cleanup failed for {normalized_slug}: {result.stderr[-300:]}")
    return skill_dir


async def sync_enabled_instance_skills_to_workspace(
    db: AsyncSession,
    instance: OpenClawInstance,
) -> list[str]:
    result = await db.execute(
        select(InstanceSkill)
        .options(
            selectinload(InstanceSkill.skill),
            selectinload(InstanceSkill.release).selectinload(SkillRelease.artifacts),
        )
        .where(InstanceSkill.instance_id == instance.id)
        .order_by(InstanceSkill.installed_at.desc())
    )
    installs = list(result.scalars().all())
    await _commit_deploy_checkpoint(db)

    synced_paths: list[str] = []
    for inst_skill in installs:
        skill = getattr(inst_skill, "skill", None)
        slug = str(getattr(skill, "slug", "") or "").strip()
        if not slug:
            continue
        if inst_skill.enabled and inst_skill.release is not None:
            synced_paths.append(
                await sync_instance_skill_to_workspace(
                    db,
                    instance,
                    slug=slug,
                    release=inst_skill.release,
                )
            )
        else:
            await remove_instance_skill_from_workspace(db, instance, slug=slug)
    return synced_paths


async def _ensure_openclaw_image_on_ecs(
    db: AsyncSession,
    ecs_id: uuid.UUID,
    image,
) -> None:
    if not image or image.source_type == "registry":
        return

    remote_tmp = f"/tmp/openclaw-image-{uuid.uuid4().hex[:12]}.tar"
    quoted_tmp = shlex.quote(remote_tmp)

    if image.source_type == "uploaded_archive":
        if not image.stored_path:
            raise RuntimeError("image archive path is missing")
        local_path = image_svc.resolve_archive_path(image.stored_path)
        if not local_path.exists():
            raise RuntimeError(f"image archive not found on core: {image.stored_path}")
        await _deploy_upload_file(db, ecs_id, str(local_path), remote_tmp)
        load = await _deploy_execute_command(
            db,
            ecs_id,
            f"{SSH_PATH_PREFIX} && docker load -i {quoted_tmp} && rm -f {quoted_tmp}",
            timeout=300,
        )
        if load.exit_code != 0:
            raise RuntimeError(f"docker load failed: {load.stderr[-300:]}")
        return

    if image.source_type == "remote_archive":
        if not image.archive_url:
            raise RuntimeError("remote archive url is missing")
        quoted_url = shlex.quote(image.archive_url)
        load = await _deploy_execute_command(
            db,
            ecs_id,
            (
                f"{SSH_PATH_PREFIX} && "
                f"rm -f {quoted_tmp} && "
                f"if command -v curl >/dev/null 2>&1; then "
                f"curl -fsSL {quoted_url} -o {quoted_tmp}; "
                f"else wget -qO {quoted_tmp} {quoted_url}; fi && "
                f"docker load -i {quoted_tmp} && rm -f {quoted_tmp}"
            ),
            timeout=600,
        )
        if load.exit_code != 0:
            raise RuntimeError(f"remote archive load failed: {load.stderr[-300:]}")
        return

    raise RuntimeError(f"unsupported image source type: {image.source_type}")


async def _inject_soul_to_workspace(
    db: AsyncSession,
    instance: OpenClawInstance,
    base_dir: str,
    *,
    overwrite_existing: bool = True,
) -> bool:
    """Write Soul content as .md files into the instance workspace directory.

    All files are written in a single SSH connection via base64-encoded content
    to avoid heredoc escaping issues and minimize round-trips. When
    ``overwrite_existing`` is false, existing workspace files are preserved and
    only missing files are seeded from Core. When ``overwrite_existing`` is
    true, empty soul fields truncate the corresponding workspace files so stale
    content from the previously bound soul is removed.
    """
    if not instance.soul_id:
        return True
    soul = await soul_service.get_soul(db, instance.soul_id)
    if not soul:
        logger.warning(f"[deploy] soul {instance.soul_id} not found for instance {instance.id}")
        return False
    await _commit_deploy_checkpoint(db)

    import base64

    workspace = f"{base_dir}/{instance.id}/workspace"
    quoted_workspace = shlex.quote(workspace)
    # Build a single shell script that writes all managed Soul files at once.
    parts: list[str] = [f"mkdir -p {quoted_workspace}"]
    for field, filename in SOUL_FIELD_FILE_MAP.items():
        content = getattr(soul, field, "") or ""
        target_path = shlex.quote(f"{workspace}/{filename}")
        if overwrite_existing:
            if content.strip():
                b64 = base64.b64encode(content.encode("utf-8")).decode()
                parts.append(f"echo '{b64}' | base64 -d > {target_path}")
            else:
                parts.append(f": > {target_path}")
        else:
            if not content.strip():
                continue
            b64 = base64.b64encode(content.encode("utf-8")).decode()
            write_cmd = f"echo '{b64}' | base64 -d > {target_path}"
            parts.append(f"test -e {target_path} || ({write_cmd})")

    if len(parts) == 1:
        return True
    full_cmd = f"{SSH_PATH_PREFIX} && " + " && ".join(parts)
    result = await _deploy_execute_command(db, instance.ecs_id, full_cmd, timeout=30)
    if result.exit_code != 0:
        logger.warning(f"[deploy] inject soul failed: {result.stderr[:200]}")
        return False
    else:
        logger.info(f"[deploy] injected soul {soul.name} into workspace for instance {instance.id}")
        return True


async def sync_soul_to_instances(db: AsyncSession, soul_id: uuid.UUID) -> int:
    """Sync Soul content to all online instances bound to this Soul.

    Returns number of instances synced.
    """
    instances = await oc_svc.list_openclaw_instances(db, limit=200)
    synced = 0
    for inst in instances:
        if inst.soul_id != soul_id or inst.deploy_status != "online":
            continue
        # Instances with a soul-agent sidecar will pull changes automatically
        # via their poll loop — no need for SSH injection.
        if inst.soul_agent_container_name:
            synced += 1
            continue
        try:
            base_dir = await _resolve_base_dir(db, inst.ecs_id)
            await _inject_soul_to_workspace(db, inst, base_dir)
            chown_cmd = f"{SSH_PATH_PREFIX} && chown -R 1000:1000 {base_dir}/{inst.id}/workspace 2>/dev/null || true"
            await _deploy_execute_command(db, inst.ecs_id, chown_cmd, timeout=10)
            synced += 1
        except Exception as e:
            logger.error(f"[sync] failed to sync soul to instance {inst.id}: {e}")
    return synced


async def deploy_instance(
    db: AsyncSession,
    instance: OpenClawInstance,
    core_bridge_ws_url: str,
) -> bool:
    """部署单个 OpenClaw 实例到其所在的 ECS。"""
    if not instance.ecs_id:
        logger.error(f"[deploy] instance {instance.id} has no ecs_id")
        return False

    deploy_log = await _create_deploy_log(db, instance.id, "deploy")
    await _commit_deploy_checkpoint(db)
    log_parts: list[str] = []
    try:
        inst_id = str(instance.id)
        inst_short = _short_id(instance.id)

        is_local = await _is_local_ecs(db, instance.ecs_id)
        base_dir = await _resolve_base_dir(db, instance.ecs_id)
        plugin_dir = await _resolve_plugin_dir(db, instance.ecs_id, is_local)

        from app.config import settings as app_settings
        if app_settings.bridge_ws_url_public and (
            not is_local or _bridge_url_requires_external_access(core_bridge_ws_url)
        ):
            actual_bridge_url = app_settings.bridge_ws_url_public
        else:
            actual_bridge_url = core_bridge_ws_url
            if is_local:
                actual_bridge_url = _normalize_bridge_ws_url_for_local_ecs(actual_bridge_url)
        runtime_platform = (
            str(app_settings.openclaw_local_runtime_platform or "").strip()
            if is_local
            else ""
        )

        logger.info(
            f"[deploy] is_local={is_local}, base_dir={base_dir}, plugin_dir={plugin_dir}, "
            f"bridge_url={actual_bridge_url}, runtime_platform={runtime_platform or '-'}"
        )
        await _commit_deploy_checkpoint(db)

        # 0. Ensure selected OpenClaw image is available on the target ECS when using archive sources
        try:
            runtime_image_ref = _resolve_instance_image_ref(instance)
            await _ensure_registry_login_on_ecs(db, instance.ecs_id, runtime_image_ref)
            await _ensure_openclaw_image_on_ecs(db, instance.ecs_id, instance.image)
        except Exception as e:
            logger.error(f"[deploy] openclaw image prepare failed: {e}")
            instance.health = {"error": f"Image prepare failed: {e}"}
            await oc_svc.update_deploy_status(db, instance, "failed")
            await _finish_deploy_log(db, deploy_log, False, f"=== image-prepare ===\n{e}")
            return False

        # ── soul-agent sidecar token / container name ─────────────────────────
        soul_agent_tokens: dict[uuid.UUID, str] = {}
        if instance.soul_id:
            # Always (re)create a real API key so the sidecar can authenticate via
            # Bearer token against the standard apikey endpoint.
            ecs = await ecs_svc.get_ecs(db, instance.ecs_id)
            owner_id = await _resolve_soul_agent_owner_id(
                db,
                instance,
                ecs_owner_id=ecs.owner_id if ecs else None,
            )

            # Delete the old API key on redeploy to avoid accumulation
            await _delete_soul_agent_apikey_if_present(db, instance.soul_agent_token)

            if owner_id:
                ak_name = f"soul-agent-{_inst_short_id(instance.id)}"
                apikey, raw_key = await apikey_service.create_apikey(
                    db, owner_id, ApiKeyCreate(name=ak_name, permissions=[])
                )
                token_json = json.dumps({"id": str(apikey.id), "key": raw_key})
                instance.soul_agent_token = encrypt_credential(token_json)
                soul_agent_tokens[instance.id] = raw_key
            else:
                # Fallback: no owner found (shouldn't happen), skip sidecar
                logger.warning(
                    f"[deploy] cannot create soul-agent apikey: instance {instance.id} has no resolvable owner"
                )

            container_name = f"soul-agent-{_inst_short_id(instance.id)}"
            instance.soul_agent_container_name = container_name
            await db.flush()
            await _commit_deploy_checkpoint(db)

        # Determine Core HTTP URL for sidecar
        if app_settings.core_url_for_sidecar:
            core_url = app_settings.core_url_for_sidecar
        elif app_settings.bridge_ws_url_public and (
            not is_local or _bridge_url_requires_external_access(app_settings.bridge_ws_url)
        ):
            core_url = _derive_core_url(app_settings.bridge_ws_url_public)
        else:
            core_url = _derive_core_url(actual_bridge_url)

        # 1. Generate configs for all instances on this ECS so the compose file can
        # reference per-instance env files without tripping on missing paths.
        all_instances = await oc_svc.list_openclaw_instances(db, ecs_id=instance.ecs_id, limit=100)

        # Collect soul_agent_tokens for all instances on this ECS (so re-deploys don't reset them)
        for inst in all_instances:
            if inst.id not in soul_agent_tokens and inst.soul_id and inst.soul_agent_token:
                _, raw_key = _decode_soul_agent_token(inst.soul_agent_token)
                soul_agent_tokens[inst.id] = raw_key

        effective_configs: dict[uuid.UUID, tuple[str, dict]] = {}
        for inst in all_instances:
            mode, generated_config, _, effective_config = await resolve_effective_openclaw_config(db, inst, actual_bridge_url)
            seed_runtime_env = await resolve_instance_runtime_seed_env(
                db,
                inst,
                mode=mode,
                generated_config=generated_config,
                effective_config=effective_config,
            )
            effective_configs[inst.id] = (mode, effective_config)
            sidecar_env = _build_sidecar_runtime_env(inst, soul_agent_tokens.get(inst.id, ""), core_url)
            await _commit_deploy_checkpoint(db)
            remote_path, remote_error = await _write_instance_runtime_files_to_remote(
                db,
                inst,
                effective_config,
                mode,
                sidecar_env=sidecar_env,
                seed_runtime_env=seed_runtime_env,
            )
            if (inst.llm_access_mode or "gateway") == "gateway":
                inst.llm_last_synced_at = datetime.now(timezone.utc)
                inst.llm_sync_error = remote_error
                await db.flush()
            if remote_error:
                logger.error(f"[deploy] runtime file sync failed for {inst.id}: {remote_error}")
                instance.health = {"error": f"Runtime file sync failed: {remote_error[:500]}"}
                await oc_svc.update_deploy_status(db, instance, "failed")
                log_parts.append(f"=== sync-runtime:{inst.id} ===\npath={remote_path or '-'}\n{remote_error}")
                await _finish_deploy_log(db, deploy_log, False, "\n".join(log_parts))
                return False
            log_parts.append(f"=== sync-runtime:{inst.id} ===\npath={remote_path}")
            await _commit_deploy_checkpoint(db)

        openclaw_mode, openclaw_config = effective_configs.get(instance.id, ("generated", {}))
        await _commit_deploy_checkpoint(db)

        try:
            plugin_log = await ensure_channel_plugins_ready(
                db,
                instance,
                config=openclaw_config,
                base_dir=base_dir,
                plugin_dir=plugin_dir,
            )
            log_parts.append(f"=== ensure-channel-plugins ===\n{plugin_log}")
        except Exception as e:
            logger.error(f"[deploy] channel plugin prepare failed: {e}")
            instance.health = {"error": f"Channel plugin prepare failed: {str(e)[:500]}"}
            await oc_svc.update_deploy_status(db, instance, "failed")
            await _finish_deploy_log(db, deploy_log, False, "\n".join(log_parts + [f"=== ensure-channel-plugins ===\n{e}"]))
            return False

        # Preserve runtime edits by default, but after a Soul rebind we need one
        # forced overwrite so the workspace matches the newly bound Soul.
        overwrite_soul_files = config_svc.should_force_workspace_soul_overwrite(instance)
        injected = await _inject_soul_to_workspace(
            db,
            instance,
            base_dir,
            overwrite_existing=overwrite_soul_files,
        )
        if overwrite_soul_files and injected:
            config_svc.clear_workspace_soul_rebind_pending(instance)
            await db.flush()
            await _commit_deploy_checkpoint(db)
        try:
            synced_skill_paths = await sync_enabled_instance_skills_to_workspace(db, instance)
            if synced_skill_paths:
                log_parts.append(
                    "=== sync-workspace-skills ===\n" + "\n".join(sorted(synced_skill_paths))
                )
        except Exception as e:
            logger.error(f"[deploy] workspace skill sync failed: {e}")
            instance.health = {"error": f"Workspace skill sync failed: {str(e)[:500]}"}
            await oc_svc.update_deploy_status(db, instance, "failed")
            await _finish_deploy_log(
                db,
                deploy_log,
                False,
                "\n".join(log_parts + [f"=== sync-workspace-skills ===\n{e}"]),
            )
            return False
        await _commit_deploy_checkpoint(db)
        await _deploy_execute_command(
            db,
            instance.ecs_id,
            f"{SSH_PATH_PREFIX} && chown -R 1000:1000 {base_dir}/{inst_id}/workspace 2>/dev/null || true && chmod 700 {base_dir}/{inst_id}/workspace 2>/dev/null || true",
            timeout=10,
        )

        # 3. Generate compose for all instances on this ECS

        compose_content = generate_compose(
            all_instances,
            instance.ecs_id,
            base_dir=base_dir,
            plugin_dir=plugin_dir,
            soul_agent_tokens=soul_agent_tokens,
            core_url_for_sidecar=core_url,
            runtime_platform=runtime_platform or None,
        )
        compose_hash = hashlib.sha256(compose_content.encode()).hexdigest()[:16]

        compose_file = f"{base_dir}/docker-compose-{_short_id(instance.ecs_id)}.yml"
        write_compose_cmd = (
            f"{SSH_PATH_PREFIX} && "
            f"cat > {compose_file} << 'EOFCOMPOSE'\n"
            f"{compose_content}\nEOFCOMPOSE"
        )
        await _commit_deploy_checkpoint(db)
        result = await _deploy_execute_command(db, instance.ecs_id, write_compose_cmd, timeout=30)
        log_parts.append(f"=== write-compose ===\n{result.stdout}{result.stderr}")
        if result.exit_code != 0:
            logger.error(f"[deploy] write compose failed: {result.stderr}")
            instance.health = {"error": f"Write compose failed: {result.stderr[:500]}"}
            await oc_svc.update_deploy_status(db, instance, "failed")
            await _finish_deploy_log(db, deploy_log, False, "\n".join(log_parts))
            return False

        # 3.5. Ensure soul-agent image is on the ECS (build locally + transfer if needed)
        if all_instances:
            try:
                await _commit_deploy_checkpoint(db)
                await _ensure_soul_agent_image_on_ecs(db, instance.ecs_id, is_local)
            except Exception as e:
                logger.error(f"[deploy] soul-agent image prepare failed: {e}")
                instance.health = {"error": f"Soul-agent image prepare failed: {str(e)[:500]}"}
                await oc_svc.update_deploy_status(db, instance, "failed")
                await _finish_deploy_log(db, deploy_log, False, "\n".join(log_parts + [f"=== soul-agent-image ===\n{e}"]))
                return False

        # 4. Start container（--remove-orphans：顺带停止并移除已从 compose 中删除的 service）
        services_to_start = [f"openclaw-{inst_short}", f"soul-agent-{_inst_short_id(instance.id)}"]
        start_cmd = (
            f"{SSH_PATH_PREFIX} && docker compose -f {compose_file} up -d --force-recreate --remove-orphans "
            + " ".join(services_to_start)
        )

        await _commit_deploy_checkpoint(db)
        result = await _deploy_execute_command(db, instance.ecs_id, start_cmd, timeout=120)
        log_parts.append(f"=== docker-compose-up ===\n{result.stdout}{result.stderr}")
        if result.exit_code != 0:
            logger.error(f"[deploy] docker compose up failed: {result.stderr}")
            instance.health = {"error": f"Docker start failed: {result.stderr[:500]}"}
            await oc_svc.update_deploy_status(db, instance, "failed")
            await _finish_deploy_log(db, deploy_log, False, "\n".join(log_parts))
            return False

        # 5. Update status
        instance.deploy_status = "deployed"
        instance.docker_compose_hash = compose_hash
        instance.deployed_at = datetime.now(timezone.utc)
        instance.openclaw_config = build_redacted_config_view(instance, openclaw_config, openclaw_mode)
        instance.health = {"status": "starting"}
        await db.flush()

        await _finish_deploy_log(db, deploy_log, True, "\n".join(log_parts))
        logger.info(f"[deploy] instance {inst_id} deployed successfully (base_dir={base_dir})")
        return True
    except Exception as e:
        logger.exception("[deploy] unexpected deploy error for instance %s", instance.id)
        instance.health = {"error": f"Deploy crashed: {str(e)[:500]}"}
        await oc_svc.update_deploy_status(db, instance, "failed")
        log_parts.append(f"=== unexpected-error ===\n{e}")
        await _finish_deploy_log(db, deploy_log, False, "\n".join(log_parts))
        return False


async def _find_compose_file(db: AsyncSession, ecs_id: uuid.UUID) -> str:
    """Locate the docker-compose file on the ECS."""
    ecs_short = _short_id(ecs_id)
    for base in (DEFAULT_BASE_DIR, FALLBACK_BASE_DIR):
        probe = await _deploy_execute_command(
            db, ecs_id,
            f'{SSH_PATH_PREFIX} && eval F="{base}/docker-compose-{ecs_short}.yml" && test -f "$F" && echo "$F"',
            timeout=10,
        )
        if probe.exit_code == 0 and probe.stdout.strip():
            return probe.stdout.strip()
    return f"{DEFAULT_BASE_DIR}/docker-compose-{ecs_short}.yml"


async def stop_instance(db: AsyncSession, instance: OpenClawInstance) -> bool:
    if not instance.ecs_id:
        return False
    deploy_log = await _create_deploy_log(db, instance.id, "stop")
    inst_short = _short_id(instance.id)
    compose_file = await _find_compose_file(db, instance.ecs_id)
    cmd = f"{SSH_PATH_PREFIX} && docker compose -f {compose_file} stop openclaw-{inst_short}"

    result = await _deploy_execute_command(db, instance.ecs_id, cmd, timeout=60)
    log_text = result.stdout + result.stderr
    if result.exit_code != 0:
        logger.error(f"[deploy] stop failed: {result.stderr}")
        await _finish_deploy_log(db, deploy_log, False, log_text)
        return False

    instance.deploy_status = "stopped"
    instance.health = {"status": "stopped"}
    instance.bridge_connected = False
    await db.flush()
    await _finish_deploy_log(db, deploy_log, True, log_text)
    return True


async def teardown_instance(db: AsyncSession, instance: OpenClawInstance) -> None:
    """删除前在 ECS 上停止并移除容器，避免删除实例后容器仍在运行。不写库。"""
    if not instance.ecs_id:
        return
    inst_short = _short_id(instance.id)
    compose_file = await _find_compose_file(db, instance.ecs_id)
    stop_cmd = f"{SSH_PATH_PREFIX} && docker compose -f {compose_file} stop openclaw-{inst_short}"
    result = await _deploy_execute_command(db, instance.ecs_id, stop_cmd, timeout=60)
    if result.exit_code != 0:
        logger.warning(f"[teardown] stop openclaw-{inst_short} failed: {result.stderr}")
    rm_cmd = f"{SSH_PATH_PREFIX} && docker compose -f {compose_file} rm -f openclaw-{inst_short} 2>/dev/null || true"
    await _deploy_execute_command(db, instance.ecs_id, rm_cmd, timeout=30)
    logger.info(f"[teardown] stopped and removed container openclaw-{inst_short} on ECS {instance.ecs_id}")


async def apply_runtime_config_if_running(
    db: AsyncSession,
    instance: OpenClawInstance,
    *,
    was_running: bool,
    config: dict | None = None,
) -> tuple[bool, str | None, str | None]:
    if not was_running:
        return False, None, None

    ok = await restart_instance(db, instance, config=config)
    if ok:
        return True, "restart", None

    health_error = (instance.health or {}).get("error") if isinstance(instance.health, dict) else None
    return False, "restart", health_error or "instance restart failed"


async def restart_instance(
    db: AsyncSession,
    instance: OpenClawInstance,
    *,
    config: dict | None = None,
) -> bool:
    if not instance.ecs_id:
        return False
    deploy_log = await _create_deploy_log(db, instance.id, "restart")
    inst_short = _short_id(instance.id)
    compose_file = await _find_compose_file(db, instance.ecs_id)
    log_text = ""
    if config is not None:
        try:
            base_dir = await _resolve_base_dir(db, instance.ecs_id)
            plugin_log = await ensure_channel_plugins_ready(
                db,
                instance,
                config=config,
                base_dir=base_dir,
            )
            log_text += f"=== ensure-channel-plugins ===\n{plugin_log}\n"
        except Exception as exc:
            instance.health = {"error": f"Restart failed: {str(exc)[:500]}"}
            await db.flush()
            await _finish_deploy_log(db, deploy_log, False, log_text + f"=== ensure-channel-plugins ===\n{exc}\n")
            return False
    cmd = (
        f"{SSH_PATH_PREFIX} && docker compose -f {compose_file} up -d "
        f"--force-recreate --no-deps openclaw-{inst_short}"
    )

    result = await _deploy_execute_command(db, instance.ecs_id, cmd, timeout=60)
    log_text += (result.stdout or "") + (result.stderr or "")
    if result.exit_code != 0:
        logger.error(f"[deploy] restart failed: {result.stderr}")
        instance.health = {"error": f"Restart failed: {result.stderr[:500]}"}
        await db.flush()
        await _finish_deploy_log(db, deploy_log, False, log_text)
        return False

    instance.deploy_status = "deployed"
    instance.bridge_connected = False
    instance.health = {"status": "restarting"}
    await db.flush()
    await _finish_deploy_log(db, deploy_log, True, log_text)
    return True


async def get_instance_logs(
    db: AsyncSession,
    instance: OpenClawInstance,
    lines: int = 100,
) -> str:
    if not instance.ecs_id:
        return ""
    inst_short = _short_id(instance.id)
    compose_file = await _find_compose_file(db, instance.ecs_id)
    cmd = f"{SSH_PATH_PREFIX} && docker compose -f {compose_file} logs --tail={lines} openclaw-{inst_short} 2>&1"

    result = await _deploy_execute_command(db, instance.ecs_id, cmd, timeout=30)
    return result.stdout or result.stderr or ""


# ── Deploy Log Helpers ────────────────────────────────────────────


async def _create_deploy_log(
    db: AsyncSession,
    instance_id: uuid.UUID,
    action: str,
) -> DeployLog:
    log = DeployLog(instance_id=instance_id, action=action, status="running")
    db.add(log)
    await db.flush()
    return log


async def _finish_deploy_log(
    db: AsyncSession,
    log: DeployLog,
    success: bool,
    log_text: str,
) -> None:
    log.status = "success" if success else "failed"
    log.finished_at = datetime.now(timezone.utc)
    # Truncate to prevent bloating DB
    if len(log_text) > MAX_LOG_SIZE:
        log_text = log_text[-MAX_LOG_SIZE:] + "\n... (truncated)"
    log.log_text = log_text
    await db.flush()


async def get_deploy_logs(
    db: AsyncSession,
    instance_id: uuid.UUID,
    limit: int = 10,
) -> list[DeployLog]:
    result = await db.execute(
        select(DeployLog)
        .where(DeployLog.instance_id == instance_id)
        .order_by(DeployLog.started_at.desc())
        .limit(limit)
    )
    return list(result.scalars().all())


# ── Batch soul-agent update ───────────────────────────────────────


async def batch_update_soul_agents(
    db: AsyncSession,
    ecs_id: uuid.UUID,
) -> dict:
    """逐一重启 ECS 上所有 soul-agent sidecar，使其使用最新镜像。

    各 sidecar 重启间隔 ≥ 2 秒，避免同时断开。
    返回 {updated: int, failed: int, log: str}
    """
    compose_file = await _find_compose_file(db, ecs_id)
    # 列出所有 soul-agent-* 服务
    list_cmd = (
        f"{SSH_PATH_PREFIX} && docker compose -f {compose_file} ps --services 2>/dev/null | grep '^soul-agent-' || true"
    )
    list_result = await _deploy_execute_command(db, ecs_id, list_cmd, timeout=15)
    services = [s.strip() for s in list_result.stdout.splitlines() if s.strip()]

    log_lines: list[str] = [f"Found {len(services)} soul-agent service(s): {', '.join(services) or 'none'}"]
    updated = 0
    failed = 0

    for i, svc_name in enumerate(services):
        if i > 0:
            await asyncio.sleep(2)
        up_cmd = f"{SSH_PATH_PREFIX} && docker compose -f {compose_file} up -d {svc_name}"
        result = await _deploy_execute_command(db, ecs_id, up_cmd, timeout=60)
        if result.exit_code == 0:
            log_lines.append(f"[OK] {svc_name}")
            updated += 1
        else:
            log_lines.append(f"[FAIL] {svc_name}: {result.stderr[:200]}")
            failed += 1

    return {"updated": updated, "failed": failed, "log": "\n".join(log_lines)}
