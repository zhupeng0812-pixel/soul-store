from __future__ import annotations

import base64
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from fastapi import HTTPException, status
from fastapi.responses import HTMLResponse

from app.config import GatewaySettings

_APP_ROOT = Path(__file__).resolve().parent
_SERVICE_ROOT = _APP_ROOT.parent
_REPO_ROOT = _SERVICE_ROOT.parent.parent
_DEFAULT_BASE_PATH = "/api/v1/dingtalk/docs/cool-app"
_SCRIPT_FUNCTIONS_PLACEHOLDER = "__OPENCLAW_SCRIPT_FUNCTIONS_ASSET__"
_CLASSIC_SCRIPT_FUNCTIONS_RELATIVE_PATH = "assets/openclaw-script-functions-classic.js"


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


def render_script_service_html(dist_path: Path, *, public_base_url: str) -> HTMLResponse:
    template = resolve_cool_app_asset(dist_path, "script-service.html").read_text(encoding="utf-8")
    resolve_cool_app_asset(dist_path, _CLASSIC_SCRIPT_FUNCTIONS_RELATIVE_PATH)
    base = public_base_url.rstrip("/")
    asset_url = f"{base}{_DEFAULT_BASE_PATH}/{_CLASSIC_SCRIPT_FUNCTIONS_RELATIVE_PATH}"
    html = template.replace(_SCRIPT_FUNCTIONS_PLACEHOLDER, asset_url)
    return HTMLResponse(content=html, headers=_cool_app_no_store_headers())


def compute_cool_app_version(dist_path: Path) -> str:
    digest = hashlib.sha1()
    tracked_paths = [
        dist_path / "view.html",
        dist_path / "script-service.html",
        *sorted((dist_path / "assets").glob("*.js")),
    ]
    for path in tracked_paths:
        if not path.exists() or not path.is_file():
            continue
        stat = path.stat()
        digest.update(path.relative_to(dist_path).as_posix().encode("utf-8"))
        digest.update(str(stat.st_mtime_ns).encode("ascii"))
        digest.update(str(stat.st_size).encode("ascii"))
    return digest.hexdigest()[:12]


def _append_query_value(url: str, *, name: str, value: str | None) -> str:
    if value is None or not str(value).strip():
        return url
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    query[name] = str(value).strip()
    return urlunsplit(
        (
            parts.scheme,
            parts.netloc,
            parts.path,
            urlencode(query),
            parts.fragment,
        )
    )


def build_cool_app_urls(public_base_url: str, *, version: str | None = None) -> dict[str, str]:
    base = public_base_url.rstrip("/")
    return {
        "manifest_url": f"{base}{_DEFAULT_BASE_PATH}/manifest.json",
        "view_url": _append_query_value(f"{base}{_DEFAULT_BASE_PATH}/view.html", name="v", value=version),
        "script_service_url": _append_query_value(
            f"{base}{_DEFAULT_BASE_PATH}/script-service.html",
            name="v",
            value=version,
        ),
    }


def encode_handoff_payload(handoff_payload: dict) -> str:
    raw = json.dumps(handoff_payload, ensure_ascii=True, sort_keys=True).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def build_debug_view_url(public_base_url: str, handoff_payload: dict, *, version: str | None = None) -> str:
    urls = build_cool_app_urls(public_base_url, version=version)
    encoded = encode_handoff_payload(handoff_payload)
    return _append_query_value(urls["view_url"], name="handoff", value=encoded)


def build_launch_view_url(public_base_url: str, launch_token: str, *, version: str | None = None) -> str:
    urls = build_cool_app_urls(public_base_url, version=version)
    return _append_query_value(urls["view_url"], name="launch_token", value=launch_token)


def render_cool_app_manifest(public_base_url: str, *, version: str | None = None) -> dict:
    urls = build_cool_app_urls(public_base_url, version=None)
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


def _cool_app_no_store_headers() -> dict[str, str]:
    return {
        "Cache-Control": "no-store",
    }
