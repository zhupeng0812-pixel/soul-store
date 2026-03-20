"""OpenClaw: SOUL.md, IDENTITY.md, USER.md, etc."""
from pathlib import Path

from soul_agent.adapter.base import AgentAdapter, SYNC_FIELDS, SoulDict, SoulDiff

OPENCLAW_FILES = [
    "SOUL.md",
    "IDENTITY.md",
    "USER.md",
    "AGENTS.md",
    "BOOTSTRAP.md",
    "TOOLS.md",
    "HEARTBEAT.md",
    "MEMORY.md",
]
FIELD_TO_FILE = {
    "soul": "SOUL.md",
    "identity": "IDENTITY.md",
    "user": "USER.md",
    "agents": "AGENTS.md",
    "bootstrap": "BOOTSTRAP.md",
    "tools": "TOOLS.md",
    "heartbeat": "HEARTBEAT.md",
    "memory": "MEMORY.md",
}


class OpenClawAdapter(AgentAdapter):
    def name(self) -> str:
        return "openclaw"

    def detect(self, base_path: Path) -> bool:
        base_path = base_path.expanduser().resolve()
        if not base_path.is_dir():
            return False
        # At least one of the known files
        for f in OPENCLAW_FILES:
            if (base_path / f).exists():
                return True
        return False

    def export_soul(self, soul: SoulDict, target_path: Path) -> None:
        self.export_soul_fields(soul, target_path)

    def export_soul_fields(
        self,
        soul: SoulDict,
        target_path: Path,
        fields: tuple[str, ...] | list[str] | None = None,
    ) -> None:
        target_path = target_path.expanduser().resolve()
        target_path.mkdir(parents=True, exist_ok=True)
        field_names = tuple(fields or SYNC_FIELDS)
        for field_name in field_names:
            filename = FIELD_TO_FILE[field_name]
            content = soul.get(field_name) or ""
            (target_path / filename).write_text(content, encoding="utf-8")

    def import_soul(self, source_path: Path) -> SoulDict:
        source_path = source_path.expanduser().resolve()
        out: SoulDict = {
            "id": None,
            "name": "",
            "version": 0,
            "soul": "",
            "identity": "",
            "user": "",
            "agents": "",
            "bootstrap": "",
            "tools": "",
            "heartbeat": "",
            "memory": "",
        }
        for field_name, filename in FIELD_TO_FILE.items():
            p = source_path / filename
            if p.exists():
                out[field_name] = p.read_text(encoding="utf-8")
        return out

    def watch_paths(self, base_path: Path) -> list[Path]:
        base_path = base_path.expanduser().resolve()
        out = []
        for f in OPENCLAW_FILES:
            p = base_path / f
            if p.exists() or True:
                out.append(p)
        return out

    def diff(self, soul: SoulDict, base_path: Path) -> SoulDiff:
        base_path = base_path.expanduser().resolve()
        local = self.import_soul(base_path)
        diff = SoulDiff()
        for field_name in FIELD_TO_FILE:
            remote_val = soul.get(field_name) or ""
            local_val = local.get(field_name) or ""
            if remote_val != local_val:
                setattr(diff, field_name, local_val)
        # OpenClaw has no name file; do not set diff.name from local
        return diff

    def file_path_for_field(self, field_name: str, base_path: Path) -> Path:
        base_path = base_path.expanduser().resolve()
        return base_path / FIELD_TO_FILE[field_name]
