from __future__ import annotations

from app.schemas import DocsPrincipalRef
from app.store import GatewayStore


def ensure_docs_capability(
    *,
    store: GatewayStore,
    principal_ref: DocsPrincipalRef,
    capability: str,
):
    status = store.get_docs_authorization_status(principal_ref=principal_ref, capability_set=[capability])
    if status.status != "granted":
        return status, False
    return status, True


def build_docs_resource_stub(
    *,
    store: GatewayStore,
    principal_ref: DocsPrincipalRef,
    resource_id: str,
) -> dict[str, str]:
    status, allowed = ensure_docs_capability(
        store=store,
        principal_ref=principal_ref,
        capability="docs.read_meta",
    )
    if not allowed:
        return {
            "authorization_status": status.status,
            "resource_id": resource_id,
            "mode": "authorization_required",
        }
    return {
        "authorization_status": status.status,
        "resource_id": resource_id,
        "mode": "stub_pending_adapter",
    }
