"""Sync HTTP client for SoulStore Core API with token refresh."""
import uuid
from typing import Any, Callable

import httpx

from soul_agent.auth.token_store import TokenStore


class CoreClient:
    """Blocking httpx client; auto Bearer token and refresh on 401."""

    def __init__(self, base_url: str, token_store: TokenStore, on_refresh: Callable[[str, str], None] | None = None):
        self._base = base_url.rstrip("/")
        self._store = token_store
        self._on_refresh = on_refresh  # callback(access_token, refresh_token) after refresh

    def _headers(self) -> dict[str, str]:
        token = self._store.get_access_token()
        if not token:
            return {"Content-Type": "application/json"}
        return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    def _refresh(self) -> bool:
        refresh_token = self._store.get_refresh_token()
        if not refresh_token:
            return False
        with httpx.Client(timeout=30.0) as c:
            r = c.post(
                f"{self._base}/api/v1/auth/refresh",
                json={"refresh_token": refresh_token},
            )
        if r.status_code != 200:
            return False
        data = r.json()
        access = data.get("access_token")
        refresh = data.get("refresh_token", access)
        if not access:
            return False
        self._store.update_tokens(access, refresh, data.get("expires_in", 3600))
        if self._on_refresh:
            self._on_refresh(access, refresh)
        return True

    def _request(
        self,
        method: str,
        path: str,
        *,
        json: Any = None,
        params: dict[str, Any] | None = None,
        retry_once: bool = True,
    ) -> httpx.Response:
        url = f"{self._base}{path}"
        with httpx.Client(timeout=30.0) as client:
            r = client.request(method, url, headers=self._headers(), json=json, params=params)
            if r.status_code == 401 and retry_once and self._refresh():
                r = client.request(method, url, headers=self._headers(), json=json, params=params)
        return r

    # --- Auth ---
    def get_me(self) -> dict[str, Any]:
        r = self._request("GET", "/api/v1/auth/me")
        r.raise_for_status()
        return r.json()

    # --- Souls ---
    def list_souls(self) -> list[dict[str, Any]]:
        r = self._request("GET", "/api/v1/souls")
        r.raise_for_status()
        return r.json()

    def get_soul(self, soul_id: uuid.UUID) -> dict[str, Any]:
        r = self._request("GET", f"/api/v1/souls/{soul_id}")
        r.raise_for_status()
        return r.json()

    def create_soul(self, payload: dict[str, Any]) -> dict[str, Any]:
        r = self._request("POST", "/api/v1/souls", json=payload)
        r.raise_for_status()
        return r.json()

    # --- Templates ---
    def list_templates(self, builtin_only: bool = False) -> list[dict[str, Any]]:
        path = "/api/v1/templates/builtin" if builtin_only else "/api/v1/templates"
        r = self._request("GET", path)
        r.raise_for_status()
        return r.json()

    def get_template(self, template_id: uuid.UUID) -> dict[str, Any]:
        r = self._request("GET", f"/api/v1/templates/{template_id}")
        r.raise_for_status()
        return r.json()

    # --- Shells ---
    def create_shell(self, payload: dict[str, Any]) -> dict[str, Any]:
        r = self._request("POST", "/api/v1/shells", json=payload)
        r.raise_for_status()
        return r.json()

    def update_shell_heartbeat(self, shell_id: uuid.UUID, payload: dict[str, Any]) -> dict[str, Any]:
        r = self._request("PUT", f"/api/v1/shells/{shell_id}/heartbeat", json=payload)
        r.raise_for_status()
        return r.json()

    def get_openclaw_instance(self, instance_id: uuid.UUID) -> dict[str, Any]:
        r = self._request("GET", f"/api/v1/shells/openclaw/{instance_id}")
        r.raise_for_status()
        return r.json()

    def register_local_openclaw_instance(self, instance_id: uuid.UUID, payload: dict[str, Any]) -> dict[str, Any]:
        r = self._request("POST", f"/api/v1/shells/openclaw/{instance_id}/register-local", json=payload)
        r.raise_for_status()
        return r.json()

    # --- Sync ---
    def sync_status(self, soul_id: uuid.UUID, local_version: int = 0) -> dict[str, Any]:
        r = self._request(
            "GET",
            "/api/v1/sync/status",
            params={"soul_id": str(soul_id), "local_version": local_version},
        )
        r.raise_for_status()
        return r.json()

    def sync_pull(self, soul_id: uuid.UUID, from_version: int = 0) -> dict[str, Any]:
        r = self._request(
            "POST",
            "/api/v1/sync/pull",
            json={"soul_id": str(soul_id), "from_version": from_version},
        )
        r.raise_for_status()
        return r.json()

    def sync_push(self, payload: dict[str, Any]) -> dict[str, Any]:
        r = self._request("POST", "/api/v1/sync/push", json=payload)
        r.raise_for_status()
        return r.json()

    def send_heartbeat(self, soul_id: uuid.UUID, local_version: int, status: str = "online", instance_id: uuid.UUID | None = None) -> dict[str, Any]:
        """POST /api/v1/sync/heartbeat — notify Core that sidecar is alive."""
        payload: dict[str, Any] = {
            "soul_id": str(soul_id),
            "local_version": local_version,
            "status": status,
        }
        if instance_id is not None:
            payload["instance_id"] = str(instance_id)
        r = self._request(
            "POST",
            "/api/v1/sync/heartbeat",
            json=payload,
        )
        # 404 = endpoint not yet deployed; swallow gracefully
        if r.status_code == 404:
            return {}
        r.raise_for_status()
        return r.json()

    # --- Possessions ---
    def list_possessions(self) -> list[dict[str, Any]]:
        r = self._request("GET", "/api/v1/possessions")
        r.raise_for_status()
        return r.json()
