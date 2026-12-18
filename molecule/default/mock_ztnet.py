#!/usr/bin/env python3
"""Minimal stand-in for the ZTNET >= 0.8 REST API, for test-ztnet-api.yml.

Like ZTNET 0.8, it answers any path that ends with "/" with a 308 redirect to
the same path without it. A POST to a member path with the expected
x-ztnet-auth token gets 200 and a JSON body. Every request is appended to the
log file as "METHOD PATH STATUS".

Usage: mock_ztnet.py PORT TOKEN LOGFILE
It stops on GET /__shutdown or after 120 seconds.
"""
import json
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT, TOKEN, LOGFILE = int(sys.argv[1]), sys.argv[2], sys.argv[3]
MEMBER = re.compile(r"^/api/v1/(org/[^/]+/)?network/[^/]+/member/[^/]+$")


class Handler(BaseHTTPRequestHandler):
    def _reply(self, status, body=None, location=None):
        with open(LOGFILE, "a") as log:
            log.write(f"{self.command} {self.path} {status}\n")
        self.send_response(status)
        if location:
            self.send_header("Location", location)
        payload = json.dumps(body or {}).encode()
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _handle(self):
        if self.path == "/__shutdown":
            self._reply(200)
            threading.Thread(target=self.server.shutdown).start()
            return
        if len(self.path) > 1 and self.path.endswith("/"):
            self._reply(308, location=self.path.rstrip("/"))
            return
        if self.headers.get("x-ztnet-auth") != TOKEN:
            self._reply(401, {"error": "unauthorized"})
            return
        if self.command == "POST" and MEMBER.match(self.path):
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length) or b"{}")
            self._reply(200, {"id": self.path.rsplit("/", 1)[1], **body})
            return
        self._reply(404, {"error": "not found"})

    do_GET = do_POST = _handle

    def log_message(self, *args):
        pass


server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
timeout = threading.Timer(120, server.shutdown)
timeout.daemon = True
timeout.start()
server.serve_forever()
