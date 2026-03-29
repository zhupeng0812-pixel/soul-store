#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
from datetime import datetime
from pathlib import Path
from string import Template
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[3]
SERVICE_ROOT = Path(__file__).resolve().parents[1]
COOL_APP_ROOT = REPO_ROOT / "services" / "dingtalk-docs-cool-app"
COOL_APP_DIST_ROOT = COOL_APP_ROOT / "dist"
TEMPLATE_PATH = SERVICE_ROOT / "deploy" / "docker-compose.vertex.yml.tmpl"
DEFAULT_SERVER_NAME = "vertex阿里云转发"
DEFAULT_REMOTE_ROOT = "/opt/dingtalk-gateway"
DEFAULT_PORT = 8096
DEPLOYMENT_RECORD_PATH = REPO_ROOT / "docs" / "skills" / "dingtalk" / "deployment-records.md"
SERVER_MANAGER_ROOT = Path.home() / ".codex" / "skills" / "server-manager"
SERVER_MANAGER_CONFIG_PATH = SERVER_MANAGER_ROOT / "config.json"

ALIASES = {
    "SOULSTORE_DINGTALK_GATEWAY_BASE_URL": "DINGTALK_GATEWAY_BASE_URL",
    "SOULSTORE_DINGTALK_APP_KEY": "DINGTALK_GATEWAY_APP_KEY",
    "SOULSTORE_DINGTALK_APP_SECRET": "DINGTALK_GATEWAY_APP_SECRET",
    "SOULSTORE_DINGTALK_AGENT_ID": "DINGTALK_GATEWAY_AGENT_ID",
    "SOULSTORE_DINGTALK_DOCS_AUTH_REDIRECT_URI": "DINGTALK_GATEWAY_DOCS_AUTH_REDIRECT_URI",
    "SOULSTORE_DINGTALK_DOCS_READ_META_SCOPE": "DINGTALK_GATEWAY_DOCS_READ_META_SCOPE",
    "SOULSTORE_DINGTALK_DOCS_CREATE_FOLDER_SCOPE": "DINGTALK_GATEWAY_DOCS_CREATE_FOLDER_SCOPE",
    "SOULSTORE_DINGTALK_DOCS_OVERWRITE_SCOPE": "DINGTALK_GATEWAY_DOCS_OVERWRITE_SCOPE",
    "SOULSTORE_DINGTALK_DOCS_WORKBOOK_READ_SCOPE": "DINGTALK_GATEWAY_DOCS_WORKBOOK_READ_SCOPE",
    "SOULSTORE_DINGTALK_DOCS_WORKBOOK_WRITE_SCOPE": "DINGTALK_GATEWAY_DOCS_WORKBOOK_WRITE_SCOPE",
}

ALLOWED_ENV_KEYS = [
    "DINGTALK_GATEWAY_DATABASE_PATH",
    "DINGTALK_GATEWAY_INTERNAL_TOKEN",
    "DINGTALK_GATEWAY_BASE_URL",
    "DINGTALK_GATEWAY_CALLBACK_SIGNING_SECRET",
    "DINGTALK_GATEWAY_CALLBACK_SIGNING_HEADER",
    "DINGTALK_GATEWAY_APP_KEY",
    "DINGTALK_GATEWAY_APP_SECRET",
    "DINGTALK_GATEWAY_AGENT_ID",
    "DINGTALK_GATEWAY_STREAM_LOCAL_IP",
    "DINGTALK_GATEWAY_STREAM_RECONNECT_DELAY_SECONDS",
    "DINGTALK_GATEWAY_DOCS_AUTH_REDIRECT_URI",
    "DINGTALK_GATEWAY_DOCS_AUTH_REQUEST_TTL_SECONDS",
    "DINGTALK_GATEWAY_DOCS_EXECUTION_LAUNCH_TTL_SECONDS",
    "DINGTALK_GATEWAY_DOCS_READ_META_SCOPE",
    "DINGTALK_GATEWAY_DOCS_CREATE_FOLDER_SCOPE",
    "DINGTALK_GATEWAY_DOCS_OVERWRITE_SCOPE",
    "DINGTALK_GATEWAY_DOCS_WORKBOOK_READ_SCOPE",
    "DINGTALK_GATEWAY_DOCS_WORKBOOK_WRITE_SCOPE",
]


def parse_env_file(path: Path) -> dict[str, str]:
    data: dict[str, str] = {}
    if not path.exists():
        return data
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        data[key.strip()] = value.strip()
    return data


def collect_local_gateway_env(candidate_paths: list[Path]) -> dict[str, str]:
    collected: dict[str, str] = {}
    for path in candidate_paths:
        if not path.exists():
            continue
        for raw_key, raw_value in parse_env_file(path).items():
            canonical_key = ALIASES.get(raw_key, raw_key)
            if canonical_key not in ALLOWED_ENV_KEYS:
                continue
            if canonical_key not in collected:
                collected[canonical_key] = raw_value
    for raw_key, raw_value in os.environ.items():
        canonical_key = ALIASES.get(raw_key, raw_key)
        if canonical_key not in ALLOWED_ENV_KEYS:
            continue
        if canonical_key not in collected and raw_value:
            collected[canonical_key] = raw_value
    return collected


def render_remote_env(env_data: dict[str, str], *, remote_root: str) -> str:
    merged = dict(env_data)
    merged["DINGTALK_GATEWAY_DATABASE_PATH"] = "/data/dingtalk-gateway.sqlite3"
    ordered_lines = [f"{key}={merged[key]}" for key in ALLOWED_ENV_KEYS if key in merged]
    return "\n".join(ordered_lines) + "\n"


def render_compose(*, remote_root: str, port: int) -> str:
    template = Template(TEMPLATE_PATH.read_text(encoding="utf-8"))
    return template.substitute(remote_root=remote_root, port=str(port))


def append_deployment_record(record_path: Path, record: dict[str, Any]) -> None:
    header = "# DingTalk Gateway Deployment Records\n\n"
    active_target = "\n".join(
        [
            "## Active Target",
            "",
            f"- Server: `{record['server_name']}`",
            f"- Host: `{record['host']}`",
            f"- Remote Root: `{record['remote_root']}`",
            f"- Port: `{record['port']}`",
            f"- Script: `{record['script_path']}`",
            f"- Last Status: `{record['status']}`",
            f"- Last Checked At: `{record['timestamp']}`",
            "",
        ]
    )
    history_heading = "## History\n"
    history_entry = "\n".join(
        [
            f"### {record['timestamp']}",
            "",
            f"- Server: `{record['server_name']}`",
            f"- Host: `{record['host']}`",
            f"- Remote Root: `{record['remote_root']}`",
            f"- Port: `{record['port']}`",
            f"- Script: `{record['script_path']}`",
            f"- Status: `{record['status']}`",
            f"- Healthz: `{record['healthz']}`",
            f"- Notes: {record['notes']}",
            "",
        ]
    )

    existing_history = ""
    if record_path.exists():
        existing = record_path.read_text(encoding="utf-8")
        if history_heading in existing:
            existing_history = existing.split(history_heading, 1)[1].strip()
            if existing_history == "暂无实际部署记录。":
                existing_history = ""
            elif existing_history.startswith("暂无实际部署记录。\n"):
                existing_history = existing_history.removeprefix("暂无实际部署记录。\n").strip()

    content = header + active_target + history_heading + "\n"
    if existing_history:
        content += existing_history + "\n\n"
    content += history_entry
    record_path.parent.mkdir(parents=True, exist_ok=True)
    record_path.write_text(content, encoding="utf-8")


def get_server_config(server_name: str) -> dict[str, Any]:
    if not SERVER_MANAGER_CONFIG_PATH.exists():
        raise FileNotFoundError(f"server-manager config not found: {SERVER_MANAGER_CONFIG_PATH}")
    payload = json.loads(SERVER_MANAGER_CONFIG_PATH.read_text(encoding="utf-8"))
    server = payload.get("servers", {}).get(server_name)
    if not server:
        raise KeyError(f"server profile not found: {server_name}")
    return server


def system_python() -> str:
    base_python = Path(sys.base_prefix) / "bin" / "python3"
    if base_python.exists():
        return str(base_python)
    resolved = shutil.which("python3")
    if resolved:
        return resolved
    return sys.executable


class ServerManagerSSHClient:
    def __init__(self, server_name: str):
        self.server_name = server_name

    def _call(self, mode: str, *args: str) -> tuple[bool, str]:
        script = (
            "import json, sys\n"
            f"sys.path.insert(0, {str(SERVER_MANAGER_ROOT)!r})\n"
            "from src.ssh_client import SSHClient\n"
            "client = SSHClient(sys.argv[1])\n"
            "mode = sys.argv[2]\n"
            "if mode == 'exec':\n"
            "    success, output = client.execute_raw(sys.argv[3], use_sudo=bool(client.server.get('sudo_password')))\n"
            "elif mode == 'copy':\n"
            "    success, output = client.copy_files(sys.argv[3], sys.argv[4])\n"
            "else:\n"
            "    raise SystemExit(f'unsupported mode: {mode}')\n"
            "print(json.dumps({'success': success, 'output': output}, ensure_ascii=False))\n"
        )
        result = subprocess.run(
            [system_python(), "-c", script, self.server_name, mode, *args],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            return False, (result.stderr or result.stdout).strip()
        payload = json.loads(result.stdout or "{}")
        return bool(payload.get("success")), str(payload.get("output", ""))

    def execute_raw(self, command: str) -> tuple[bool, str]:
        return self._call("exec", command)

    def copy_files(self, local_path: str, remote_path: str) -> tuple[bool, str]:
        return self._call("copy", local_path, remote_path)


def load_ssh_client(server_name: str) -> ServerManagerSSHClient:
    if not SERVER_MANAGER_ROOT.exists():
        raise FileNotFoundError(f"server-manager skill not found: {SERVER_MANAGER_ROOT}")
    return ServerManagerSSHClient(server_name)


def shell_quote(value: str) -> str:
    return shlex.quote(value)


def create_service_archive() -> Path:
    if not COOL_APP_DIST_ROOT.exists():
        raise FileNotFoundError(f"cool app dist not found: {COOL_APP_DIST_ROOT}")
    staging = tempfile.NamedTemporaryFile(prefix="dingtalk-gateway-", suffix=".tar.gz", delete=False)
    archive_path = Path(staging.name)
    staging.close()
    with tempfile.TemporaryDirectory(prefix="dingtalk-gateway-stage-") as staging_dir:
        stage_root = Path(staging_dir)
        for relative_path in ["Dockerfile", "pyproject.toml", "README.md"]:
            shutil.copy2(SERVICE_ROOT / relative_path, stage_root / relative_path)
        shutil.copytree(SERVICE_ROOT / "app", stage_root / "app")
        shutil.copytree(COOL_APP_DIST_ROOT, stage_root / "app" / "cool_app_dist")
        with tarfile.open(archive_path, "w:gz") as tar:
            for relative_path in ["Dockerfile", "pyproject.toml", "README.md", "app"]:
                tar.add(stage_root / relative_path, arcname=relative_path)
    return archive_path


def candidate_env_paths() -> list[Path]:
    return [
        SERVICE_ROOT / ".env",
        REPO_ROOT / ".env",
    ]


def healthcheck_python(port: int) -> str:
    return (
        "python3 - <<'PY'\n"
        "import json\n"
        "import time\n"
        "import urllib.request\n"
        "\n"
        f"url = 'http://127.0.0.1:{port}/healthz'\n"
        "last_error = None\n"
        "for _ in range(15):\n"
        "    try:\n"
        "        with urllib.request.urlopen(url, timeout=3) as resp:\n"
        "            body = resp.read().decode('utf-8')\n"
        "        payload = json.loads(body)\n"
        "        if payload.get('ok'):\n"
        "            print(body)\n"
        "            raise SystemExit(0)\n"
        "        last_error = body\n"
        "    except Exception as exc:\n"
        "        last_error = str(exc)\n"
        "    time.sleep(2)\n"
        "raise SystemExit(last_error)\n"
        "PY"
    )


def remote_connect_probe_python(port: int) -> str:
    return (
        "python3 - <<'PY'\n"
        "import json\n"
        "import socket\n"
        "\n"
        "sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)\n"
        "sock.settimeout(1)\n"
        f"result = sock.connect_ex(('127.0.0.1', {port}))\n"
        "sock.close()\n"
        "print(json.dumps({'port_open': result == 0}))\n"
        "PY"
    )


def remote_check(*, server_name: str, remote_root: str, port: int) -> dict[str, Any]:
    ssh = load_ssh_client(server_name)
    checks: dict[str, Any] = {}
    success, output = ssh.execute_raw("docker --version && docker compose version && python3 --version")
    checks["runtime_ready"] = success
    checks["runtime_output"] = output.strip()
    success, output = ssh.execute_raw(remote_connect_probe_python(port))
    checks["port_probe_ok"] = success
    checks["port_probe"] = output.strip()
    success, output = ssh.execute_raw(f"test -d {shell_quote(remote_root)} && echo exists || echo missing")
    checks["remote_root_state"] = output.strip() if success else output.strip()
    return checks


def compose_rollout_command(*, remote_root: str) -> str:
    return (
        f"cd {shell_quote(remote_root)}"
        " && docker compose down --remove-orphans"
        " && docker compose up -d"
    )


def deploy(*, server_name: str, remote_root: str, port: int, record_path: Path, note: str) -> dict[str, Any]:
    server = get_server_config(server_name)
    ssh = load_ssh_client(server_name)
    env_data = collect_local_gateway_env(candidate_env_paths())
    rendered_env = render_remote_env(env_data, remote_root=remote_root)
    rendered_compose = render_compose(remote_root=remote_root, port=port)
    archive_path = create_service_archive()
    timestamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
    remote_archive = f"/tmp/dingtalk-gateway-{timestamp}.tar.gz"
    remote_env_tmp = f"/tmp/dingtalk-gateway-{timestamp}.env"
    remote_compose_tmp = f"/tmp/dingtalk-gateway-{timestamp}.compose.yml"
    health_output = ""
    env_synced = False
    try:
        success, output = ssh.execute_raw(
            " && ".join(
                [
                    f"mkdir -p {shell_quote(remote_root)}",
                    f"mkdir -p {shell_quote(remote_root + '/data')}",
                    f"mkdir -p {shell_quote(remote_root + '/logs')}",
                    f"mkdir -p {shell_quote(remote_root + '/backups/' + timestamp)}",
                    f"if [ -f {shell_quote(remote_root + '/docker-compose.yml')} ]; then cp {shell_quote(remote_root + '/docker-compose.yml')} {shell_quote(remote_root + '/backups/' + timestamp + '/docker-compose.yml')}; fi",
                    f"if [ -f {shell_quote(remote_root + '/.env')} ]; then cp {shell_quote(remote_root + '/.env')} {shell_quote(remote_root + '/backups/' + timestamp + '/.env')}; fi",
                ]
            )
        )
        if not success:
            raise RuntimeError(output.strip())

        success, output = ssh.copy_files(str(archive_path), remote_archive)
        if not success:
            raise RuntimeError(output.strip())

        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".env", delete=False) as handle:
            handle.write(rendered_env)
            local_env_path = Path(handle.name)
        try:
            success, output = ssh.copy_files(str(local_env_path), remote_env_tmp)
            if not success:
                raise RuntimeError(output.strip())
            success, output = ssh.execute_raw(
                f"mv {shell_quote(remote_env_tmp)} {shell_quote(remote_root + '/.env')}"
            )
            if not success:
                raise RuntimeError(output.strip())
            env_synced = True
        finally:
            local_env_path.unlink(missing_ok=True)

        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".yml", delete=False) as handle:
            handle.write(rendered_compose)
            local_compose_path = Path(handle.name)
        try:
            success, output = ssh.copy_files(str(local_compose_path), remote_compose_tmp)
            if not success:
                raise RuntimeError(output.strip())
        finally:
            local_compose_path.unlink(missing_ok=True)

        extract_cmd = " && ".join(
            [
                f"rm -rf {shell_quote(remote_root + '/app')}",
                f"mkdir -p {shell_quote(remote_root + '/app')}",
                f"tar -xzf {shell_quote(remote_archive)} -C {shell_quote(remote_root + '/app')}",
                f"mv {shell_quote(remote_compose_tmp)} {shell_quote(remote_root + '/docker-compose.yml')}",
                f"rm -f {shell_quote(remote_archive)}",
            ]
        )
        success, output = ssh.execute_raw(extract_cmd)
        if not success:
            raise RuntimeError(output.strip())

        success, output = ssh.execute_raw(compose_rollout_command(remote_root=remote_root))
        if not success:
            raise RuntimeError(output.strip())

        success, health_output = ssh.execute_raw(healthcheck_python(port))
        if not success:
            raise RuntimeError(health_output.strip())

        result = {
            "timestamp": datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"),
            "server_name": server_name,
            "host": server["host"],
            "remote_root": remote_root,
            "port": port,
            "script_path": "scripts/deploy/deploy-dingtalk-gateway-vertex.sh",
            "status": "success",
            "healthz": health_output.strip(),
            "notes": f"{note}; env_synced={env_synced}",
        }
        append_deployment_record(record_path, result)
        return result
    except Exception as exc:
        result = {
            "timestamp": datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"),
            "server_name": server_name,
            "host": server["host"],
            "remote_root": remote_root,
            "port": port,
            "script_path": "scripts/deploy/deploy-dingtalk-gateway-vertex.sh",
            "status": "failed",
            "healthz": health_output.strip() or str(exc),
            "notes": note,
        }
        append_deployment_record(record_path, result)
        raise
    finally:
        archive_path.unlink(missing_ok=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Deploy DingTalk gateway to vertex forwarding server")
    parser.add_argument("--server-name", default=DEFAULT_SERVER_NAME)
    parser.add_argument("--remote-root", default=DEFAULT_REMOTE_ROOT)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("dry-run")
    subparsers.add_parser("remote-check")

    deploy_parser = subparsers.add_parser("deploy")
    deploy_parser.add_argument("--note", default="manual deploy")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    server = get_server_config(args.server_name)
    if args.command == "dry-run":
        payload = {
            "ok": True,
            "server_name": args.server_name,
            "host": server["host"],
            "remote_root": args.remote_root,
            "port": args.port,
            "env_keys": sorted(collect_local_gateway_env(candidate_env_paths()).keys()),
            "compose_preview": render_compose(remote_root=args.remote_root, port=args.port),
        }
    elif args.command == "remote-check":
        payload = {
            "ok": True,
            "server_name": args.server_name,
            "host": server["host"],
            "remote_root": args.remote_root,
            "port": args.port,
            "checks": remote_check(server_name=args.server_name, remote_root=args.remote_root, port=args.port),
        }
    elif args.command == "deploy":
        result = deploy(
            server_name=args.server_name,
            remote_root=args.remote_root,
            port=args.port,
            record_path=DEPLOYMENT_RECORD_PATH,
            note=args.note,
        )
        payload = {"ok": True, "data": result}
    else:
        raise AssertionError(f"unsupported command: {args.command}")

    sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2))
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
