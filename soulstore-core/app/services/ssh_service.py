"""SSH 连接测试与远程命令执行。"""
import asyncio
import logging
import shutil
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import AsyncIterable
from urllib.parse import quote, urlsplit

import asyncssh
from fastapi import HTTPException, status

from app.db.database import async_session
from app.schemas.ecs import SshExecResponse, SshTestResult
from app.services import ecs_service as ecs_svc
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

MAX_STDOUT_SIZE = 1024 * 1024  # 1MB
MAX_STDERR_SIZE = 1024 * 1024  # 1MB
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "host.docker.internal"}


# ── SSH Connection Pool ──────────────────────────────────────────


@dataclass
class _PoolEntry:
    conn: asyncssh.SSHClientConnection
    last_used: float = field(default_factory=time.monotonic)


class _SshConnectionPool:
    """按 ecs_id 维护 SSH 连接池，连接复用，TTL 5 分钟。"""

    TTL = 300  # 5 minutes idle timeout

    def __init__(self) -> None:
        self._entries: dict[str, _PoolEntry] = {}
        self._locks: dict[str, asyncio.Lock] = {}
        self._global_lock = asyncio.Lock()

    async def _get_lock(self, key: str) -> asyncio.Lock:
        async with self._global_lock:
            if key not in self._locks:
                self._locks[key] = asyncio.Lock()
            return self._locks[key]

    async def get_connection(self, ecs_id: str, **conn_kw) -> asyncssh.SSHClientConnection:
        lock = await self._get_lock(ecs_id)
        async with lock:
            entry = self._entries.get(ecs_id)
            if entry is not None:
                # 检查 TTL 和连接存活状态
                if time.monotonic() - entry.last_used > self.TTL or entry.conn.is_closed():
                    try:
                        entry.conn.close()
                    except Exception:
                        pass
                    del self._entries[ecs_id]
                else:
                    entry.last_used = time.monotonic()
                    return entry.conn
            conn = await asyncssh.connect(**conn_kw)
            self._entries[ecs_id] = _PoolEntry(conn=conn)
            return conn

    def invalidate(self, ecs_id: str) -> None:
        """连接出错时从池中移除并关闭。"""
        entry = self._entries.pop(ecs_id, None)
        if entry:
            try:
                entry.conn.close()
            except Exception:
                pass


ssh_pool = _SshConnectionPool()


def _truncate(s: str, max_size: int) -> str:
    if len(s) <= max_size:
        return s
    return s[:max_size] + "\n... (truncated)"


def _wrap_login_shell(command: str) -> str:
    """将命令包装在登录 shell 中执行，以加载 .bash_profile/.bashrc 中的 PATH。
    使用 bash 而非 zsh，ECS（CentOS/Ubuntu）默认不安装 zsh。
    """
    # 单引号转义：' -> '\''
    escaped = command.replace("'", "'\"'\"'")
    return f"bash -l -c '{escaped}'"


def _is_local_host(host: str | None) -> bool:
    return (host or "").strip().lower() in LOCAL_HOSTS


def _is_local_conn_kw(conn_kw: dict) -> bool:
    return _is_local_host(conn_kw.get("host"))


async def _run_local_command(
    command: str,
    timeout: int,
    working_directory: str | None = None,
) -> SshExecResponse:
    started = time.monotonic()
    proc = await asyncio.create_subprocess_shell(
        _wrap_login_shell(command),
        cwd=working_directory,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        executable="/bin/bash",
    )
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        await proc.communicate()
        duration_ms = int((time.monotonic() - started) * 1000)
        return SshExecResponse(
            exit_code=-1,
            stdout="",
            stderr="Command timed out",
            duration_ms=duration_ms,
        )

    duration_ms = int((time.monotonic() - started) * 1000)
    return SshExecResponse(
        exit_code=proc.returncode if proc.returncode is not None else -1,
        stdout=_truncate(stdout.decode(errors="replace"), MAX_STDOUT_SIZE),
        stderr=_truncate(stderr.decode(errors="replace"), MAX_STDERR_SIZE),
        duration_ms=duration_ms,
    )


async def test_connection(
    db: AsyncSession,
    ecs_id: uuid.UUID,
) -> SshTestResult:
    host, port, username, auth_type, password, private_key, passphrase = (
        await ecs_svc.get_ssh_credentials(db, ecs_id)
    )
    if _is_local_host(host):
        result = await _run_local_command(
            "hostname && cat /etc/os-release 2>/dev/null | head -5 || true && uname -r && uptime 2>/dev/null || true",
            timeout=15,
        )
        if result.exit_code != 0:
            return SshTestResult(success=False, message=result.stderr or "Local command failed")
        lines = (result.stdout or "").strip().split("\n")
        server_info = {
            "hostname": lines[0] if lines else "",
            "os": lines[1] if len(lines) > 1 else "",
            "kernel": lines[-2] if len(lines) > 2 else "",
            "uptime": lines[-1] if lines else "",
        }
        return SshTestResult(
            success=True,
            message="本地执行环境可用",
            server_info=server_info,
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


async def _build_conn_kw(
    db: AsyncSession,
    ecs_id: uuid.UUID,
) -> dict:
    """获取 SSH 连接参数字典（不含认证失败时的 None 密码）。"""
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
        if password:
            conn_kw["password"] = password
    return conn_kw


async def _build_conn_kw_isolated(ecs_id: uuid.UUID) -> dict:
    async with async_session() as lookup_db:
        return await _build_conn_kw(lookup_db, ecs_id)


async def execute_command(
    db: AsyncSession,
    ecs_id: uuid.UUID,
    command: str,
    timeout: int = 30,
    working_directory: str | None = None,
    *,
    isolated_credential_lookup: bool = False,
) -> SshExecResponse:
    conn_kw = (
        await _build_conn_kw_isolated(ecs_id)
        if isolated_credential_lookup
        else await _build_conn_kw(db, ecs_id)
    )
    if _is_local_conn_kw(conn_kw):
        return await _run_local_command(command, timeout=timeout, working_directory=working_directory)
    if "client_keys" not in conn_kw and "password" not in conn_kw:
        return SshExecResponse(exit_code=-1, stdout="", stderr="No password or private key configured", duration_ms=0)

    started = time.monotonic()
    ecs_key = str(ecs_id)
    try:
        conn = await ssh_pool.get_connection(ecs_key, **conn_kw)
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
        ssh_pool.invalidate(ecs_key)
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
    body: bytes | AsyncIterable[bytes] = b"",
    content_length: int | None = None,
    extra_headers: dict[str, str] | None = None,
    display_name: str | None = None,
    *,
    isolated_credential_lookup: bool = False,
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
    ecs_key = str(ecs_id)
    conn_kw = (
        await _build_conn_kw_isolated(ecs_id)
        if isolated_credential_lookup
        else await _build_conn_kw(db, ecs_id)
    )
    if not _is_local_conn_kw(conn_kw) and "client_keys" not in conn_kw and "password" not in conn_kw:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="soul-agent is offline: no SSH credentials configured",
        )

    if _is_local_conn_kw(conn_kw):
        try:
            reader, writer = await asyncio.open_connection(container_name, container_port)
        except Exception as e:
            logger.warning(f"[ssh_proxy] local tcp connect to {container_name}:{container_port} failed: {e}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"soul-agent is offline: cannot connect to {label}",
            )
    else:
        try:
            ssh_conn = await ssh_pool.get_connection(ecs_key, **conn_kw)
        except (asyncssh.Error, OSError) as e:
            logger.warning(f"[ssh_proxy] SSH connection failed for ecs {ecs_id}: {e}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"soul-agent is offline: SSH error – {e}",
            )

        try:
            reader, writer = await ssh_conn.open_connection(container_name, container_port)
        except Exception as e:
            # direct-tcpip 到容器端口失败通常只是目标服务未就绪，
            # 不代表底层 SSH 连接不可用。这里不能失效整个连接池条目，
            # 否则会连带中断同一 SSH 连接上正在执行的部署命令。
            logger.warning(f"[ssh_proxy] direct-tcpip to {container_name}:{container_port} failed: {e}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"soul-agent is offline: cannot connect to {label}",
            )

    if isinstance(body, (bytes, bytearray, memoryview)):
        body_bytes = bytes(body)
        body_stream: AsyncIterable[bytes] | None = None
        resolved_content_length = len(body_bytes) if content_length is None else max(0, int(content_length))
    else:
        body_bytes = None
        body_stream = body
        if content_length is None:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Streaming proxy request is missing Content-Length",
            )
        resolved_content_length = max(0, int(content_length))

    # Build raw HTTP/1.0 request
    headers: dict[str, str] = {
        "Host": f"{container_name}:{container_port}",
        "Content-Length": str(resolved_content_length),
    }
    if extra_headers:
        headers.update(extra_headers)

    # 请求行中的 path 需做 URL 编码，否则中文等非 ASCII 会导致下游 400。
    # 若包含 query string，只编码路径部分，保留查询参数语义。
    parsed = urlsplit(path)
    path_encoded = quote(parsed.path or "/", safe="/")
    if parsed.query:
        path_encoded = f"{path_encoded}?{parsed.query}"
    header_lines = "\r\n".join(f"{k}: {v}" for k, v in headers.items())
    request_line = f"{method.upper()} {path_encoded} HTTP/1.0\r\n{header_lines}\r\n\r\n"
    writer.write(request_line.encode("utf-8"))
    await writer.drain()
    if body_bytes:
        writer.write(body_bytes)
        await writer.drain()
    elif body_stream is not None:
        async for chunk in body_stream:
            if not chunk:
                continue
            writer.write(chunk)
            await writer.drain()
    # 不调用 write_eof()：HTTP/1.0 服务端根据 Content-Length 判断请求结束，
    # 而 SSH channel 上发 EOF 会导致某些 HTTP 服务器提前关闭连接、返回空响应。

    # 分块循环读取直到 EOF，避免 read(N) 只返回第一批到达的数据（TCP 分包问题）。
    chunks: list[bytes] = []
    try:
        async with asyncio.timeout(30):
            while True:
                chunk = await reader.read(65536)
                if not chunk:
                    break
                chunks.append(chunk)
    except TimeoutError:
        if not chunks:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="soul-agent request timed out",
            )
    raw_response = b"".join(chunks)
    logger.debug(f"[ssh_proxy] raw_response length={len(raw_response)} for {method} {path}")

    # Parse HTTP response
    if b"\r\n\r\n" in raw_response:
        header_part, response_body = raw_response.split(b"\r\n\r\n", 1)
    elif b"\n\n" in raw_response:
        header_part, response_body = raw_response.split(b"\n\n", 1)
    else:
        return 200, "application/octet-stream", raw_response

    header_text = header_part.decode(errors="replace")
    header_lines_list = header_text.split("\r\n") if "\r\n" in header_text else header_text.split("\n")

    # First line: "HTTP/1.x <code> <reason>"
    resp_status = 200
    if header_lines_list:
        parts = header_lines_list[0].split(" ", 2)
        if len(parts) >= 2:
            try:
                resp_status = int(parts[1])
            except ValueError:
                pass

    content_type = "application/octet-stream"
    for hdr in header_lines_list[1:]:
        if hdr.lower().startswith("content-type:"):
            content_type = hdr.split(":", 1)[1].strip()
            break

    return resp_status, content_type, response_body


async def upload_file(
    db: AsyncSession,
    ecs_id: uuid.UUID,
    local_path: str,
    remote_path: str,
    *,
    isolated_credential_lookup: bool = False,
) -> None:
    """Upload a single local file to the remote ECS via SFTP."""
    conn_kw = (
        await _build_conn_kw_isolated(ecs_id)
        if isolated_credential_lookup
        else await _build_conn_kw(db, ecs_id)
    )
    if _is_local_conn_kw(conn_kw):
        target = Path(remote_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        temp_target = target.with_name(f".{target.name}.tmp-{uuid.uuid4().hex}")
        try:
            shutil.copy2(local_path, temp_target)
            temp_target.replace(target)
        finally:
            if temp_target.exists():
                temp_target.unlink(missing_ok=True)
        logger.info(f"[local] copied {local_path} → {remote_path}")
        return
    if "client_keys" not in conn_kw and "password" not in conn_kw:
        raise RuntimeError("No password or private key configured")
    conn = await ssh_pool.get_connection(str(ecs_id), **conn_kw)
    async with conn.start_sftp_client() as sftp:
        await sftp.put(local_path, remote_path)
    logger.info(f"[ssh] uploaded {local_path} → {remote_path}")


async def upload_directory(
    db: AsyncSession,
    ecs_id: uuid.UUID,
    local_path: str,
    remote_path: str,
    *,
    isolated_credential_lookup: bool = False,
) -> None:
    """Upload a local directory to the remote ECS via SFTP."""
    conn_kw = (
        await _build_conn_kw_isolated(ecs_id)
        if isolated_credential_lookup
        else await _build_conn_kw(db, ecs_id)
    )
    if _is_local_conn_kw(conn_kw):
        src = Path(local_path)
        dst_root = Path(remote_path)
        target = dst_root / src.name if dst_root.exists() and dst_root.is_dir() else dst_root
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(src, target)
        logger.info(f"[local] copied directory {local_path} -> {target}")
        return
    if "client_keys" not in conn_kw and "password" not in conn_kw:
        raise RuntimeError("No password or private key configured")
    conn = await ssh_pool.get_connection(str(ecs_id), **conn_kw)
    async with conn.start_sftp_client() as sftp:
        await sftp.put(local_path, remote_path, recurse=True)
    logger.info(f"[ssh] uploaded {local_path} -> {remote_path}")
