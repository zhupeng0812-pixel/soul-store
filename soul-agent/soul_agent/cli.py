"""Typer CLI entry for soul-agent."""
import platform
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from soul_agent import __version__
from soul_agent.auth.token_store import TokenStore, get_token_store
from soul_agent.client.api_client import CoreClient
from soul_agent.config import get_config, ensure_home
from soul_agent.cache.local_cache import LocalCache
from soul_agent.sync.sync_engine import pull_soul, push_soul, sync_status_list
from soul_agent.adapter import get_adapter
from soul_agent.fileserver.server import run_server as run_file_server

app = typer.Typer(name="soul-agent", help="SoulStore terminal client: shell registration, soul sync, file service.")
console = Console()


def _config():
    return get_config()


def _store(cfg=None):
    cfg = cfg or _config()
    ensure_home(cfg.home)
    return get_token_store(cfg.home)


def _client(store=None):
    store = store or _store()
    base = store.get_server_url()
    if not base:
        raise typer.BadParameter("Not logged in. Run: soul-agent login --server <URL>")
    return CoreClient(base, store)


def _cache(cfg=None):
    cfg = cfg or _config()
    ensure_home(cfg.home)
    return LocalCache(cfg.home / "cache.db")


def _resolve_instance_uuid(cache: LocalCache, instance_id: str | None) -> uuid.UUID | None:
    normalized = (instance_id or "").strip()
    if normalized:
        try:
            return uuid.UUID(normalized)
        except ValueError:
            console.print("[red]Invalid instance_id UUID.[/red]")
            raise typer.Exit(1)
    return cache.get_shell_id()


def _build_local_registration_payload(name: str | None, gateway_url: str) -> dict:
    return {
        "name": name or platform.node() or "local-openclaw",
        "platform_os": platform.system().lower(),
        "endpoints": {"gateway": gateway_url},
        "network": {"hostname": platform.node(), "mode": "local_manual"},
        "capabilities": {
            "chat": True,
            "bridge_plugin": {"enabled": True},
            "file_service": {"enabled": False},
            "soul_sync": {"enabled": True, "mode": "sync-only"},
        },
        "hardware": {
            "os": platform.system().lower(),
            "arch": platform.machine(),
            "cpu": platform.processor() or "unknown",
        },
        "health": {"status": "connecting"},
    }


@app.command()
def login(
    server: str = typer.Option(..., "--server", "-s", help="Core server URL"),
    username: str = typer.Option("", "--username", "-u", prompt="Username"),
    password: str = typer.Option("", "--password", "-p", prompt="Password", hide_input=True),
    apikey: str = typer.Option("", "--apikey", help="Use API Key instead of username/password"),
):
    """Log in and save tokens."""
    cfg = _config()
    ensure_home(cfg.home)
    store = _store(cfg)
    if apikey:
        from soul_agent.auth.login import login_with_apikey
        ok = login_with_apikey(server, apikey, store)
    else:
        from soul_agent.auth.login import login_with_password
        ok = login_with_password(server, username, password, store)
    if ok:
        console.print("[green]Logged in.[/green]")
    else:
        console.print("[red]Login failed.[/red]")
        raise typer.Exit(1)


@app.command()
def logout():
    """Clear local tokens."""
    store = _store()
    store.clear()
    console.print("[green]Logged out.[/green]")


@app.command()
def init(
    name: str = typer.Option(None, "--name", help="Shell display name"),
    port: int = typer.Option(8081, "--file-port", help="File service port"),
):
    """Register this device as a shell.

    When running on ECS: use `soul-agent login --server <URL> --apikey <KEY>` then
    `soul-agent init` (e.g. triggered via Soul-UI remote SSH). Set SOUL_AGENT_SERVER_URL
    in env for non-interactive login.
    """
    cfg = _config()
    store = _store(cfg)
    client = _client(store)
    cache = _cache(cfg)
    shell_name = name or f"{platform.node()}-soul-agent"
    root_paths = [str(Path(p).expanduser()) for p in cfg.file_service.root_paths]
    payload = {
        "name": shell_name,
        "agent_type": "openclaw",
        "source": "manual",
        "endpoints": {"file_service": f"http://0.0.0.0:{port}"},
        "capabilities": {
            "file_management": {"enabled": True, "root_paths": root_paths, "max_upload_mb": cfg.file_service.max_upload_mb},
        },
        "hardware": {
            "os": platform.system().lower(),
            "arch": platform.machine(),
            "cpu": platform.processor() or "unknown",
            "memory_gb": 0,
            "disk_gb": 0,
        },
    }
    try:
        shell = client.create_shell(payload)
    except Exception as e:
        console.print(f"[red]Failed to register shell: {e}[/red]")
        raise typer.Exit(1)
    shell_id = shell.get("id")
    if shell_id:
        cache.set_shell_id(uuid.UUID(shell_id) if isinstance(shell_id, str) else shell_id)
    console.print(f"[green]Shell registered: {shell.get('name', shell_id)}[/green]")


@app.command("list")
def list_souls():
    """List souls (from Core /souls)."""
    try:
        client = _client()
    except typer.BadParameter as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(1)
    try:
        souls = client.list_souls()
    except Exception as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(1)
    table = Table(title="Souls")
    table.add_column("ID", style="dim")
    table.add_column("Name")
    table.add_column("Version")
    for s in souls:
        table.add_row(str(s.get("id", "")), s.get("name", ""), str(s.get("version", "")))
    console.print(table)


@app.command()
def pull(
    soul_id: str = typer.Argument(..., help="Soul UUID"),
    adapter: str = typer.Option("openclaw", "--adapter", "-a"),
    path: str = typer.Option(None, "--path", "-p", help="Target directory (default from config)"),
):
    """Pull soul from Core to local directory."""
    cfg = _config()
    store = _store(cfg)
    client = _client(store)
    cache = _cache(cfg)
    try:
        sid = uuid.UUID(soul_id)
    except ValueError:
        console.print("[red]Invalid soul_id UUID.[/red]")
        raise typer.Exit(1)
    target = Path(path or cfg.default_path).expanduser().resolve()
    try:
        soul = pull_soul(client, cache, sid, adapter, target)
        console.print(f"[green]Pulled {soul.get('name')} v{soul.get('version')} to {target}[/green]")
    except Exception as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(1)


@app.command()
def push(
    path: str = typer.Option(None, "--path", "-p"),
    soul_id: str = typer.Option(None, "--soul-id", help="Soul UUID (required if multiple bindings)"),
):
    """Push local changes to Core."""
    cfg = _config()
    store = _store(cfg)
    client = _client(store)
    cache = _cache(cfg)
    bindings = cache.list_bindings()
    if not bindings:
        console.print("[red]No soul bindings. Pull a soul first.[/red]")
        raise typer.Exit(1)
    if soul_id:
        sid = uuid.UUID(soul_id)
        binding = cache.get_binding(sid)
        if not binding:
            console.print("[red]No binding for that soul_id.[/red]")
            raise typer.Exit(1)
        local_path, adapter_name = binding
    else:
        if len(bindings) > 1:
            console.print("[red]Multiple bindings. Specify --soul-id.[/red]")
            raise typer.Exit(1)
        sid = uuid.UUID(bindings[0][0])
        local_path, adapter_name = bindings[0][1], bindings[0][2]
    if path:
        local_path = path
    try:
        result = push_soul(client, cache, sid, adapter_name, Path(local_path))
        console.print(f"[green]Pushed. New version: {result.get('new_version')}[/green]")
    except Exception as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(1)


@app.command()
def status():
    """Show sync status for pulled souls."""
    try:
        client = _client()
    except typer.BadParameter:
        console.print("[red]Not logged in.[/red]")
        raise typer.Exit(1)
    cache = _cache()
    rows = sync_status_list(client, cache)
    if not rows:
        console.print("No souls pulled. Use: soul-agent pull <soul-id>")
        return
    table = Table(title="Sync status")
    table.add_column("Soul ID", style="dim")
    table.add_column("Path")
    table.add_column("Cached v")
    table.add_column("Remote v")
    table.add_column("Update?")
    for r in rows:
        table.add_row(
            r["soul_id"][:8] + "...",
            r["local_path"],
            str(r["cached_version"]),
            str(r.get("remote_version") or "-"),
            "yes" if r.get("has_update") else "no" if r.get("has_update") is False else "-",
        )
    console.print(table)


@app.command()
def attach(
    instance_id: str = typer.Option(..., "--instance-id", help="Existing OpenClaw instance UUID"),
    name: str = typer.Option(None, "--name", help="Local device display name"),
    gateway_url: str = typer.Option("ws://127.0.0.1:18789", "--gateway-url", help="Local OpenClaw Gateway URL"),
):
    """Attach this device to an existing local_manual OpenClaw instance."""
    cfg = _config()
    store = _store(cfg)
    client = _client(store)
    cache = _cache(cfg)
    try:
        instance_uuid = uuid.UUID(instance_id)
    except ValueError:
        console.print("[red]Invalid instance_id UUID.[/red]")
        raise typer.Exit(1)

    try:
        instance = client.get_openclaw_instance(instance_uuid)
    except Exception as e:
        console.print(f"[red]Failed to load instance: {e}[/red]")
        raise typer.Exit(1)

    if instance.get("shell_type") != "openclaw":
        console.print("[red]Target resource is not an OpenClaw instance.[/red]")
        raise typer.Exit(1)
    if instance.get("source") != "local_manual":
        console.print("[red]Only local_manual instances can be attached locally.[/red]")
        raise typer.Exit(1)

    payload = _build_local_registration_payload(name, gateway_url)
    try:
        registered = client.register_local_openclaw_instance(instance_uuid, payload)
    except Exception as e:
        console.print(f"[red]Failed to register local runtime: {e}[/red]")
        raise typer.Exit(1)

    cache.set_shell_id(instance_uuid)
    console.print(f"[green]Attached local runtime to instance: {registered.get('name', instance_id)}[/green]")
    soul_id = registered.get("soul_id") or instance.get("soul_id")
    if soul_id:
        console.print(f"[cyan]Bound soul: {soul_id}[/cyan]")
    console.print(f"[cyan]Cached instance_id: {instance_uuid}[/cyan]")


def _ts() -> str:
    """Return current time as HH:MM:SS string."""
    return datetime.now().strftime("%H:%M:%S")


def _start_file_server_thread(target: Path, port: int, max_upload_mb: int) -> threading.Thread:
    """Start the REST file server on a background thread."""
    file_server_thread = threading.Thread(
        target=run_file_server,
        kwargs={
            "host": "0.0.0.0",
            "port": port,
            "root_paths": [str(target)],
            "max_upload_mb": max_upload_mb,
        },
        daemon=True,
    )
    file_server_thread.start()
    console.print(f"[cyan][{_ts()}] File server started on 0.0.0.0:{port} (root: {target})[/cyan]")
    return file_server_thread


def _poll_loop(
    client: CoreClient,
    cache: LocalCache,
    soul_id_uuid: uuid.UUID,
    adapter_name: str,
    target_path: Path,
    interval: int,
    send_heartbeat: bool = False,
    instance_id: uuid.UUID | None = None,
) -> None:
    """Background thread: poll Core for updates every `interval` seconds and pull when available."""
    while True:
        time.sleep(interval)
        try:
            cached = cache.get_soul(soul_id_uuid)
            local_ver = cached["version"] if cached else 0
            st = client.sync_status(soul_id_uuid, local_ver)
            if st.get("has_update"):
                pull_soul(client, cache, soul_id_uuid, adapter_name, target_path)
                console.print(f"[green][{_ts()}] Soul updated from Core[/green]")
            if send_heartbeat:
                try:
                    client.send_heartbeat(
                        soul_id_uuid,
                        local_ver,
                        status="online",
                        instance_id=instance_id,
                    )
                except Exception:
                    pass
        except Exception as e:
            console.print(f"[yellow][{_ts()}] Poll error: {e}[/yellow]")


@app.command("sync")
def sync_cmd(
    soul_id: str = typer.Option(..., "--soul-id", help="Soul UUID"),
    path: str = typer.Option("~/.openclaw/workspace", "--path"),
    instance_id: str | None = typer.Option(None, "--instance-id", help="OpenClaw instance UUID for heartbeat"),
    adapter: str = typer.Option("openclaw", "--adapter"),
    direction: str = typer.Option("pull", "--direction", help="pull | push | both"),
    daemon: bool = typer.Option(False, "--daemon", help="Run continuously: periodic pull + fswatch push"),
    interval: int = typer.Option(30, "--interval", help="Pull poll interval in seconds (daemon mode)"),
    change_summary: str = typer.Option("", "--summary"),
):
    """Sync soul: one-shot pull/push/both, or --daemon for continuous bidirectional sync."""
    cfg = _config()
    store = _store(cfg)
    client = _client(store)
    cache = _cache(cfg)

    try:
        sid = uuid.UUID(soul_id)
    except ValueError:
        console.print("[red]Invalid soul_id UUID.[/red]")
        raise typer.Exit(1)

    target = Path(path).expanduser().resolve()
    instance_uuid = _resolve_instance_uuid(cache, instance_id)

    if not daemon:
        # One-shot mode
        try:
            if direction in ("pull", "both"):
                soul = pull_soul(client, cache, sid, adapter, target)
                console.print(f"[green][{_ts()}] Pulled {soul.get('name')} v{soul.get('version')}[/green]")
            if direction in ("push", "both"):
                result = push_soul(client, cache, sid, adapter, target, change_summary)
                console.print(f"[green][{_ts()}] Pushed. New version: {result.get('new_version')}[/green]")
        except Exception as e:
            console.print(f"[red]{e}[/red]")
            raise typer.Exit(1)
        return

    # Daemon mode
    console.print(f"[cyan][{_ts()}] Daemon mode: soul={soul_id} path={target} interval={interval}s[/cyan]")

    # Initial pull
    try:
        soul = pull_soul(client, cache, sid, adapter, target)
        console.print(f"[green][{_ts()}] Initial pull: {soul.get('name')} v{soul.get('version')}[/green]")
        if instance_uuid is not None:
            cached = cache.get_soul(sid)
            local_ver = cached["version"] if cached else 0
            try:
                client.send_heartbeat(sid, local_ver, status="online", instance_id=instance_uuid)
            except Exception:
                pass
    except Exception as e:
        console.print(f"[yellow][{_ts()}] Initial pull failed (continuing): {e}[/yellow]")

    # Background poll thread
    poll_thread = threading.Thread(
        target=_poll_loop,
        args=(client, cache, sid, adapter, target, interval),
        kwargs={"send_heartbeat": instance_uuid is not None, "instance_id": instance_uuid},
        daemon=True,
    )
    poll_thread.start()
    console.print(f"[cyan][{_ts()}] Poll thread started (every {interval}s)[/cyan]")

    # Main thread: watch for file changes and push
    from soul_agent.watcher.file_watcher import watch_paths

    def _on_change():
        try:
            result = push_soul(client, cache, sid, adapter, target, change_summary)
            console.print(f"[blue][{_ts()}] File change detected — pushed v{result.get('new_version')}[/blue]")
        except Exception as e:
            console.print(f"[yellow][{_ts()}] Push error: {e}[/yellow]")

    console.print(f"[cyan][{_ts()}] Watching {target} for changes (Ctrl+C to stop)...[/cyan]")
    try:
        watch_paths([target], _on_change)
    except KeyboardInterrupt:
        console.print(f"\n[cyan][{_ts()}] Daemon stopped.[/cyan]")


@app.command()
def templates(
    builtin: bool = typer.Option(False, "--builtin"),
):
    """List available templates."""
    try:
        client = _client()
    except typer.BadParameter as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(1)
    try:
        items = client.list_templates(builtin_only=builtin)
    except Exception as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(1)
    table = Table(title="Templates")
    table.add_column("ID", style="dim")
    table.add_column("Name")
    table.add_column("Category")
    for t in items:
        table.add_row(str(t.get("id", "")), t.get("name", ""), t.get("category", ""))


@app.command()
def create(
    template: str = typer.Option(None, "--template", "-t"),
    blank: bool = typer.Option(False, "--blank"),
    name: str = typer.Option(None, "--name", "-n", prompt="Soul name"),
):
    """Create a soul (from template or blank)."""
    if not template and not blank:
        console.print("[red]Use --template <id> or --blank.[/red]")
        raise typer.Exit(1)
    try:
        client = _client()
    except typer.BadParameter as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(1)
    payload = {"name": name or "unnamed"}
    if template:
        payload["template_id"] = str(uuid.UUID(template))
    try:
        soul = client.create_soul(payload)
        console.print(f"[green]Created soul: {soul.get('name')} ({soul.get('id')})[/green]")
    except Exception as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(1)


@app.command()
def serve(
    soul_id: str | None = typer.Option(None, "--soul-id", envvar="SOUL_AGENT_SOUL_ID", help="Soul UUID to sync (optional for file-only mode)"),
    instance_id: str = typer.Option(None, "--instance-id", envvar="SOUL_AGENT_INSTANCE_ID", help="OpenClaw instance UUID (for heartbeat)"),
    path: str = typer.Option("/workspace", "--path", help="Local workspace path"),
    adapter: str = typer.Option("openclaw", "--adapter"),
    port: int = typer.Option(8081, "--port", envvar="SOUL_AGENT_FILE_PORT", help="File server port"),
    interval: int = typer.Option(30, "--interval", envvar="SOUL_AGENT_SYNC_INTERVAL", help="Poll interval in seconds"),
    apikey: str = typer.Option(None, "--apikey", envvar="SOUL_AGENT_APIKEY", help="API key for headless login"),
    server_url: str = typer.Option(None, "--server", envvar="SOULSTORE_SERVER_URL", help="Core server URL"),
):
    """Start fileserver + optional sync daemon together (for Docker sidecar use)."""
    # ------------------------------------------------------------------
    # 1. Common setup
    # ------------------------------------------------------------------
    cfg = _config()
    ensure_home(cfg.home)
    target = Path(path).expanduser().resolve()
    target.mkdir(parents=True, exist_ok=True)
    normalized_soul_id = (soul_id or "").strip()

    if not normalized_soul_id:
        console.print(f"[cyan][{_ts()}] soul-agent serve starting — mode=file-only path={target} port={port}[/cyan]")
        _start_file_server_thread(target, port, cfg.file_service.max_upload_mb)
        console.print(f"[cyan][{_ts()}] File-only mode active (no soul sync). Press Ctrl+C to stop.[/cyan]")
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            console.print(f"\n[cyan][{_ts()}] serve stopped.[/cyan]")
        return

    # ------------------------------------------------------------------
    # 2. Auth: if apikey + server_url provided, do headless login first
    # ------------------------------------------------------------------
    store = _store(cfg)

    if apikey and server_url:
        from soul_agent.auth.login import login_with_apikey
        login_with_apikey(server_url, apikey, store)
        console.print(f"[green][{_ts()}] Logged in via API key to {server_url}[/green]")
    elif server_url and not store.get_server_url():
        # server_url provided but no apikey — just set the server so _client() works
        # (token must have been pre-saved via env or prior login)
        store.save(server_url, store.get_access_token() or "", store.get_refresh_token() or "", 0)

    try:
        client = _client(store)
    except typer.BadParameter as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(1)

    cache = _cache(cfg)

    try:
        sid = uuid.UUID(normalized_soul_id)
    except ValueError:
        console.print("[red]Invalid SOUL_AGENT_SOUL_ID UUID.[/red]")
        raise typer.Exit(1)

    console.print(f"[cyan][{_ts()}] soul-agent serve starting — soul={normalized_soul_id} path={target} port={port} interval={interval}s[/cyan]")

    # ------------------------------------------------------------------
    # 2. Initial pull
    # ------------------------------------------------------------------
    try:
        soul = pull_soul(client, cache, sid, adapter, target)
        console.print(f"[green][{_ts()}] Initial pull: {soul.get('name')} v{soul.get('version')}[/green]")
    except Exception as e:
        console.print(f"[yellow][{_ts()}] Initial pull failed (continuing): {e}[/yellow]")

    # Resolve optional instance_id for heartbeat
    instance_uuid = None
    if instance_id:
        try:
            instance_uuid = uuid.UUID(instance_id)
        except ValueError:
            console.print(f"[yellow][{_ts()}] Invalid SOUL_AGENT_INSTANCE_ID — heartbeat will omit instance_id[/yellow]")

    # ------------------------------------------------------------------
    # 3. Background poll thread (Core -> local)
    # ------------------------------------------------------------------
    poll_thread = threading.Thread(
        target=_poll_loop,
        args=(client, cache, sid, adapter, target, interval),
        kwargs={"send_heartbeat": True, "instance_id": instance_uuid},
        daemon=True,
    )
    poll_thread.start()
    console.print(f"[cyan][{_ts()}] Poll thread started (every {interval}s, with heartbeat)[/cyan]")

    # ------------------------------------------------------------------
    # 4. File server thread (REST API for UI/tools)
    # ------------------------------------------------------------------
    _start_file_server_thread(target, port, cfg.file_service.max_upload_mb)

    # ------------------------------------------------------------------
    # 5. Main thread: watch for file changes and push (local -> Core)
    # ------------------------------------------------------------------
    from soul_agent.watcher.file_watcher import watch_paths

    def _on_change():
        try:
            result = push_soul(client, cache, sid, adapter, target)
            console.print(f"[blue][{_ts()}] File change — pushed v{result.get('new_version')}[/blue]")
        except Exception as e:
            console.print(f"[yellow][{_ts()}] Push error: {e}[/yellow]")

    console.print(f"[cyan][{_ts()}] Watching {target} for changes (Ctrl+C to stop)...[/cyan]")
    try:
        watch_paths([target], _on_change)
    except KeyboardInterrupt:
        console.print(f"\n[cyan][{_ts()}] serve stopped.[/cyan]")


@app.callback()
def main():
    """Soul-Agent: SoulStore terminal client."""


def run():
    app()


if __name__ == "__main__":
    run()
