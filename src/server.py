"""HTTP server entrypoint for the container (AWS App Runner) and for local runs.

It adapts plain HTTP requests to the same handler used by the unit tests, so the
app logic is identical locally, in tests and on AWS.
"""
from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import app


class Adapter(BaseHTTPRequestHandler):
    def _serve(self):
        length = int(self.headers.get("content-length") or 0)
        body = self.rfile.read(length).decode("utf-8") if length else None
        event = {
            "rawPath": self.path.split("?")[0],
            "requestContext": {"http": {"method": self.command}},
            "body": body,
        }
        res = app.handler(event, None)
        payload = res["body"].encode("utf-8")
        self.send_response(res["statusCode"])
        for k, v in res["headers"].items():
            self.send_header(k, v)
        self.send_header("content-length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    do_GET = do_POST = do_PUT = do_DELETE = _serve

    def log_message(self, fmt, *args):  # one JSON line per request, easy to read in CloudWatch
        print(json.dumps({"req": self.requestline, "status": args[1] if len(args) > 1 else ""}), flush=True)


def make_server(port: int, host: str = "0.0.0.0") -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), Adapter)


def main() -> None:
    port = int(os.environ.get("PORT", "8080"))
    print(f"Pulse listening on :{port} (env={os.environ.get('ENV_NAME', 'local')})", flush=True)
    make_server(port).serve_forever()


if __name__ == "__main__":
    main()
