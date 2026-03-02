"""SSH 连接测试与远程命令执行。"""
import asyncio
import logging
import time
import uuid
from urllib.parse import quote

import asyncssh
from fastapi import HTTPException, status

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


async def proxy_file_request(
    db: AsyncSession,
    ecs_id: uuid.UUID,
    container_name: str,
    container_port: int,
    method: str,
    path: str,
    body: bytes = b"",
    extra_headers: dict[str, str] | None = None,
    display_name: str | None = None,
) -> tuple[int, str, bytes]:
    """Proxy an HTTP request to a container's HTTP server via SSH direct-tcpip.

    Opens an SSH direct-tcpip channel to container_name:container_port on the
    remote ECS, sends a raw HTTP/1.0 request, and returns
    (status_code, content_type, response_body).

    display_name: optional human-readable name used in error messages (e.g.
    the soul-agent container name) when container_name is an IP/127.0.0.1.

    Raises HTTPException(503) if the SSH connection or channel cannot be opened.
    """
    label = display_name or f"{container_name}:{container_port}"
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
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="soul-agent is offline: no SSH credentials configured",
            )
        conn_kw["password"] = password

    try:
        async with asyncssh.connect(**conn_kw) as ssh_conn:
            try:
                reader, writer = await ssh_conn.open_connection(
                    container_name, container_port
                )
            except Exception as e:
                logger.warning(
                    f"[ssh_proxy] direct-tcpip to {container_name}:{container_port} failed: {e}"
                )
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail=f"soul-agent is offline: cannot connect to {label}",
                )

            # Build raw HTTP/1.0 request
            headers: dict[str, str] = {
                "Host": f"{container_name}:{container_port}",
                "Content-Length": str(len(body)),
            }
            if extra_headers:
                headers.update(extra_headers)

            # 请求行中的 path 需做 URL 编码，否则中文等非 ASCII 会导致下游 400
            path_encoded = quote(path, safe="/")
            header_lines = "\r\n".join(f"{k}: {v}" for k, v in headers.items())
            request_line = f"{method.upper()} {path_encoded} HTTP/1.0\r\n{header_lines}\r\n\r\n"
            request_bytes = request_line.encode("utf-8") + body

            writer.write(request_bytes)
            writer.write_eof()

            try:
                raw_response: bytes = await asyncio.wait_for(reader.read(16 * 1024 * 1024), timeout=30)
            except asyncio.TimeoutError:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="soul-agent request timed out",
                )

        # Parse HTTP response
        if b"\r\n\r\n" in raw_response:
            header_part, response_body = raw_response.split(b"\r\n\r\n", 1)
        elif b"\n\n" in raw_response:
            header_part, response_body = raw_response.split(b"\n\n", 1)
        else:
            # No headers found – treat entire response as body
            return 200, "application/octet-stream", raw_response

        header_text = header_part.decode(errors="replace")
        header_lines_list = header_text.split("\r\n") if "\r\n" in header_text else header_text.split("\n")

        # First line: "HTTP/1.x <code> <reason>"
        status_code = 200
        if header_lines_list:
            parts = header_lines_list[0].split(" ", 2)
            if len(parts) >= 2:
                try:
                    status_code = int(parts[1])
                except ValueError:
                    pass

        content_type = "application/octet-stream"
        for hdr in header_lines_list[1:]:
            if hdr.lower().startswith("content-type:"):
                content_type = hdr.split(":", 1)[1].strip()
                break

        return status_code, content_type, response_body

    except HTTPException:
        raise
    except (asyncssh.Error, OSError) as e:
        logger.warning(f"[ssh_proxy] SSH connection failed for ecs {ecs_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"soul-agent is offline: SSH error – {e}",
        )


async def upload_file(
    db: AsyncSession,
    ecs_id: uuid.UUID,
    local_path: str,
    remote_path: str,
) -> None:
    """Upload a single local file to the remote ECS via SFTP."""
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
            await sftp.put(local_path, remote_path)
    logger.info(f"[ssh] uploaded {local_path} → {remote_path}")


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
