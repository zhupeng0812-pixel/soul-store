from app.services.deploy_service import _normalize_bridge_ws_url_for_local_ecs


def test_normalize_bridge_ws_url_rewrites_loopback_hosts_for_local_ecs():
    assert (
        _normalize_bridge_ws_url_for_local_ecs("ws://127.0.0.1:8000/api/v1/bridge/ws")
        == "ws://host.docker.internal:8000/api/v1/bridge/ws"
    )
    assert (
        _normalize_bridge_ws_url_for_local_ecs("ws://localhost:8000/api/v1/bridge/ws")
        == "ws://host.docker.internal:8000/api/v1/bridge/ws"
    )


def test_normalize_bridge_ws_url_preserves_non_loopback_hosts():
    original = "ws://119.45.132.93:8000/api/v1/bridge/ws"
    assert _normalize_bridge_ws_url_for_local_ecs(original) == original
