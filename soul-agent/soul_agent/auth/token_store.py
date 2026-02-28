"""Local token storage (JSON file in config home)."""
import json
from pathlib import Path
from typing import Any


class TokenStore:
    """Store access/refresh token and server_url in a JSON file."""

    def __init__(self, home: Path):
        self._path = home / "tokens.json"
        self._home = home

    def _ensure_dir(self) -> None:
        self._home.mkdir(parents=True, exist_ok=True)

    def save(self, server_url: str, access_token: str, refresh_token: str, expires_in: int = 3600) -> None:
        self._ensure_dir()
        payload: dict[str, Any] = {
            "server_url": server_url.rstrip("/"),
            "access_token": access_token,
            "refresh_token": refresh_token,
            "expires_in": expires_in,
        }
        with open(self._path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)

    def load(self) -> dict[str, Any] | None:
        if not self._path.exists():
            return None
        with open(self._path, encoding="utf-8") as f:
            return json.load(f)

    def clear(self) -> None:
        if self._path.exists():
            self._path.unlink()

    def get_server_url(self) -> str | None:
        data = self.load()
        return data.get("server_url") if data else None

    def get_access_token(self) -> str | None:
        data = self.load()
        return data.get("access_token") if data else None

    def get_refresh_token(self) -> str | None:
        data = self.load()
        return data.get("refresh_token") if data else None

    def update_tokens(self, access_token: str, refresh_token: str, expires_in: int = 3600) -> None:
        data = self.load()
        if not data:
            return
        data["access_token"] = access_token
        data["refresh_token"] = refresh_token
        data["expires_in"] = expires_in
        self._ensure_dir()
        with open(self._path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)


_token_store: TokenStore | None = None


def get_token_store(home: Path) -> TokenStore:
    global _token_store
    if _token_store is None:
        _token_store = TokenStore(home)
    return _token_store
