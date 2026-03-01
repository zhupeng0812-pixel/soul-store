"""SSH 连接测试与远程命令执行。"""
import asyncio
import logging
import time
import uuid

import asyncssh

from app.schemas.ecs import SshExecResponse, SshTestResult
from app.services import ecs_service as ecs_svc
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

MAX_STDOUT_SIZE = 1024 * 1024  # 1MB
MAX_STDERR_SIZE = 1024 * 1024  # 1MB


def _truncate(s: str, max_size: int) -> str:
    if len(s) <= max_size:
        return s
    return s[:max_size] + "\n... (truncated)"


def _wrap_login_shell(command: str) -> str:
    """将命令包装在登录 shell 中执行，以加载 .zprofile/.zshrc 中的 PATH（Homebrew、nvm 等）。"""
    # 单引号转义：' -> '\''
    escaped = command.replace("'", "'\"'\"'")
    return f"zsh -l -c '{escaped}'"


async def test_connection(
    db: AsyncSession,
    ecs_id: uuid.UUID,
) -> SshTestResult:
    host, port, username, auth_type, password, private_key, passphrase = (
        await ecs_svc.get_ssh_credentials(db, ecs_id)
    )
    try:
        conn_kw: dict = {
            "host": host,
            "port": port,
            "username": username,
            # 允许首次连接或未在 known_hosts 中的 ECS，避免 "Host key is not trusted" 报错
            "known_hosts": None,
        }
        if auth_type == "key" and private_key:
            key_data = private_key.encode() if isinstance(private_key, str) else private_key
            conn_kw["client_keys"] = [asyncssh.import_private_key(key_data, passphrase or "")]
        else:
            if password:
                conn_kw["password"] = password
            else:
                return SshTestResult(success=False, message="No password or private key configured")

        async with asyncssh.connect(**conn_kw) as conn:
            result = await conn.run(
                "hostname && cat /etc/os-release 2>/dev/null | head -5 || true && uname -r && uptime 2>/dev/null || true",
                timeout=15,
            )
            out = (result.stdout or "").strip()
            lines = out.split("\n")
            server_info = {
                "hostname": lines[0] if lines else "",
                "os": lines[1] if len(lines) > 1 else "",
                "kernel": lines[-2] if len(lines) > 2 else "",
                "uptime": lines[-1] if lines else "",
            }
            return SshTestResult(
                success=True,
                message="SSH 连接成功",
                server_info=server_info,
            )
    except asyncssh.Error as e:
        return SshTestResult(success=False, message=str(e))
    except Exception as e:
        return SshTestResult(success=False, message=str(e))


async def execute_command(
    db: AsyncSession,
    ecs_id: uuid.UUID,
    command: str,
    timeout: int = 30,
    working_directory: str | None = None,
) -> SshExecResponse:
    host, port, username, auth_type, password, private_key, passphrase = (
        await ecs_svc.get_ssh_credentials(db, ecs_id)
    )
    conn_kw: dict = {
        "host": host,
        "port": port,
        "username": username,
        "known_hosts": None,
    }
    if auth_type == "key" and private_key:
        key_data = private_key.encode() if isinstance(private_key, str) else private_key
        conn_kw["client_keys"] = [asyncssh.import_private_key(key_data, passphrase or "")]
    else:
        if not password:
            return SshExecResponse(exit_code=-1, stdout="", stderr="No password or private key configured", duration_ms=0)
        conn_kw["password"] = password

    started = time.monotonic()
    try:
        async with asyncssh.connect(**conn_kw) as conn:
            run_kw: dict = {"timeout": timeout}
            if working_directory:
                run_kw["cwd"] = working_directory
            run_command = _wrap_login_shell(command)
            result = await conn.run(run_command, **run_kw)
            duration_ms = int((time.monotonic() - started) * 1000)
            stdout = _truncate(result.stdout or "", MAX_STDOUT_SIZE)
            stderr = _truncate(result.stderr or "", MAX_STDERR_SIZE)
            return SshExecResponse(
                exit_code=result.exit_status if result.exit_status is not None else -1,
                stdout=stdout,
                stderr=stderr,
                duration_ms=duration_ms,
            )
    except asyncio.TimeoutError:
        duration_ms = int((time.monotonic() - started) * 1000)
        return SshExecResponse(
            exit_code=-1,
            stdout="",
            stderr="Command timed out",
            duration_ms=duration_ms,
        )
    except asyncssh.Error as e:
        duration_ms = int((time.monotonic() - started) * 1000)
        return SshExecResponse(
            exit_code=-1,
            stdout="",
            stderr=str(e),
            duration_ms=duration_ms,
        )


async def upload_directory(
    db: AsyncSession,
    ecs_id: uuid.UUID,
    local_path: str,
    remote_path: str,
) -> None:
    """Upload a local directory to the remote ECS via SFTP."""
    host, port, username, auth_type, password, private_key, passphrase = (
        await ecs_svc.get_ssh_credentials(db, ecs_id)
    )
    conn_kw: dict = {
        "host": host,
        "port": port,
        "username": username,
        "known_hosts": None,
    }
    if auth_type == "key" and private_key:
        key_data = private_key.encode() if isinstance(private_key, str) else private_key
        conn_kw["client_keys"] = [asyncssh.import_private_key(key_data, passphrase or "")]
    else:
        if not password:
            raise RuntimeError("No password or private key configured")
        conn_kw["password"] = password

    async with asyncssh.connect(**conn_kw) as conn:
        async with conn.start_sftp_client() as sftp:
            await sftp.put(local_path, remote_path, recurse=True)
    logger.info(f"[ssh] uploaded {local_path} -> {remote_path}")
