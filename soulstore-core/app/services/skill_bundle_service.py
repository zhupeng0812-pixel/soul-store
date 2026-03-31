import hashlib
import io
import json
import posixpath
import tarfile
import zipfile
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any

from app.config import settings
from app.schemas.skill import parse_skill_md


@dataclass(slots=True)
class BundleFile:
    path: str
    body: bytes
    sha256: str
    size: int
    text_content: str | None = None


@dataclass(slots=True)
class BundleValidationResult:
    manifest: dict[str, Any]
    total_bytes: int
    file_count: int
    normalized_extra_files: dict[str, Any]
    bundle_files: list[BundleFile] = field(default_factory=list)
    bundle_sha256: str = ""
    compressed_size: int = 0

    def model_dump(self) -> dict[str, Any]:
        return {
            "manifest": self.manifest,
            "total_bytes": self.total_bytes,
            "file_count": self.file_count,
            "bundle_sha256": self.bundle_sha256,
            "compressed_size": self.compressed_size,
            "files": {
                bundle_file.path: {
                    "size": bundle_file.size,
                    "sha256": bundle_file.sha256,
                    "kind": "text" if bundle_file.text_content is not None else "binary",
                }
                for bundle_file in self.bundle_files
            },
        }


@dataclass(slots=True)
class ParsedBundleArchive:
    skill_content: str
    parsed_skill_md: dict[str, Any]
    uploaded_manifest: dict[str, Any]
    normalized_extra_files: dict[str, Any]
    bundle_files: list[BundleFile]
    total_bytes: int
    file_count: int
    upload_filename: str
    upload_sha256: str
    upload_size: int


def _normalize_extra_path(path: str) -> str:
    normalized = posixpath.normpath((path or "").strip())
    if not normalized or normalized == ".":
        raise ValueError("extra_files path cannot be empty")
    if normalized.startswith("../") or normalized.startswith("/"):
        raise ValueError("extra_files path must stay within files/")
    if normalized == ".." or "/../" in f"/{normalized}/":
        raise ValueError("extra_files path must stay within files/")
    return normalized


def _build_bundle_file(path: str, body: bytes, *, text_content: str | None = None) -> BundleFile:
    return BundleFile(
        path=path,
        body=body,
        sha256=hashlib.sha256(body).hexdigest(),
        size=len(body),
        text_content=text_content,
    )


def _bundle_file_snapshot(bundle_file: BundleFile) -> dict[str, Any]:
    return {
        "path": bundle_file.path,
        "size": bundle_file.size,
        "sha256": bundle_file.sha256,
        "kind": "text" if bundle_file.text_content is not None else "binary",
    }


def normalize_extra_files(extra_files: dict[str, str] | None) -> tuple[dict[str, str], list[BundleFile]]:
    normalized: dict[str, str] = {}
    bundle_files: list[BundleFile] = []
    for raw_path, content in (extra_files or {}).items():
        path = _normalize_extra_path(raw_path)
        text = content or ""
        normalized[path] = text
        bundle_files.append(_build_bundle_file(path, text.encode("utf-8"), text_content=text))
    return normalized, bundle_files


def _normalize_archive_path(path: str) -> str:
    normalized = posixpath.normpath((path or "").replace("\\", "/").strip())
    if not normalized or normalized in {".", "/"}:
        raise ValueError("bundle contains invalid empty path")
    if normalized.startswith("../") or normalized.startswith("/") or normalized == "..":
        raise ValueError("bundle contains unsafe path")
    if "/../" in f"/{normalized}/":
        raise ValueError("bundle contains unsafe path")
    return normalized


def _should_ignore_archive_entry(path: str) -> bool:
    parts = [part for part in PurePosixPath(path).parts if part]
    if not parts:
        return True
    if parts[0] == "__MACOSX":
        return True
    if parts[-1] == ".DS_Store":
        return True
    return False


def _strip_single_root(entries: list[tuple[str, bytes]]) -> list[tuple[str, bytes]]:
    if not entries:
        return entries
    top_levels = {PurePosixPath(path).parts[0] for path, _ in entries if PurePosixPath(path).parts}
    if len(top_levels) != 1:
        return entries
    root = next(iter(top_levels))
    reserved = {"SKILL.md", "soulstore-manifest.json", "files"}
    if root in reserved:
        return entries
    stripped: list[tuple[str, bytes]] = []
    for path, body in entries:
        parts = PurePosixPath(path).parts
        if len(parts) <= 1:
            stripped.append((path, body))
            continue
        stripped.append((posixpath.join(*parts[1:]), body))
    return stripped


def _read_zip_entries(body: bytes) -> list[tuple[str, bytes]]:
    entries: list[tuple[str, bytes]] = []
    with zipfile.ZipFile(io.BytesIO(body), "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            path = _normalize_archive_path(info.filename)
            if _should_ignore_archive_entry(path):
                continue
            if len(entries) >= 512:
                raise ValueError("bundle contains too many files")
            file_body = zf.read(info)
            entries.append((path, file_body))
    return _strip_single_root(entries)


def _read_tar_entries(body: bytes) -> list[tuple[str, bytes]]:
    entries: list[tuple[str, bytes]] = []
    with tarfile.open(fileobj=io.BytesIO(body), mode="r:*") as tf:
        for member in tf.getmembers():
            if member.isdir():
                continue
            if member.issym() or member.islnk() or member.isdev():
                raise ValueError("bundle contains unsupported link or device entry")
            path = _normalize_archive_path(member.name)
            if _should_ignore_archive_entry(path):
                continue
            if len(entries) >= 512:
                raise ValueError("bundle contains too many files")
            extracted = tf.extractfile(member)
            if extracted is None:
                raise ValueError(f"failed to read archive entry: {path}")
            entries.append((path, extracted.read()))
    return _strip_single_root(entries)


def _decode_skill_md(body: bytes) -> str:
    try:
        return body.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("SKILL.md must be UTF-8 encoded") from exc


def _decode_manifest_json(body: bytes) -> dict[str, Any]:
    try:
        parsed = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Invalid soulstore-manifest.json") from exc
    if not isinstance(parsed, dict):
        raise ValueError("soulstore-manifest.json must be a JSON object")
    return parsed


def _detect_text_marker(body: bytes) -> str | None:
    if not body or b"\x00" in body:
        return None
    try:
        body.decode("utf-8")
    except UnicodeDecodeError:
        return None
    return ""


def parse_bundle_archive(*, filename: str, body: bytes) -> ParsedBundleArchive:
    if not body:
        raise ValueError("bundle file is empty")
    if len(body) > settings.skill_bundle_max_bytes:
        raise ValueError("bundle archive exceeds configured size limit")

    entries: list[tuple[str, bytes]]
    if zipfile.is_zipfile(io.BytesIO(body)):
        entries = _read_zip_entries(body)
    else:
        try:
            entries = _read_tar_entries(body)
        except tarfile.TarError as exc:
            raise ValueError("unsupported bundle format, expected .zip or .tar.gz") from exc

    skill_content: str | None = None
    uploaded_manifest: dict[str, Any] = {}
    bundle_files: list[BundleFile] = []
    normalized_extra_files: dict[str, Any] = {}
    total_bytes = 0

    for path, file_body in entries:
        total_bytes += len(path.encode("utf-8")) + len(file_body)
        if total_bytes > settings.skill_bundle_max_bytes:
            raise ValueError("skill bundle exceeds configured size limit")

        if path == "SKILL.md":
            if skill_content is not None:
                raise ValueError("bundle contains multiple SKILL.md files")
            skill_content = _decode_skill_md(file_body)
            continue

        if path == "soulstore-manifest.json":
            uploaded_manifest = _decode_manifest_json(file_body)
            continue

        extra_path = path[len("files/"):] if path.startswith("files/") else path
        normalized_extra_path = _normalize_extra_path(extra_path)
        bundle_file = _build_bundle_file(
            normalized_extra_path,
            file_body,
            text_content=_detect_text_marker(file_body),
        )
        bundle_files.append(bundle_file)
        normalized_extra_files[normalized_extra_path] = _bundle_file_snapshot(bundle_file)

    if skill_content is None:
        raise ValueError("bundle must contain SKILL.md")

    parsed_skill_md = parse_skill_md(skill_content)
    return ParsedBundleArchive(
        skill_content=skill_content,
        parsed_skill_md=parsed_skill_md,
        uploaded_manifest=uploaded_manifest,
        normalized_extra_files=normalized_extra_files,
        bundle_files=bundle_files,
        total_bytes=total_bytes,
        file_count=2 + len(bundle_files),
        upload_filename=filename,
        upload_sha256=hashlib.sha256(body).hexdigest(),
        upload_size=len(body),
    )


def validate_bundle_archive(
    *,
    parsed_bundle: ParsedBundleArchive,
    slug: str,
    version: str,
    requires_env: list[str],
    requires_bins: list[str],
    requires_os: list[str],
    source_type: str,
) -> BundleValidationResult:
    manifest = build_skill_manifest(
        slug=slug,
        version=version,
        skill_content=parsed_bundle.skill_content,
        requires_env=requires_env,
        requires_bins=requires_bins,
        requires_os=requires_os,
        source_type=source_type,
    )
    return BundleValidationResult(
        manifest=manifest,
        total_bytes=parsed_bundle.total_bytes,
        file_count=parsed_bundle.file_count,
        normalized_extra_files=parsed_bundle.normalized_extra_files,
        bundle_files=parsed_bundle.bundle_files,
    )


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
        "credentials": parsed.get("credentials") or [],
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
    normalized_extra_files, bundle_files = normalize_extra_files(extra_files)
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
    for bundle_file in bundle_files:
        total_bytes += len(bundle_file.path.encode("utf-8")) + bundle_file.size
    if total_bytes > settings.skill_bundle_max_bytes:
        raise ValueError("skill bundle exceeds configured size limit")

    return BundleValidationResult(
        manifest=manifest,
        total_bytes=total_bytes,
        file_count=2 + len(bundle_files),
        normalized_extra_files=normalized_extra_files,
        bundle_files=bundle_files,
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
        for bundle_file in validation.bundle_files:
            zf.writestr(f"files/{bundle_file.path}", bundle_file.body)

    bundle_bytes = buffer.getvalue()
    validation.bundle_sha256 = hashlib.sha256(bundle_bytes).hexdigest()
    validation.compressed_size = len(bundle_bytes)
    return bundle_bytes, validation
