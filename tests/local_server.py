"""A web server on localhost that plays c3nav with the recorded answers."""

import contextlib
import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ETAG = '"json:en:map1"'


class LocalServer:
    """`answers` maps "GET /path?query" to (status, body, headers), or a
    function of the request that gives one; `requests` is what came in, as
    (line, headers, body). A GET with the ETag of its answer gets a 304."""

    def __init__(self):
        self.answers = {}
        self.requests = []
        self._connections = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def setup(self):
                super().setup()
                outer._connections.append(self.connection)

            def do_GET(self):
                self._answer()

            def do_POST(self):
                self._answer()

            def _answer(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                line = f"{self.command} {self.path}"
                request = (line, {k.lower(): v for k, v in self.headers.items()}, body)
                outer.requests.append(request)
                answer = outer.answers.get(line, (404, {"detail": "Object not found."}, {}))
                status, content, headers = answer(request) if callable(answer) else answer
                if "ETag" in headers and headers["ETag"] == self.headers.get("If-None-Match"):
                    status, content = 304, b""
                if not isinstance(content, bytes):
                    content = json.dumps(content).encode()
                    headers = {"Content-Type": "application/json", **headers}
                self.send_response(status)
                for name, value in headers.items():
                    self.send_header(name, value)
                if status != 304:
                    self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)

            def log_message(self, *_args):
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        self.url = f"http://127.0.0.1:{self._server.server_port}"
        threading.Thread(target=self._server.serve_forever, args=(0.02,), daemon=True).start()

    def api(self, path, content, status=200, etag=ETAG, method="GET", **headers):
        """Answer for a path below /api/v2/."""
        if etag and method == "GET":
            headers["ETag"] = etag
        self.answers[f"{method} /api/v2/{path}"] = (status, content, headers)

    def lines(self):
        return [line for line, _headers, _body in self.requests]

    def stop(self):
        """From now on nobody answers, on open connections neither."""
        self._server.shutdown()
        self._server.server_close()
        for connection in self._connections:
            with contextlib.suppress(OSError):
                connection.shutdown(socket.SHUT_RDWR)
