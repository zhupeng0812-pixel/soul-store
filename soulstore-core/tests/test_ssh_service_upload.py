import uuid
from pathlib import Path

import pytest

from app.services import ssh_service


@pytest.mark.asyncio
async def test_upload_file_overwrites_readonly_target_for_local_ecs(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
):
    source = tmp_path / "source.txt"
    source.write_text("new-content", encoding="utf-8")

    target = tmp_path / "nested" / "target.txt"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("old-content", encoding="utf-8")
    target.chmod(0o444)

    async def fake_build_conn_kw(*args, **kwargs):
        return {"host": "localhost"}

    monkeypatch.setattr(ssh_service, "_build_conn_kw", fake_build_conn_kw)

    await ssh_service.upload_file(None, uuid.uuid4(), str(source), str(target))

    assert target.read_text(encoding="utf-8") == "new-content"
