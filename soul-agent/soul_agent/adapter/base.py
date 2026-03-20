"""Abstract adapter: Core soul <-> agent-specific file layout."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Soul as returned by Core API (subset we care about for sync)
SoulDict = dict[str, Any]  # id, name, version, soul, identity, user, agents, bootstrap, tools, heartbeat, memory
SYNC_FIELDS = ("soul", "identity", "user", "agents", "bootstrap", "tools", "heartbeat", "memory")


@dataclass
class SoulDiff:
    """Fields that differ between remote soul and local path (for push)."""
    name: str | None = None
    soul: str | None = None
    identity: str | None = None
    user: str | None = None
    agents: str | None = None
    bootstrap: str | None = None
    tools: str | None = None
    heartbeat: str | None = None
    memory: str | None = None
    change_summary: str = ""

    def to_push_payload(self, soul_id: str, base_version: int) -> dict[str, Any]:
        out: dict[str, Any] = {"soul_id": soul_id, "base_version": base_version}
        if self.name is not None:
            out["name"] = self.name
        if self.soul is not None:
            out["soul"] = self.soul
        if self.identity is not None:
            out["identity"] = self.identity
        if self.user is not None:
            out["user"] = self.user
        if self.agents is not None:
            out["agents"] = self.agents
        if self.bootstrap is not None:
            out["bootstrap"] = self.bootstrap
        if self.tools is not None:
            out["tools"] = self.tools
        if self.heartbeat is not None:
            out["heartbeat"] = self.heartbeat
        if self.memory is not None:
            out["memory"] = self.memory
        if self.change_summary:
            out["change_summary"] = self.change_summary
        return out

    def has_changes(self) -> bool:
        return any(
            getattr(self, f) is not None
            for f in ("name", "soul", "identity", "user", "agents", "bootstrap", "tools", "heartbeat", "memory")
        )


class AgentAdapter(ABC):
    """Convert Core soul JSON to/from agent-specific files."""

    @abstractmethod
    def name(self) -> str:
        """Adapter identifier, e.g. 'openclaw'."""

    @abstractmethod
    def detect(self, base_path: Path) -> bool:
        """Return True if base_path looks like this agent's root."""

    @abstractmethod
    def export_soul(self, soul: SoulDict, target_path: Path) -> None:
        """Write soul fields to target_path (e.g. SOUL.md, IDENTITY.md)."""

    @abstractmethod
    def export_soul_fields(
        self,
        soul: SoulDict,
        target_path: Path,
        fields: tuple[str, ...] | list[str] | None = None,
    ) -> None:
        """Write selected soul fields to target_path."""

    @abstractmethod
    def import_soul(self, source_path: Path) -> SoulDict:
        """Read agent files under source_path and return soul dict (id/name/version can be placeholders)."""

    @abstractmethod
    def watch_paths(self, base_path: Path) -> list[Path]:
        """Paths to watch for changes (relative or absolute)."""

    @abstractmethod
    def diff(self, soul: SoulDict, base_path: Path) -> SoulDiff:
        """Compare current soul with local files; return fields that differ (for push)."""

    @abstractmethod
    def file_path_for_field(self, field_name: str, base_path: Path) -> Path:
        """Return the absolute backing file path for a given soul field."""
