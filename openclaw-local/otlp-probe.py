#!/usr/bin/env python3
"""Minimal OTLP HTTP probe — logs any incoming request to stdout.

Usage:
    python3 otlp-probe.py [port]

Listens on 0.0.0.0:<port> (default 4318).
Any POST to /v1/traces, /v1/logs, /v1/metrics or any other path
will print headers + body and return 200.
"""
import json
import sys
from http.server import HTTPServer, BaseHTTPRequestHandler
from datetime import datetime


class OTLPProbeHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length) if content_length > 0 else b""

        ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        print(f"\n{'='*72}")
        print(f"[{ts}] {self.command} {self.path}")
        print(f"Content-Type: {self.headers.get('Content-Type', '?')}")
        print(f"Content-Length: {content_length}")

        # Print other interesting headers
        for h in ("User-Agent", "Authorization", "X-Ingest-Token"):
            v = self.headers.get(h)
            if v:
                print(f"{h}: {v}")

        # Try to pretty-print JSON, fallback to raw bytes
        if body:
            content_type = self.headers.get("Content-Type", "")
            if "json" in content_type or "text" in content_type:
                try:
                    parsed = json.loads(body)
                    print(json.dumps(parsed, indent=2, ensure_ascii=False)[:4000])
                except Exception:
                    print(body[:2000])
            elif "protobuf" in content_type:
                print(f"[protobuf binary, {len(body)} bytes]")
                print(f"  hex preview: {body[:200].hex()}")
            else:
                print(f"[binary, {len(body)} bytes]")
                # Try JSON anyway
                try:
                    parsed = json.loads(body)
                    print(json.dumps(parsed, indent=2, ensure_ascii=False)[:4000])
                except Exception:
                    print(f"  hex preview: {body[:200].hex()}")

        print(f"{'='*72}\n")
        sys.stdout.flush()

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b"{}")

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"OTLP probe is running\n")

    def log_message(self, format, *args):
        pass  # suppress default access log


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 4318
    server = HTTPServer(("0.0.0.0", port), OTLPProbeHandler)
    print(f"OTLP probe listening on 0.0.0.0:{port}")
    print(f"Waiting for OpenClaw to send diagnostics data...\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
