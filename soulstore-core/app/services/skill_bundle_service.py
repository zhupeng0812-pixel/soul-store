import hashlib
import io
import json
import posixpath
import zipfile
from dataclasses import dataclass
from typing import Any

from app.config import settings
from app.schemas.skill import parse_skill_md


@dataclass(slots=True)
class BundleValidationResult:
    manifest: dict[str, Any]
    total_bytes: int
    file_count: int
    normalized_extra_files: dict[str, str]
    bundle_sha256: str = ""
    compressed_size: int = 0

    def model_dump(self) -> dict[str, Any]:
        return {
            "manifest": self.manifest,
            "total_bytes": self.total_bytes,
            "file_count": self.file_count,
            "bundle_sha256": self.bundle_sha256,
            "compressed_size": self.compressed_size,
        }


def _normalize_extra_path(path: str) -> str:
    normalized = posixpath.normpath((path or "").strip())
    if not normalized or normalized == ".":
        raise ValueError("extra_files path cannot be empty")
    if normalized.startswith("../") or normalized.startswith("/"):
        raise ValueError("extra_files path must stay within files/")
    if normalized == ".." or "/../" in f"/{normalized}/":
        raise ValueError("extra_files path must stay within files/")
    return normalized


def normalize_extra_files(extra_files: dict[str, str] | None) -> dict[str, str]:
    normalized: dict[str, str] = {}
    for raw_path, content in (extra_files or {}).items():
        path = _normalize_extra_path(raw_path)
        normalized[path] = content or ""
    return normalized


def build_skill_manifest(
    *,
    slug: str,
    version: str,
    skill_content: str,
    requires_env: list[str],
    requires_bins: list[str],
    requires_os: list[str],
    source_type: str,
) -> dict[str, Any]:
    parsed = parse_skill_md(skill_content)
    return {
        "schema_version": 1,
        "slug": slug,
        "version": version,
        "description": parsed.get("description") or "",
        "targets": ["openclaw_instance", "desktop_workspace", "desktop_user"],
        "loader_type": "openclaw_skill",
        "source_type": source_type,
        "requires": {
            "os": requires_os,
            "bins": requires_bins,
            "env": requires_env,
        },
        "desktop": {
            "supported": True,
            "mode": "managed",
        },
    }


def validate_bundle_inputs(
    *,
    slug: str,
    version: str,
    skill_content: str,
    extra_files: dict[str, str] | None,
    requires_env: list[str],
    requires_bins: list[str],
    requires_os: list[str],
    source_type: str,
) -> BundleValidationResult:
    parse_skill_md(skill_content)
    normalized_extra_files = normalize_extra_files(extra_files)
    manifest = build_skill_manifest(
        slug=slug,
        version=version,
        skill_content=skill_content,
        requires_env=requires_env,
        requires_bins=requires_bins,
        requires_os=requires_os,
        source_type=source_type,
    )

    total_bytes = len(skill_content.encode("utf-8"))
    for path, content in normalized_extra_files.items():
        total_bytes += len(path.encode("utf-8")) + len(content.encode("utf-8"))
    if total_bytes > settings.skill_bundle_max_bytes:
        raise ValueError("skill bundle exceeds configured size limit")

    return BundleValidationResult(
        manifest=manifest,
        total_bytes=total_bytes,
        file_count=2 + len(normalized_extra_files),
        normalized_extra_files=normalized_extra_files,
    )


def build_bundle_archive(
    *,
    skill_content: str,
    validation: BundleValidationResult,
) -> tuple[bytes, BundleValidationResult]:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("SKILL.md", skill_content)
        zf.writestr(
            "soulstore-manifest.json",
            json.dumps(validation.manifest, ensure_ascii=False, indent=2),
        )
        for relative_path, content in validation.normalized_extra_files.items():
            zf.writestr(f"files/{relative_path}", content)

    bundle_bytes = buffer.getvalue()
    validation.bundle_sha256 = hashlib.sha256(bundle_bytes).hexdigest()
    validation.compressed_size = len(bundle_bytes)
    return bundle_bytes, validation
