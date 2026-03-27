from __future__ import annotations

import base64
import json
import re
from pathlib import Path

from fastapi import HTTPException, status

from app.config import GatewaySettings

_APP_ROOT = Path(__file__).resolve().parent
_SERVICE_ROOT = _APP_ROOT.parent
_REPO_ROOT = _SERVICE_ROOT.parent.parent
_DEFAULT_BASE_PATH = "/api/v1/dingtalk/docs/cool-app"


def resolve_cool_app_dist_path(settings: GatewaySettings) -> Path:
    if settings.docs_cool_app_dist_path.strip():
        candidate = Path(settings.docs_cool_app_dist_path.strip())
        if candidate.exists():
            return candidate
    bundled = _APP_ROOT / "cool_app_dist"
    if bundled.exists():
        return bundled
    local_dist = _REPO_ROOT / "services" / "dingtalk-docs-cool-app" / "dist"
    if local_dist.exists():
        return local_dist
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="cool app dist is not available",
    )


def resolve_cool_app_asset(dist_path: Path, relative_path: str) -> Path:
    target = (dist_path / relative_path).resolve()
    resolved_root = dist_path.resolve()
    if not str(target).startswith(str(resolved_root)):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="cool app asset not found")
    if target.exists() and target.is_file():
        return target

    fallback = _resolve_hashed_asset_fallback(dist_path=dist_path, relative_path=relative_path)
    if fallback is not None:
        return fallback

    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="cool app asset not found")


def _resolve_hashed_asset_fallback(*, dist_path: Path, relative_path: str) -> Path | None:
    normalized = relative_path.replace("\\", "/")
    match = re.fullmatch(r"assets/(view|scriptService|loadScript)-[^/]+\.js", normalized)
    if match is None:
        return None
    asset_prefix = f"{match.group(1)}-"
    assets_dir = (dist_path / "assets").resolve()
    if not assets_dir.exists() or not assets_dir.is_dir():
        return None
    candidates = sorted(path for path in assets_dir.glob(f"{asset_prefix}*.js") if path.is_file())
    if len(candidates) != 1:
        return None
    return candidates[0].resolve()


def build_cool_app_urls(public_base_url: str) -> dict[str, str]:
    base = public_base_url.rstrip("/")
    return {
        "manifest_url": f"{base}{_DEFAULT_BASE_PATH}/manifest.json",
        "view_url": f"{base}{_DEFAULT_BASE_PATH}/view.html",
        "script_service_url": f"{base}{_DEFAULT_BASE_PATH}/script-service.html",
    }


def encode_handoff_payload(handoff_payload: dict) -> str:
    raw = json.dumps(handoff_payload, ensure_ascii=True, sort_keys=True).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def build_debug_view_url(public_base_url: str, handoff_payload: dict) -> str:
    urls = build_cool_app_urls(public_base_url)
    encoded = encode_handoff_payload(handoff_payload)
    return f"{urls['view_url']}?handoff={encoded}"


def build_launch_view_url(public_base_url: str, launch_token: str) -> str:
    urls = build_cool_app_urls(public_base_url)
    return f"{urls['view_url']}?launch_token={launch_token}"


def render_cool_app_manifest(public_base_url: str) -> dict:
    urls = build_cool_app_urls(public_base_url)
    return {
        "workbook": {
            "scriptService": {
                "url": urls["script_service_url"],
            },
            "menus": [
                {
                    "name": "启动",
                    "action": {
                        "type": "open-side-bar",
                        "url": urls["view_url"],
                    },
                }
            ],
        }
    }
