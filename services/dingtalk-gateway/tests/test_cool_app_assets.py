from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import HTTPException

from app.cool_app_assets import render_script_service_html, resolve_cool_app_asset


def test_resolve_cool_app_asset_falls_back_to_latest_hashed_view_asset(tmp_path: Path):
    dist_path = tmp_path / "dist"
    assets_path = dist_path / "assets"
    assets_path.mkdir(parents=True)
    current_asset = assets_path / "view-GCYhJL3b.js"
    current_asset.write_text("console.log('current view');", encoding="utf-8")

    resolved = resolve_cool_app_asset(dist_path, "assets/view-BFXzNaxR.js")

    assert resolved == current_asset.resolve()


def test_resolve_cool_app_asset_falls_back_to_latest_hashed_script_asset(tmp_path: Path):
    dist_path = tmp_path / "dist"
    assets_path = dist_path / "assets"
    assets_path.mkdir(parents=True)
    current_asset = assets_path / "scriptService-Cw6UNWMl.js"
    current_asset.write_text("console.log('script');", encoding="utf-8")

    resolved = resolve_cool_app_asset(dist_path, "assets/scriptService-OLDHASH.js")

    assert resolved == current_asset.resolve()


def test_resolve_cool_app_asset_raises_404_when_no_fallback_exists(tmp_path: Path):
    dist_path = tmp_path / "dist"
    assets_path = dist_path / "assets"
    assets_path.mkdir(parents=True)

    with pytest.raises(HTTPException) as exc_info:
        resolve_cool_app_asset(dist_path, "assets/view-missing.js")

    assert exc_info.value.status_code == 404


def test_render_script_service_html_injects_script_functions_asset(tmp_path: Path):
    dist_path = tmp_path / "dist"
    assets_path = dist_path / "assets"
    assets_path.mkdir(parents=True)
    (dist_path / "script-service.html").write_text(
        """
        <html>
          <head>
            <script>
              window.__OPENCLAW_SCRIPT_FUNCTIONS_URL__ = '__OPENCLAW_SCRIPT_FUNCTIONS_ASSET__'
            </script>
          </head>
          <body></body>
        </html>
        """,
        encoding="utf-8",
    )
    (assets_path / "openclaw-script-functions-classic.js").write_text(
        "console.log('functions')",
        encoding="utf-8",
    )

    response = render_script_service_html(dist_path, public_base_url="https://soulstore.ciqtek.com")

    assert response.headers["cache-control"] == "no-store"
    assert "__OPENCLAW_SCRIPT_FUNCTIONS_ASSET__" not in response.body.decode("utf-8")
    assert (
        "https://soulstore.ciqtek.com/api/v1/dingtalk/docs/cool-app/assets/openclaw-script-functions-classic.js"
        in response.body.decode("utf-8")
    )
