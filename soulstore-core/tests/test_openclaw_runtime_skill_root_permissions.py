import json
import shlex
import stat
import subprocess
import tempfile
from pathlib import Path

from app.api import openclaw_files


def test_app_skills_inspect_command_skips_inaccessible_roots():
    with tempfile.TemporaryDirectory(prefix="openclaw-skill-roots-", dir="/tmp") as temp_dir:
        temp_root = Path(temp_dir)
        locked_home = temp_root / "locked-home"
        inaccessible_root = locked_home / ".openclaw" / "workspace" / "skills"
        managed_root = temp_root / "managed-home" / ".openclaw" / "skills"
        bundled_root = temp_root / "app" / "skills"

        (inaccessible_root / "hidden-skill").mkdir(parents=True)
        (managed_root / "managed-alpha").mkdir(parents=True)
        (bundled_root / "bundled-beta").mkdir(parents=True)
        (managed_root / "managed-alpha" / "SKILL.md").write_text(
            "---\ndescription: Managed Alpha\n---\n",
            encoding="utf-8",
        )
        (bundled_root / "bundled-beta" / "SKILL.md").write_text(
            "---\ndescription: Bundled Beta\n---\n",
            encoding="utf-8",
        )

        locked_home.chmod(0)
        try:
            command = openclaw_files._build_app_skills_inspect_command(
                "openclaw-test",
                [
                    {"scope": "workspace", "path": str(inaccessible_root)},
                    {"scope": "managed", "path": str(managed_root)},
                    {"scope": "bundled", "path": str(bundled_root)},
                ],
            )
            tokens = shlex.split(command)
            script = tokens[tokens.index("-e") + 1]
            result = subprocess.run(
                ["node", "-e", script],
                capture_output=True,
                text=True,
                check=False,
            )
        finally:
            locked_home.chmod(stat.S_IRWXU)

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)

    assert payload["root"] == str(managed_root)
    assert payload["root_exists"] is True
    assert payload["roots"] == [
        {"scope": "workspace", "path": str(inaccessible_root), "exists": False},
        {"scope": "managed", "path": str(managed_root), "exists": True},
        {"scope": "bundled", "path": str(bundled_root), "exists": True},
    ]
    assert [item["slug"] for item in payload["entries"]] == ["bundled-beta", "managed-alpha"]
    assert payload["entries"][0]["source_root"] == str(bundled_root)
    assert payload["entries"][1]["source_root"] == str(managed_root)
