from __future__ import annotations

from typing import Any, Mapping

from fastapi import FastAPI

from app.api import router
from app.config import GatewaySettings
from app.dingtalk_client import DingtalkClient
from app.store import GatewayStore


def create_app(overrides: Mapping[str, Any] | None = None) -> FastAPI:
    settings = GatewaySettings.from_overrides(overrides)
    app = FastAPI(title=settings.service_name, version=settings.version)
    app.state.settings = settings
    app.state.store = GatewayStore(settings.database_path)
    app.state.dingtalk_client = (
        DingtalkClient(settings) if settings.app_key.strip() and settings.app_secret.strip() else None
    )
    app.include_router(router)
    return app


app = create_app()
