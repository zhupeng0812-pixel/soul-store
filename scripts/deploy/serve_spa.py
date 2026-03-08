#!/usr/bin/env python3
"""Minimal static file server with SPA fallback for soul-ui dist."""

from __future__ import annotations

import argparse
import html
import mimetypes
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class SpaHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, root: Path, **kwargs):
        self._root = root
        super().__init__(*args, directory=str(root), **kwargs)

    def do_GET(self) -> None:  # noqa: N802
        request_path = self.path.split("?", 1)[0]
        if request_path == "/health":
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(b'{"status":"ok"}')
            return

        if request_path.startswith("/assets/") or "." in Path(request_path).name:
            return super().do_GET()

        index_file = self._root / "index.html"
        if not index_file.exists():
            self.send_error(HTTPStatus.NOT_FOUND, "index.html not found")
            return

        content = index_file.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def list_directory(self, path: str):  # noqa: D401
        self.send_error(
            HTTPStatus.FORBIDDEN,
            f"Directory listing disabled: {html.escape(path)}",
        )
        return None

    def guess_type(self, path: str) -> str:
        content_type = super().guess_type(path)
        if content_type == "application/octet-stream":
            guessed, _ = mimetypes.guess_type(path)
            if guessed:
                return guessed
        return content_type


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve a static SPA directory.")
    parser.add_argument("--root", required=True, help="Path to the built dist directory")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=7174)
    args = parser.parse_args()

    root = Path(args.root).resolve()
    if not root.is_dir():
        raise SystemExit(f"dist directory not found: {root}")

    server = ThreadingHTTPServer(
        (args.host, args.port),
        lambda *handler_args, **handler_kwargs: SpaHandler(
            *handler_args,
            root=root,
            **handler_kwargs,
        ),
    )
    print(f"Serving {root} on http://{args.host}:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
