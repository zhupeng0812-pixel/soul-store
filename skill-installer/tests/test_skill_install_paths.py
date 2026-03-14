from __future__ import annotations

import importlib.util
from pathlib import Path
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


def load_module(filename: str, module_name: str):
    spec = importlib.util.spec_from_file_location(module_name, SCRIPTS_DIR / filename)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load module: {filename}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


install_module = load_module("install-skill-from-github.py", "skill_installer_install")
list_module = load_module("list-skills.py", "skill_installer_list")


def test_install_default_dest_is_app_skills():
    assert install_module._default_dest() == "/app/skills"


def test_install_rejects_non_app_skills_dest():
    with pytest.raises(install_module.InstallError, match="/app/skills"):
        install_module._resolve_dest_root("D:/tmp/skills")


def test_install_accepts_app_skills_dest():
    assert install_module._resolve_dest_root("/app/skills/") == "/app/skills"


def test_list_skills_reads_installed_entries_from_app_skills(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(list_module, "SKILLS_ROOT", "/app/skills")
    monkeypatch.setattr(list_module.os, "listdir", lambda value: ["alpha", "beta.txt", "gamma"])
    allowed_dirs = {
        list_module.os.path.normpath("/app/skills"),
        list_module.os.path.normpath("/app/skills/alpha"),
        list_module.os.path.normpath("/app/skills/gamma"),
    }
    monkeypatch.setattr(
        list_module.os.path,
        "isdir",
        lambda value: list_module.os.path.normpath(value) in allowed_dirs,
    )

    assert list_module._installed_skills() == {"alpha", "gamma"}
