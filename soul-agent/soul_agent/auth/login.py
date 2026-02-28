"""Login: call Core auth API and store tokens."""
import httpx

from soul_agent.auth.token_store import TokenStore


def login_with_password(
    server_url: str,
    username: str,
    password: str,
    store: TokenStore,
) -> bool:
    """POST /api/v1/auth/login, save tokens. Returns True on success."""
    base = server_url.rstrip("/")
    url = f"{base}/api/v1/auth/login"
    with httpx.Client(timeout=30.0) as client:
        r = client.post(url, json={"username": username, "password": password})
    if r.status_code != 200:
        return False
    data = r.json()
    access = data.get("access_token")
    refresh = data.get("refresh_token")
    expires_in = data.get("expires_in", 3600)
    if not access:
        return False
    store.save(server_url, access, refresh or access, expires_in)
    return True


def login_with_apikey(server_url: str, apikey: str, store: TokenStore) -> bool:
    """Store server_url and use API key as access_token (no refresh). Core accepts Bearer <apikey>."""
    base = server_url.rstrip("/")
    store.save(base, apikey, apikey, 0)
    return True
