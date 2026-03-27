from app.services import openclaw_environment_service as env_svc


def test_apt_get_command_forces_ipv4_and_network_timeouts():
    assert "-o Acquire::ForceIPv4=true" in env_svc.APT_GET_CMD
    assert "-o Acquire::http::Timeout=30" in env_svc.APT_GET_CMD
    assert "-o Acquire::https::Timeout=30" in env_svc.APT_GET_CMD


def test_go_recipe_uses_ipv4_dl_google_fallback():
    script = env_svc.RECIPE_SPECS["install-go-toolchain"]["script"]

    assert "go.dev" not in script
    assert 'curl -4 -fsSL "https://dl.google.com/go/go${go_version}.linux-${go_arch}.tar.gz"' in script
    assert 'go_version="${SOULSTORE_GO_VERSION:-1.24.1}"' in script


def test_build_install_command_enforces_remote_timeout_before_ssh_timeout():
    command = env_svc._build_install_command(
        "openclaw-test",
        "install-go-toolchain",
        timeout_seconds=900,
    )

    assert "timeout --signal=TERM" in command
    assert "--kill-after=10s 885s docker exec -u 0 openclaw-test" in command
