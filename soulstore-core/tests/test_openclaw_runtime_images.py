from pathlib import Path


PROJECT_ROOT = Path(__file__).parent.parent.parent
DOCKER_ROOT = PROJECT_ROOT / "docker" / "openclaw"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_openclaw_runtime_directories_exist():
    assert (DOCKER_ROOT / "base").exists()
    assert (DOCKER_ROOT / "devtools").exists()
    assert (DOCKER_ROOT / "browser").exists()


def test_base_dockerfile_uses_upstream_arg_and_restores_node_user():
    content = _read(DOCKER_ROOT / "base" / "Dockerfile")
    assert "ARG OPENCLAW_UPSTREAM_IMAGE=" in content
    assert "FROM ${OPENCLAW_UPSTREAM_IMAGE}" in content
    assert "USER root" in content
    assert "USER node" in content


def test_devtools_dockerfile_installs_required_binaries():
    content = _read(DOCKER_ROOT / "devtools" / "Dockerfile")
    assert "FROM ghcr.io/openclaw/openclaw:latest" in content
    for package in ("git", "curl", "jq", "ripgrep", "python3", "zip", "unzip", "procps"):
        assert package in content


def test_browser_dockerfile_installs_chromium_and_fonts():
    content = _read(DOCKER_ROOT / "browser" / "Dockerfile")
    assert "FROM ghcr.io/openclaw/openclaw:latest" in content
    for package in ("chromium", "fonts-noto-cjk", "fonts-noto-color-emoji", "fonts-liberation"):
        assert package in content
    for package in ("git", "jq", "ripgrep", "python3", "zip", "unzip", "procps"):
        assert package in content


def test_smoke_scripts_exist():
    assert (DOCKER_ROOT / "base" / "smoke.sh").exists()
    assert (DOCKER_ROOT / "devtools" / "smoke.sh").exists()
    assert (DOCKER_ROOT / "browser" / "smoke.sh").exists()


def test_readme_records_repo_mapping_and_ocr_deferred():
    content = _read(DOCKER_ROOT / "README.md")
    assert "openclaw-runtime-base" in content
    assert "openclaw-runtime-devtools" in content
    assert "openclaw-runtime-browser" in content
    assert "openclaw-runtime-ocr" in content
    assert "pending" in content
