from __future__ import annotations

import asyncio
import json
import shlex
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import async_session
from app.models.openclaw_instance import OpenClawInstance
from app.models.skill import Skill
from app.services import openclaw_service as oc_svc
from app.services import ssh_service
from app.services.deploy_service import RUNNING_DEPLOY_STATUSES, SSH_PATH_PREFIX

CAPABILITY_SPECS: dict[str, dict[str, Any]] = {
    "python": {
        "label": "Python",
        "aliases": ["python3", "python"],
    },
    "node": {
        "label": "Node.js",
        "aliases": ["node", "npm"],
    },
    "corepack": {
        "label": "Corepack",
        "aliases": ["corepack"],
    },
    "pnpm": {
        "label": "pnpm",
        "aliases": ["pnpm"],
    },
    "uv": {
        "label": "uv",
        "aliases": ["uv"],
    },
    "go": {
        "label": "Go",
        "aliases": ["go"],
    },
    "git": {
        "label": "Git",
        "aliases": ["git"],
    },
    "curl": {
        "label": "curl",
        "aliases": ["curl"],
    },
    "jq": {
        "label": "jq",
        "aliases": ["jq"],
    },
    "ripgrep": {
        "label": "ripgrep",
        "aliases": ["rg", "ripgrep"],
    },
    "zip": {
        "label": "zip",
        "aliases": ["zip"],
    },
    "unzip": {
        "label": "unzip",
        "aliases": ["unzip"],
    },
    "browser": {
        "label": "Chromium",
        "aliases": ["chromium", "chromium-browser", "google-chrome"],
    },
}

APT_TEMP_ROOT = "/tmp/soulstore-apt"
APT_PREPARE_CMD = (
    f"mkdir -p {APT_TEMP_ROOT}/archives/partial {APT_TEMP_ROOT}/lists/partial "
    f"&& chmod 700 {APT_TEMP_ROOT}/archives/partial {APT_TEMP_ROOT}/lists/partial"
)
APT_GET_CMD = (
    "apt-get "
    "-o APT::Sandbox::User=root "
    "-o DPkg::Lock::Timeout=600 "
    "-o Acquire::ForceIPv4=true "
    "-o Acquire::http::Timeout=30 "
    "-o Acquire::https::Timeout=30 "
    f"-o Dir::Cache::archives={APT_TEMP_ROOT}/archives "
    f"-o Dir::State::lists={APT_TEMP_ROOT}/lists"
)
DEFAULT_GO_FALLBACK_VERSION = "1.24.1"
REMOTE_INSTALL_TIMEOUT_GRACE_SECONDS = 15
REMOTE_INSTALL_FORCE_KILL_DELAY_SECONDS = 10

RECIPE_SPECS: dict[str, dict[str, Any]] = {
    "install-python-runtime": {
        "label": "安装 Python 运行时",
        "description": "安装 Python 3、pip 和 venv 运行能力。",
        "capability_keys": ["python"],
        "requires_restart": False,
        "requires_rebuild": True,
        "package_manager": "apt",
        "script": f"""
set -e
export DEBIAN_FRONTEND=noninteractive
{APT_PREPARE_CMD}
{APT_GET_CMD} update
{APT_GET_CMD} install -y --no-install-recommends python3 python3-pip python3-venv
python3 --version
""".strip(),
    },
    "install-node-and-pnpm": {
        "label": "安装 Node / pnpm",
        "description": "安装 Node.js、npm，并启用 pnpm。",
        "capability_keys": ["node", "corepack", "pnpm"],
        "requires_restart": False,
        "requires_rebuild": True,
        "package_manager": "apt",
        "script": f"""
set -e
export DEBIAN_FRONTEND=noninteractive
{APT_PREPARE_CMD}
{APT_GET_CMD} update
{APT_GET_CMD} install -y --no-install-recommends nodejs npm
if command -v corepack >/dev/null 2>&1; then
  corepack enable || true
  corepack prepare pnpm@latest --activate || npm install -g pnpm
else
  npm install -g pnpm
fi
node --version
pnpm --version
""".strip(),
    },
    "install-uv": {
        "label": "安装 uv",
        "description": "安装 Python 包管理与虚拟环境工具 uv。",
        "capability_keys": ["uv"],
        "requires_restart": False,
        "requires_rebuild": True,
        "package_manager": "apt",
        "script": f"""
set -e
export DEBIAN_FRONTEND=noninteractive
{APT_PREPARE_CMD}
{APT_GET_CMD} update
{APT_GET_CMD} install -y --no-install-recommends python3 python3-pip
python3 -m pip install --break-system-packages -U uv
uv --version
""".strip(),
    },
    "install-go-toolchain": {
        "label": "安装 Go toolchain",
        "description": "安装 Go 编译与 go install 所需工具链。",
        "capability_keys": ["go"],
        "requires_restart": False,
        "requires_rebuild": True,
        "package_manager": "apt",
        "script": f"""
set -e
export DEBIAN_FRONTEND=noninteractive
{APT_PREPARE_CMD}
{APT_GET_CMD} update
if ! {APT_GET_CMD} install -y --no-install-recommends golang-go; then
  {APT_GET_CMD} install -y --no-install-recommends ca-certificates curl tar
  arch="$(dpkg --print-architecture)"
  case "$arch" in
    amd64) go_arch="amd64" ;;
    arm64) go_arch="arm64" ;;
    *)
      echo "unsupported go architecture: $arch" >&2
      exit 1
      ;;
  esac
  go_version="${{SOULSTORE_GO_VERSION:-{DEFAULT_GO_FALLBACK_VERSION}}}"
  if [ -z "$go_version" ]; then
    echo "failed to resolve Go version" >&2
    exit 1
  fi
  curl -4 -fsSL "https://dl.google.com/go/go${{go_version}}.linux-${{go_arch}}.tar.gz" -o /tmp/soulstore-go.tgz
  rm -rf /usr/local/go
  tar -C /usr/local -xzf /tmp/soulstore-go.tgz
  rm -f /tmp/soulstore-go.tgz
  ln -sf /usr/local/go/bin/go /usr/local/bin/go
  ln -sf /usr/local/go/bin/gofmt /usr/local/bin/gofmt
fi
go version
""".strip(),
    },
    "install-browser-deps": {
        "label": "安装浏览器依赖",
        "description": "安装 Chromium 和常见浏览器运行依赖。",
        "capability_keys": ["browser"],
        "requires_restart": False,
        "requires_rebuild": True,
        "package_manager": "apt",
        "script": f"""
set -e
export DEBIAN_FRONTEND=noninteractive
{APT_PREPARE_CMD}
{APT_GET_CMD} update
{APT_GET_CMD} install -y --no-install-recommends chromium fonts-liberation fonts-noto-cjk fonts-noto-color-emoji libasound2 libatk-bridge2.0-0 libgbm1 libgtk-3-0 libnss3 libxss1 xdg-utils
chromium --version || chromium-browser --version || true
""".strip(),
    },
    "install-common-cli-pack": {
        "label": "安装常用 CLI 工具",
        "description": "安装 git、curl、jq、ripgrep、zip、unzip 等常用二进制。",
        "capability_keys": ["git", "curl", "jq", "ripgrep", "zip", "unzip"],
        "requires_restart": False,
        "requires_rebuild": True,
        "package_manager": "apt",
        "script": f"""
set -e
export DEBIAN_FRONTEND=noninteractive
{APT_PREPARE_CMD}
{APT_GET_CMD} update
{APT_GET_CMD} install -y --no-install-recommends git curl jq ripgrep zip unzip procps ca-certificates
rg --version | head -n 1 || true
jq --version || true
""".strip(),
    },
}

BIN_TO_RECIPE: dict[str, str] = {
    "python": "install-python-runtime",
    "python3": "install-python-runtime",
    "pip": "install-python-runtime",
    "pip3": "install-python-runtime",
    "node": "install-node-and-pnpm",
    "npm": "install-node-and-pnpm",
    "corepack": "install-node-and-pnpm",
    "pnpm": "install-node-and-pnpm",
    "uv": "install-uv",
    "go": "install-go-toolchain",
    "git": "install-common-cli-pack",
    "curl": "install-common-cli-pack",
    "jq": "install-common-cli-pack",
    "rg": "install-common-cli-pack",
    "ripgrep": "install-common-cli-pack",
    "zip": "install-common-cli-pack",
    "unzip": "install-common-cli-pack",
    "chromium": "install-browser-deps",
    "chromium-browser": "install-browser-deps",
    "google-chrome": "install-browser-deps",
}


@dataclass
class EnvironmentTaskRecord:
    id: str
    instance_id: str
    instance_name: str
    recipe_key: str
    recipe_label: str
    capability_keys: list[str]
    trigger_source: str
    skill_id: str | None = None
    skill_slug: str | None = None
    status: str = "pending"
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    started_at: str | None = None
    finished_at: str | None = None
    logs: list[str] = field(default_factory=list)
    error: str | None = None
    requires_restart: bool = False
    requires_rebuild: bool = True
    persistence_mode: str = "runtime_only"


_task_store: dict[str, deque[EnvironmentTaskRecord]] = defaultdict(deque)
_task_index: dict[str, EnvironmentTaskRecord] = {}
_task_lock = asyncio.Lock()
_background_tasks: set[asyncio.Task] = set()


def _track_background_task(task: asyncio.Task) -> None:
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)


def _instance_short_id(instance_id: uuid.UUID) -> str:
    return str(instance_id).split("-")[0]


def _get_container_name(instance_id: uuid.UUID) -> str:
    return f"openclaw-{_instance_short_id(instance_id)}"


def _normalize_bins(values: list[str] | None) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for item in values or []:
        normalized = str(item or "").strip()
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        result.append(normalized)
    return result


def _build_capability_from_bins(available_bins: list[str], key: str) -> dict[str, Any]:
    spec = CAPABILITY_SPECS[key]
    aliases = set(spec["aliases"])
    installed = any(alias in available_bins for alias in aliases)
    return {
        "key": key,
        "label": spec["label"],
        "installed": installed,
        "version": None,
        "source": "instance_cache",
        "health": "ready" if installed else "missing",
    }


def _build_probe_command(container_name: str) -> str:
    capability_defs = {
        "python": {
            "label": "Python",
            "candidates": [
                {"bin": "python3", "version": "python3 --version"},
                {"bin": "python", "version": "python --version"},
            ],
        },
        "node": {
            "label": "Node.js",
            "candidates": [
                {"bin": "node", "version": "node --version"},
                {"bin": "npm", "version": "npm --version"},
            ],
        },
        "corepack": {
            "label": "Corepack",
            "candidates": [{"bin": "corepack", "version": "corepack --version"}],
        },
        "pnpm": {
            "label": "pnpm",
            "candidates": [{"bin": "pnpm", "version": "pnpm --version"}],
        },
        "uv": {
            "label": "uv",
            "candidates": [{"bin": "uv", "version": "uv --version"}],
        },
        "go": {
            "label": "Go",
            "candidates": [{"bin": "go", "version": "go version"}],
        },
        "git": {
            "label": "Git",
            "candidates": [{"bin": "git", "version": "git --version"}],
        },
        "curl": {
            "label": "curl",
            "candidates": [{"bin": "curl", "version": "curl --version | head -n 1"}],
        },
        "jq": {
            "label": "jq",
            "candidates": [{"bin": "jq", "version": "jq --version"}],
        },
        "ripgrep": {
            "label": "ripgrep",
            "candidates": [
                {"bin": "rg", "version": "rg --version | head -n 1"},
                {"bin": "ripgrep", "version": "ripgrep --version | head -n 1"},
            ],
        },
        "zip": {
            "label": "zip",
            "candidates": [{"bin": "zip", "version": "zip -v | head -n 1"}],
        },
        "unzip": {
            "label": "unzip",
            "candidates": [{"bin": "unzip", "version": "unzip -v | head -n 1"}],
        },
        "browser": {
            "label": "Chromium",
            "candidates": [
                {"bin": "chromium", "version": "chromium --version"},
                {"bin": "chromium-browser", "version": "chromium-browser --version"},
                {"bin": "google-chrome", "version": "google-chrome --version"},
            ],
        },
    }
    script = f"""
const fs = require('fs');
const cp = require('child_process');
const defs = {json.dumps(capability_defs)};
function run(cmd) {{
  try {{
    return cp.execSync(cmd, {{ stdio: ['ignore', 'pipe', 'pipe'], encoding: 'utf8', shell: '/bin/sh' }}).trim();
  }} catch {{
    return null;
  }}
}}
function exists(bin) {{
  return Boolean(run(`command -v ${{bin}}`));
}}
let packageManager = null;
if (exists('apt-get')) packageManager = 'apt';
else if (exists('apk')) packageManager = 'apk';
else if (exists('dnf')) packageManager = 'dnf';
else if (exists('yum')) packageManager = 'yum';
let platformOs = 'linux';
try {{
  const content = fs.readFileSync('/etc/os-release', 'utf8');
  const match = content.match(/^ID=(.+)$/m);
  if (match) platformOs = String(match[1] || '').replace(/^['\"]|['\"]$/g, '') || 'linux';
}} catch {{}}
const capabilities = [];
const availableBins = [];
for (const [key, def] of Object.entries(defs)) {{
  let installed = false;
  let version = null;
  for (const candidate of def.candidates) {{
    if (!exists(candidate.bin)) continue;
    installed = true;
    availableBins.push(candidate.bin);
    version = run(candidate.version);
    if (version) break;
  }}
  capabilities.push({{
    key,
    label: def.label,
    installed,
    version,
    source: installed ? 'live_probe' : 'live_probe',
    health: installed ? 'ready' : 'missing',
  }});
}}
process.stdout.write(JSON.stringify({{ package_manager: packageManager, platform_os: platformOs, available_bins: Array.from(new Set(availableBins)), capabilities }}));
""".strip()
    return f"{SSH_PATH_PREFIX} && docker exec {shlex.quote(container_name)} node -e {shlex.quote(script)}"


def _build_install_command(container_name: str, recipe_key: str, *, timeout_seconds: int = 900) -> str:
    recipe = RECIPE_SPECS[recipe_key]
    script = recipe["script"]
    base_command = (
        f"docker exec -u 0 {shlex.quote(container_name)} "
        f"sh -lc {shlex.quote(script)}"
    )
    if timeout_seconds <= 0:
        return f"{SSH_PATH_PREFIX} && {base_command}"

    enforced_timeout_seconds = max(timeout_seconds - REMOTE_INSTALL_TIMEOUT_GRACE_SECONDS, 30)
    return (
        f"{SSH_PATH_PREFIX} && "
        "if command -v timeout >/dev/null 2>&1; then "
        f"timeout --signal=TERM --kill-after={REMOTE_INSTALL_FORCE_KILL_DELAY_SECONDS}s "
        f"{enforced_timeout_seconds}s {base_command}; "
        f"else {base_command}; "
        "fi"
    )


async def get_environment_overview(db: AsyncSession, instance: OpenClawInstance) -> dict[str, Any]:
    supports_managed_install = bool(instance.ecs_id) and instance.deploy_status in RUNNING_DEPLOY_STATUSES
    available_bins = _normalize_bins(list(instance.available_bins or []))
    available_env = _normalize_bins(list(instance.available_env or []))
    platform_os = str(instance.platform_os or "linux")
    package_manager: str | None = None
    live_probe_ok = False
    notes: list[str] = []
    capabilities: list[dict[str, Any]] = []

    if supports_managed_install and instance.ecs_id:
        command = _build_probe_command(_get_container_name(instance.id))
        result = await ssh_service.execute_command(db, instance.ecs_id, command, timeout=45)
        if result.exit_code == 0 and (result.stdout or "").strip():
            try:
                payload = json.loads(result.stdout)
                package_manager = payload.get("package_manager")
                platform_os = str(payload.get("platform_os") or platform_os)
                available_bins = _normalize_bins(payload.get("available_bins") or available_bins)
                raw_capabilities = payload.get("capabilities") or []
                capabilities = [
                    {
                        "key": str(item.get("key") or ""),
                        "label": str(item.get("label") or item.get("key") or ""),
                        "installed": bool(item.get("installed")),
                        "version": item.get("version") if isinstance(item.get("version"), str) else None,
                        "source": str(item.get("source") or "live_probe"),
                        "health": str(item.get("health") or ("ready" if item.get("installed") else "missing")),
                    }
                    for item in raw_capabilities
                    if str(item.get("key") or "").strip()
                ]
                live_probe_ok = True
            except Exception:
                notes.append("实时环境探测结果解析失败，已回退到实例缓存状态。")
        else:
            detail = (result.stderr or result.stdout or "").strip()
            if detail:
                notes.append(f"实时环境探测失败：{detail[:180]}")
            else:
                notes.append("实时环境探测失败，已回退到实例缓存状态。")
    else:
        if not instance.ecs_id:
            notes.append("当前实例未绑定 ECS，无法执行受控环境安装。")
        elif instance.deploy_status not in RUNNING_DEPLOY_STATUSES:
            notes.append("当前实例未处于运行状态，暂不支持受控环境安装。")

    if not capabilities:
        capabilities = [_build_capability_from_bins(available_bins, key) for key in CAPABILITY_SPECS]

    return {
        "instance_id": instance.id,
        "instance_name": instance.name,
        "runtime_type": "docker_openclaw",
        "platform_os": platform_os,
        "package_manager": package_manager,
        "supports_managed_install": supports_managed_install,
        "live_probe_ok": live_probe_ok,
        "persistence_mode": "runtime_only",
        "available_bins": available_bins,
        "available_env": available_env,
        "capabilities": capabilities,
        "last_environment_change_at": instance.updated_at,
        "notes": notes,
    }


async def list_environment_recipes(db: AsyncSession, instance: OpenClawInstance) -> list[dict[str, Any]]:
    overview = await get_environment_overview(db, instance)
    package_manager = overview.get("package_manager")
    supports_managed_install = bool(overview.get("supports_managed_install"))
    result: list[dict[str, Any]] = []
    for recipe_key, spec in RECIPE_SPECS.items():
        supported = supports_managed_install and package_manager == spec.get("package_manager")
        unavailable_reason = None
        if recipe_key == "install-browser-deps":
            supported = False
            unavailable_reason = "当前 Docker OpenClaw 实例不支持在运行中的容器里安全安装完整 Chromium。请改用带浏览器能力的实例镜像，或重建实例后使用浏览器镜像部署。"
        elif not supports_managed_install:
            unavailable_reason = "当前实例未运行或未绑定可执行的 ECS，暂不支持受控安装。"
        elif package_manager != spec.get("package_manager"):
            unavailable_reason = "当前运行时未检测到 apt-get，首版环境 recipe 仅支持 Debian/Ubuntu 系容器。"
        result.append(
            {
                "recipe_key": recipe_key,
                "label": spec["label"],
                "description": spec["description"],
                "capability_keys": list(spec["capability_keys"]),
                "supported": supported,
                "unavailable_reason": unavailable_reason,
                "requires_restart": bool(spec.get("requires_restart")),
                "requires_rebuild": bool(spec.get("requires_rebuild", True)),
                "persistence_mode": "runtime_only",
            }
        )
    return result


async def diagnose_environment(
    db: AsyncSession,
    instance: OpenClawInstance,
    *,
    skill_id: uuid.UUID | None = None,
    skill_slug: str | None = None,
) -> dict[str, Any]:
    overview = await get_environment_overview(db, instance)
    available_bins = set(overview.get("available_bins") or [])
    available_env = set(overview.get("available_env") or [])
    platform_os = str(overview.get("platform_os") or "linux")
    recipes = {item["recipe_key"]: item for item in await list_environment_recipes(db, instance)}

    skill: Skill | None = None
    scope = "instance"
    if skill_id or skill_slug:
        query = select(Skill)
        if skill_id:
            query = query.where(Skill.id == skill_id)
        else:
            query = query.where(Skill.slug == str(skill_slug or "").strip())
        skill = (await db.execute(query)).scalar_one_or_none()
        scope = "skill"

    missing_capabilities: list[dict[str, Any]] = []
    unsupported_requirements: list[str] = []
    recommended_recipe_keys: list[str] = []

    requested_skill_slug = str(skill_slug or "").strip() or None

    if scope == "skill" and not skill:
        notes = list(overview.get("notes") or [])
        notes.append("目标技能未纳入平台技能库，已跳过结构化依赖诊断。")
        return {
            "scope": "skill",
            "instance_id": instance.id,
            "instance_name": instance.name,
            "skill_id": skill_id,
            "skill_slug": requested_skill_slug,
            "skill_display_name": None,
            "platform_os": platform_os,
            "supports_managed_install": bool(overview.get("supports_managed_install")),
            "missing_capabilities": [],
            "unsupported_requirements": [],
            "recommended_recipes": [],
            "needs_restart": False,
            "requires_rebuild": True,
            "persistence_mode": "runtime_only",
            "notes": notes,
        }

    if skill:
        for raw_bin in skill.requires_bins or []:
            requirement = str(raw_bin or "").strip()
            if not requirement or requirement in available_bins:
                continue
            recipe_key = BIN_TO_RECIPE.get(requirement)
            supported = bool(recipe_key and recipes.get(recipe_key, {}).get("supported"))
            if recipe_key and recipe_key not in recommended_recipe_keys and supported:
                recommended_recipe_keys.append(recipe_key)
            if not recipe_key:
                unsupported_requirements.append(f"缺少二进制 {requirement}，当前平台没有对应的自动修复 recipe")
            missing_capabilities.append(
                {
                    "key": requirement,
                    "label": requirement,
                    "requirement_type": "bin",
                    "required_values": [requirement],
                    "recipe_key": recipe_key,
                    "supported": supported,
                    "message": (
                        f"缺少二进制 {requirement}"
                        if recipe_key
                        else f"缺少二进制 {requirement}，当前环境暂不支持自动修复"
                    ),
                }
            )
        for raw_env in skill.requires_env or []:
            requirement = str(raw_env or "").strip()
            if not requirement or requirement in available_env:
                continue
            missing_capabilities.append(
                {
                    "key": requirement,
                    "label": requirement,
                    "requirement_type": "env",
                    "required_values": [requirement],
                    "recipe_key": None,
                    "supported": False,
                    "message": f"缺少环境变量 {requirement}，需要手工配置实例或渠道凭据",
                }
            )
        if skill.requires_os and platform_os not in set(skill.requires_os or []):
            unsupported_requirements.append(
                f"当前实例系统为 {platform_os}，与技能要求的 {', '.join(skill.requires_os)} 不兼容"
            )
            missing_capabilities.append(
                {
                    "key": "platform_os",
                    "label": "操作系统",
                    "requirement_type": "os",
                    "required_values": list(skill.requires_os or []),
                    "recipe_key": None,
                    "supported": False,
                    "message": f"当前实例系统为 {platform_os}，技能要求 {', '.join(skill.requires_os)}",
                }
            )
    else:
        for capability in overview.get("capabilities") or []:
            if capability.get("installed"):
                continue
            recipe_key = None
            for alias in CAPABILITY_SPECS.get(capability.get("key"), {}).get("aliases", []):
                if alias in BIN_TO_RECIPE:
                    recipe_key = BIN_TO_RECIPE[alias]
                    break
            supported = bool(recipe_key and recipes.get(recipe_key, {}).get("supported"))
            if recipe_key and supported and recipe_key not in recommended_recipe_keys:
                recommended_recipe_keys.append(recipe_key)
            missing_capabilities.append(
                {
                    "key": capability.get("key"),
                    "label": capability.get("label") or capability.get("key"),
                    "requirement_type": "capability",
                    "required_values": [capability.get("key")],
                    "recipe_key": recipe_key,
                    "supported": supported,
                    "message": f"当前实例缺少 {capability.get('label') or capability.get('key')} 能力",
                }
            )

    recommended_recipes = [recipes[key] for key in recommended_recipe_keys if key in recipes]
    return {
        "scope": scope,
        "instance_id": instance.id,
        "instance_name": instance.name,
        "skill_id": skill.id if skill else None,
        "skill_slug": skill.slug if skill else requested_skill_slug,
        "skill_display_name": skill.display_name if skill else None,
        "platform_os": platform_os,
        "supports_managed_install": bool(overview.get("supports_managed_install")),
        "missing_capabilities": missing_capabilities,
        "unsupported_requirements": unsupported_requirements,
        "recommended_recipes": recommended_recipes,
        "needs_restart": False,
        "requires_rebuild": True,
        "persistence_mode": "runtime_only",
        "notes": list(overview.get("notes") or []),
    }


async def _append_task_log(task: EnvironmentTaskRecord, message: str) -> None:
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    task.logs.append(f"[{timestamp}] {message}")


async def _store_task(
    task: EnvironmentTaskRecord,
    *,
    reject_if_active: bool = False,
) -> EnvironmentTaskRecord | None:
    async with _task_lock:
        queue = _task_store[task.instance_id]
        if reject_if_active:
            active = next((item for item in queue if item.status in {"pending", "running"}), None)
            if active:
                return active
        queue.appendleft(task)
        while len(queue) > 20:
            stale = queue.pop()
            _task_index.pop(stale.id, None)
        _task_index[task.id] = task
        return None


async def list_environment_tasks(instance_id: uuid.UUID) -> list[dict[str, Any]]:
    async with _task_lock:
        return [task.__dict__.copy() for task in _task_store.get(str(instance_id), deque())]


async def get_environment_task(instance_id: uuid.UUID, task_id: str) -> dict[str, Any] | None:
    async with _task_lock:
        task = _task_index.get(str(task_id or "").strip())
        if not task or task.instance_id != str(instance_id):
            return None
        return task.__dict__.copy()


async def _refresh_instance_environment_snapshot(db: AsyncSession, instance: OpenClawInstance) -> None:
    overview = await get_environment_overview(db, instance)
    instance.available_bins = list(overview.get("available_bins") or [])
    instance.platform_os = str(overview.get("platform_os") or instance.platform_os or "linux")
    await db.flush()


async def _run_environment_task(task_id: str, instance_id: uuid.UUID) -> None:
    async with async_session() as db:
        instance = await oc_svc.get_openclaw_instance(db, instance_id)
        task = _task_index.get(task_id)
        if not task:
            return
        if not instance or not instance.ecs_id:
            task.status = "failed"
            task.error = "实例不存在或未绑定 ECS，无法执行环境安装。"
            task.finished_at = datetime.now(timezone.utc).isoformat()
            await _append_task_log(task, task.error)
            return

        recipe = RECIPE_SPECS.get(task.recipe_key)
        if not recipe:
            task.status = "failed"
            task.error = f"未知的环境 recipe: {task.recipe_key}"
            task.finished_at = datetime.now(timezone.utc).isoformat()
            await _append_task_log(task, task.error)
            return

        overview = await get_environment_overview(db, instance)
        package_manager = overview.get("package_manager")
        if not overview.get("supports_managed_install"):
            task.status = "failed"
            task.error = "当前实例未运行或未绑定可执行的 ECS，暂不支持受控安装。"
            task.finished_at = datetime.now(timezone.utc).isoformat()
            await _append_task_log(task, task.error)
            return
        if package_manager != recipe.get("package_manager"):
            task.status = "failed"
            task.error = "当前运行时未检测到 apt-get，首版环境 recipe 仅支持 Debian/Ubuntu 系容器。"
            task.finished_at = datetime.now(timezone.utc).isoformat()
            await _append_task_log(task, task.error)
            return

        task.status = "running"
        task.started_at = datetime.now(timezone.utc).isoformat()
        await _append_task_log(task, f"开始执行环境 recipe：{task.recipe_label}")
        command = _build_install_command(
            _get_container_name(instance.id),
            task.recipe_key,
            timeout_seconds=900,
        )
        await _append_task_log(task, "通过 Core 受控执行环境安装命令，目标容器为运行中的 OpenClaw 实例。")
        result = await ssh_service.execute_command(db, instance.ecs_id, command, timeout=900)
        stdout = (result.stdout or "").strip()
        stderr = (result.stderr or "").strip()
        if stdout:
            for line in stdout.splitlines()[-40:]:
                await _append_task_log(task, line[:500])
        if result.exit_code != 0:
            task.status = "failed"
            if result.exit_code == 124 and not stderr:
                stderr = "Command timed out"
            task.error = stderr or stdout or f"命令执行失败，退出码 {result.exit_code}"
            task.finished_at = datetime.now(timezone.utc).isoformat()
            if stderr:
                for line in stderr.splitlines()[-20:]:
                    await _append_task_log(task, f"stderr: {line[:500]}")
            await _append_task_log(task, f"环境安装失败，退出码 {result.exit_code}")
            return

        await _append_task_log(task, "安装命令执行成功，正在刷新实例环境快照。")
        await _refresh_instance_environment_snapshot(db, instance)
        await db.commit()
        task.status = "succeeded"
        task.finished_at = datetime.now(timezone.utc).isoformat()
        await _append_task_log(task, "环境快照已刷新。本次变更作用于运行中的实例容器，实例重建后可能失效。")


async def create_environment_task(
    db: AsyncSession,
    instance: OpenClawInstance,
    *,
    recipe_key: str,
    trigger_source: str = "manual",
    skill_id: uuid.UUID | None = None,
    skill_slug: str | None = None,
) -> dict[str, Any]:
    recipe = RECIPE_SPECS.get(recipe_key)
    if not recipe:
        raise ValueError("unsupported recipe")

    available_recipes = {
        item["recipe_key"]: item for item in await list_environment_recipes(db, instance)
    }
    selected_recipe = available_recipes.get(recipe_key)
    if not selected_recipe:
        raise ValueError("unsupported recipe")
    if not selected_recipe.get("supported"):
        raise RuntimeError(
            selected_recipe.get("unavailable_reason")
            or "当前实例暂不支持这个环境安装动作。"
        )

    task = EnvironmentTaskRecord(
        id=str(uuid.uuid4()),
        instance_id=str(instance.id),
        instance_name=instance.name,
        recipe_key=recipe_key,
        recipe_label=str(recipe["label"]),
        capability_keys=list(recipe["capability_keys"]),
        trigger_source=str(trigger_source or "manual"),
        skill_id=str(skill_id) if skill_id else None,
        skill_slug=str(skill_slug) if skill_slug else None,
        requires_restart=bool(recipe.get("requires_restart")),
        requires_rebuild=bool(recipe.get("requires_rebuild", True)),
    )
    active_task = await _store_task(task, reject_if_active=True)
    if active_task:
        raise RuntimeError(
            f"当前实例已有环境安装任务正在执行：{active_task.recipe_label}。请等待当前任务完成后再试。"
        )
    background = asyncio.create_task(_run_environment_task(task.id, instance.id))
    _track_background_task(background)
    return task.__dict__.copy()
