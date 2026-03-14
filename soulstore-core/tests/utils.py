from typing import Any


def response_items(payload: Any) -> list[Any]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict) and isinstance(payload.get("items"), list):
        return payload["items"]
    raise AssertionError(
        f"Expected list payload or paginated payload with items, got {type(payload).__name__}"
    )


def response_total(payload: Any) -> int:
    if isinstance(payload, list):
        return len(payload)
    if isinstance(payload, dict) and isinstance(payload.get("items"), list):
        total = payload.get("total")
        if isinstance(total, int):
            return total
        return len(payload["items"])
    raise AssertionError(
        f"Expected list payload or paginated payload with items, got {type(payload).__name__}"
    )
