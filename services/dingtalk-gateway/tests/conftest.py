from __future__ import annotations

import os

import pytest

from app.config import GatewaySettings


@pytest.fixture(autouse=True)
def isolate_gateway_settings_env(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setitem(GatewaySettings.model_config, "env_file", ())
    for name in list(os.environ):
        if name.startswith("DINGTALK_GATEWAY_") or name.startswith("SOULSTORE_DINGTALK_"):
            monkeypatch.delenv(name, raising=False)
