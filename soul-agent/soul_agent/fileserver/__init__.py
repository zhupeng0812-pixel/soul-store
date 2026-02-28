"""REST File API for shell (browse/read/upload/delete)."""
from soul_agent.fileserver.server import create_app, run_server

__all__ = ["create_app", "run_server"]
