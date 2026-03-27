from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import HTTPException

from app.cool_app_assets import resolve_cool_app_asset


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
