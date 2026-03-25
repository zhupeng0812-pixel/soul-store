from __future__ import annotations

import hashlib
import hmac

from fastapi import HTTPException, Request, status

from app.config import GatewaySettings


def require_internal_token(authorization: str | None, settings: GatewaySettings) -> None:
    expected = f"Bearer {settings.internal_token}"
    if authorization != expected:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid internal token")


async def verify_callback_signature(
    request: Request,
    settings: GatewaySettings,
) -> bytes:
    body = await request.body()
    secret = settings.callback_signing_secret.strip()
    if not secret:
        return body
    signature = request.headers.get(settings.callback_signing_header)
    computed = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    if not signature or not hmac.compare_digest(signature, computed):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid callback signature")
    return body
