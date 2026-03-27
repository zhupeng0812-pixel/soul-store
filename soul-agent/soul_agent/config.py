"""Load config from YAML and env.

ECS / headless: set SOUL_AGENT_SERVER_URL and use API Key login so that
soul-agent init can be run remotely (e.g. from Soul-UI SSH terminal).
"""
import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


def _default_home() -> Path:
    if os.environ.get("SOUL_AGENT_HOME"):
        return Path(os.environ["SOUL_AGENT_HOME"]).expanduser().resolve()
    return Path.home() / ".soul-agent"


class FileServiceConfig(BaseModel):
    port: int = 8081
    root_paths: list[str] = Field(default_factory=lambda: ["~/.openclaw"])
    max_upload_mb: int = 512


class AgentConfig(BaseModel):
    home: Path = Field(default_factory=_default_home)
    server_url: str = ""
    default_adapter: str = "openclaw"
    default_path: str = "~/.openclaw"
    file_service: FileServiceConfig = Field(default_factory=FileServiceConfig)


def load_config(override_home: Path | None = None) -> tuple[Path, dict[str, Any]]:
    """Load config dir and raw dict from config file."""
    home = override_home or _default_home()
    home = home.expanduser().resolve()
    config_path = home / "config.yaml"
    if not config_path.exists():
        config_path = home / "config.yml"
    raw: dict[str, Any] = {}
    if config_path.exists():
        with open(config_path, encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}
    return home, raw


def get_config(config_home: Path | None = None, raw_override: dict[str, Any] | None = None) -> AgentConfig:
    """Build AgentConfig from env, file and optional override. Env: SOUL_AGENT_HOME, SOUL_AGENT_SERVER_URL, etc."""
    home, file_raw = load_config(override_home=config_home or None)
    raw = {**(raw_override or file_raw)}
    # Env overrides
    if os.environ.get("SOUL_AGENT_SERVER_URL"):
        raw["server_url"] = os.environ["SOUL_AGENT_SERVER_URL"]
    if "file_service" in raw and isinstance(raw["file_service"], dict):
        raw["file_service"] = FileServiceConfig(**raw["file_service"])
    raw.setdefault("home", home)
    return AgentConfig(**{k: v for k, v in raw.items() if k in AgentConfig.model_fields})


def ensure_home(home: Path) -> Path:
    """Create config home dir if not exists."""
    home = home.expanduser().resolve()
    home.mkdir(parents=True, exist_ok=True)
    return home
