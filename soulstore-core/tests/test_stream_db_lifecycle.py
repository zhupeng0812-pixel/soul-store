from fastapi.routing import APIRoute

from app.auth.deps import get_current_user
from app.db.database import get_db
from app.main import app


def _route(path: str) -> APIRoute:
    for candidate in app.routes:
        if isinstance(candidate, APIRoute) and candidate.path == path:
            return candidate
    raise AssertionError(f"Route not found: {path}")


def _dependency_calls(dependant) -> set[object]:
    calls: set[object] = set()
    for dependency in dependant.dependencies:
        calls.add(dependency.call)
        calls.update(_dependency_calls(dependency))
    return calls


def test_chat_stream_route_does_not_hold_request_scoped_db_dependencies():
    calls = _dependency_calls(_route("/api/v1/chat/stream").dependant)

    assert get_db not in calls
    assert get_current_user not in calls


def test_playground_stream_route_does_not_hold_request_scoped_db_dependencies():
    calls = _dependency_calls(_route("/api/v1/playground/sessions/{session_id}/stream").dependant)

    assert get_db not in calls
    assert get_current_user not in calls


def test_llm_gateway_stream_routes_do_not_hold_request_scoped_db_dependencies():
    for path in (
        "/api/v1/llm-gateway/v1/chat/completions",
        "/api/v1/llm-gateway/v1/responses",
    ):
        calls = _dependency_calls(_route(path).dependant)
        assert get_db not in calls
