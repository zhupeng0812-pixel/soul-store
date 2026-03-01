"""Typer CLI entry for soul-agent."""
import platform
import uuid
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


@app.command("sync")
def sync_cmd(
    once: bool = typer.Option(False, "--once"),
    watch: bool = typer.Option(False, "--watch"),
    path: str = typer.Option(None, "--path", "-p"),
):
    """Sync: --once for single pull+push, --watch to run on file changes."""
    if not once and not watch:
        console.print("[red]Use --once or --watch.[/red]")
        raise typer.Exit(1)
    if watch:
        console.print("[yellow]Watch mode: push on change (TODO: integrate watcher).[/yellow]")
        raise typer.Exit(0)
    # --once: for each binding, pull then push
    cfg = _config()
    store = _store(cfg)
    client = _client(store)
    cache = _cache(cfg)
    for soul_id_str, local_path, adapter_name in cache.list_bindings():
        sid = uuid.UUID(soul_id_str)
        target = Path(path or local_path).expanduser().resolve()
        try:
            pull_soul(client, cache, sid, adapter_name, target)
            push_soul(client, cache, sid, adapter_name, target)
        except Exception as e:
            console.print(f"[red]{soul_id_str}: {e}[/red]")
    console.print("[green]Sync done.[/green]")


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
    port: int = typer.Option(8081, "--port", "-p"),
):
    """Run file service (REST File API)."""
    cfg = _config()
    root_paths = [str(Path(p).expanduser()) for p in cfg.file_service.root_paths]
    run_file_server(host="0.0.0.0", port=port, root_paths=root_paths, max_upload_mb=cfg.file_service.max_upload_mb)


@app.callback()
def main():
    """Soul-Agent: SoulStore terminal client."""


def run():
    app()


if __name__ == "__main__":
    run()
