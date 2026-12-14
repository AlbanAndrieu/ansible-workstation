"""Synthetic-only HTTP(S) sink; no upstream, no request data on disk."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile

from mitmproxy import http

HOST = "lab.invalid"
SUBJECT = "192.0.2.10"
MARKER = b"NABLA-LAB-SYNTHETIC-HP10-V1"
PATH_MARKER = "/nabla-lab/hp03-synthetic"
MAX_BODY = 64 * 1024
MAX_EVENTS = 100000
STATE = Path("/var/lib/nabla-lab-proxy/summary.json")
HEADERS = {"Content-Type": "text/plain", "Cache-Control": "no-store"}


class SyntheticSink:
    def __init__(self, path=STATE):
        self.path = path
        self.counts = {
            "schemaVersion": 1,
            "sensor": "mitmproxy",
            "scope": "synthetic-lab",
            "localResponses": 0,
            "markerBlocked": 0,
            "policyBlocked": 0,
            "upstreamDenied": 0,
            "limitReached": False,
        }

    def persist(self):
        # Only fixed counters; no paths, headers, URLs or content from the client.
        with tempfile.NamedTemporaryFile(
            mode="w", dir=self.path.parent, delete=False, encoding="utf-8"
        ) as stream:
            tmp = Path(stream.name)
            try:
                json.dump(self.counts, stream, sort_keys=True)
                stream.flush()
                tmp.replace(self.path)
            finally:
                tmp.unlink(missing_ok=True)

    def running(self):
        self.persist()

    def record(self, key):
        total = sum(
            self.counts[name]
            for name in (
                "localResponses", "markerBlocked", "policyBlocked", "upstreamDenied"
            )
        )
        if total >= MAX_EVENTS:
            self.counts["limitReached"] = True
            self.persist()
            return False
        self.counts[key] += 1
        self.persist()
        return True

    def client_connected(self, client):
        if client.peername[0] != SUBJECT:
            client.error = "synthetic lab only"

    def server_connect(self, data):
        # Defense in depth: no destination is ever authorized.
        data.server.error = "upstream prohibited"
        self.record("upstreamDenied")

    def http_connect(self, flow):
        if flow.request.host != HOST or flow.request.port != 443:
            self.respond(flow, 403, "policyBlocked")

    def respond(self, flow, status, counter):
        # Establish a local deny before any fallible evidence operation.
        flow.response = http.Response.make(503, b"Unavailable", HEADERS)
        if self.record(counter):
            body = b"" if status == 204 else b"Denied"
            flow.response = http.Response.make(status, body, HEADERS)

    def request(self, flow):
        # Default local denial even if parsing/recording raises.
        flow.response = http.Response.make(503, b"Unavailable", HEADERS)
        request = flow.request
        body = request.raw_content
        if (
            request.host != HOST
            or (request.scheme, request.port) not in {("http", 80), ("https", 443)}
            or request.method not in {"GET", "HEAD", "POST"}
            or request.headers.get("Upgrade")
            or request.headers.get("Content-Encoding", "identity").lower()
            != "identity"
            or body is None
            or len(body) > MAX_BODY
        ):
            self.respond(flow, 403, "policyBlocked")
        elif request.path == PATH_MARKER or MARKER in body:
            self.respond(flow, 403, "markerBlocked")
        else:
            self.respond(flow, 204, "localResponses")


addons = [SyntheticSink()]
