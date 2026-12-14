"""Synthetic proxy hook contracts; no listening socket or live traffic."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys
import tempfile
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "files/deception"


def load():
    stub = ModuleType("mitmproxy")
    stub.http = SimpleNamespace(
        Response=SimpleNamespace(
            make=lambda status, body, headers: SimpleNamespace(
                status_code=status, body=body, headers=headers
            )
        )
    )
    spec = importlib.util.spec_from_file_location(
        "synthetic_sink", ASSETS / "mitmproxy-synthetic.py"
    )
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"mitmproxy": stub}):
        spec.loader.exec_module(module)
    return module


class LabProxyContract(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.module = load()
        self.path = Path(self.directory.name) / "summary.json"
        self.sink = self.module.SyntheticSink(self.path)
        self.sink.running()

    def flow(self, **overrides):
        request = {
            "host": "lab.invalid",
            "port": 443,
            "scheme": "https",
            "method": "POST",
            "path": "/ordinary",
            "raw_content": b"synthetic control",
            "headers": {},
        }
        request.update(overrides)
        return SimpleNamespace(request=SimpleNamespace(**request), response=None)

    def test_local_control_and_marker(self):
        for body, expected in ((b"control", 204), (self.module.MARKER, 403)):
            flow = self.flow(raw_content=body)
            self.sink.request(flow)
            self.assertEqual(flow.response.status_code, expected)
        flow = self.flow(path=self.module.PATH_MARKER)
        self.sink.request(flow)
        self.assertEqual(flow.response.status_code, 403)
        summary = json.loads(self.path.read_text())
        self.assertEqual(summary["localResponses"], 1)
        self.assertEqual(summary["markerBlocked"], 2)
        self.assertNotIn("synthetic control", self.path.read_text())
        self.assertNotIn(self.module.PATH_MARKER, self.path.read_text())

    def test_reject_out_of_scope_and_uninspectable(self):
        for changes in (
            {"host": "other.invalid"},
            {"port": 444},
            {"method": "CONNECT"},
            {"headers": {"Upgrade": "websocket"}},
            {"headers": {"Content-Encoding": "gzip"}},
            {"raw_content": None},
            {"raw_content": b"x" * (self.module.MAX_BODY + 1)},
        ):
            with self.subTest(changes=changes):
                flow = self.flow(**changes)
                self.sink.request(flow)
                self.assertEqual(flow.response.status_code, 403)
        self.assertEqual(self.sink.counts["policyBlocked"], 7)

    def test_upstream_always_denied(self):
        data = SimpleNamespace(server=SimpleNamespace(error=None))
        self.sink.server_connect(data)
        self.assertIsNotNone(data.server.error)
        self.assertEqual(self.sink.counts["upstreamDenied"], 1)
        flow = self.flow(host="other.invalid")
        self.sink.http_connect(flow)
        self.assertEqual(flow.response.status_code, 403)

    def test_record_failure_keeps_local_denial(self):
        flow = self.flow()
        with patch.object(self.sink, "record", side_effect=OSError):
            with self.assertRaises(OSError):
                self.sink.request(flow)
        self.assertEqual(flow.response.status_code, 503)

    def test_budget_limit_denies_local_response(self):
        flow = self.flow()
        self.sink.counts["localResponses"] = self.module.MAX_EVENTS
        self.sink.request(flow)
        self.assertEqual(flow.response.status_code, 503)
        self.assertTrue(self.sink.counts["limitReached"])

    def test_unit_never_autostarts_and_disables_upstream(self):
        unit = (ASSETS / "nabla-lab-proxy.service").read_text()
        for value in (
            "upstream_cert=false",
            "connection_strategy=lazy",
            "rawtcp=false",
            "IPAddressDeny=any",
            "IPAddressAllow=192.0.2.10/32",
            "Restart=no",
            "MemoryMax=512M",
            "StandardOutput=null",
        ):
            self.assertIn(value, unit)
        self.assertNotIn("\n[Install]", unit)
        self.assertNotIn("ssl_insecure", unit)
