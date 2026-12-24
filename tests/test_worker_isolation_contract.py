"""Tests hermétiques W16 : ni cluster ni réseau."""

import copy
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "worker_isolation",
    Path(__file__).resolve().parents[1] / "scripts/check-worker-isolation.py",
)
mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)

POD = {
    "spec": {
        "automountServiceAccountToken": False,
        "securityContext": {
            "runAsNonRoot": True,
            "seccompProfile": {"type": "RuntimeDefault"},
        },
        "volumes": [{"name": "work", "emptyDir": {}}],
        "containers": [
            {
                "name": "agent-server",
                "securityContext": {
                    "allowPrivilegeEscalation": False,
                    "readOnlyRootFilesystem": True,
                    "capabilities": {"drop": ["ALL"]},
                },
                "resources": {"limits": {"cpu": "4", "memory": "6Gi"}},
            },
        ],
    },
}
UP = dict.fromkeys(mod.DENIED, True)
ISOLATED = {**dict.fromkeys(mod.ALLOWED, True), **dict.fromkeys(mod.DENIED, False)}


class WorkerIsolation(unittest.TestCase):
    def test_compliant_pod_has_no_finding(self):
        self.assertEqual(mod.spec_findings(POD), [])

    def test_each_escape_is_reported(self):
        def container(pod):
            return pod["spec"]["containers"][0]

        cases = {
            "host:hostNetwork": lambda p: p["spec"].update(hostNetwork=True),
            "service_account_token": lambda p: p["spec"].pop(
                "automountServiceAccountToken",
            ),
            "volume:sock": lambda p: p["spec"]["volumes"].append(
                {"name": "sock", "hostPath": {"path": "/var/run/docker.sock"}},
            ),
            "agent-server:privileged": lambda p: container(p)["securityContext"].update(
                privileged=True,
            ),
            "agent-server:capabilities": lambda p: container(p)[
                "securityContext"
            ].update(capabilities={"drop": ["ALL"], "add": ["NET_ADMIN"]}),
            "agent-server:device": lambda p: container(p)["resources"]["limits"].update(
                {"nvidia.com/gpu": "1"},
            ),
            "agent-server:no_limits": lambda p: container(p).pop("resources"),
        }
        for finding, mutate in cases.items():
            with self.subTest(finding=finding):
                pod = copy.deepcopy(POD)
                mutate(pod)
                self.assertEqual(mod.spec_findings(pod), [finding])

    def test_network_needs_positive_controls(self):
        self.assertEqual(mod.network_verdict(UP, ISOLATED)["status"], "PASS")
        leak = mod.network_verdict(UP, {**ISOLATED, "router": True})
        self.assertEqual((leak["status"], leak["leaks"]), ("FAIL", ["router"]))
        # Résultat absent : traité comme une fuite, jamais comme un refus prouvé.
        partial = {k: v for k, v in ISOLATED.items() if k != "router"}
        self.assertEqual(mod.network_verdict(UP, partial)["status"], "FAIL")
        dead = mod.network_verdict(UP, dict.fromkeys(ISOLATED, False))
        self.assertEqual(dead["status"], "NOT_PROVEN")
        down = mod.network_verdict({**UP, "truenas_ssh": False}, ISOLATED)
        self.assertEqual(down["status"], "NOT_PROVEN")

    def test_offline_mode_never_calls_kubectl(self):
        with (
            patch.dict(mod.os.environ, {"AGENT_EXECUTION_MODE": "offline"}),
            patch.object(mod, "kubectl") as kubectl,
        ):
            self.assertEqual(mod.main(), 2)
        kubectl.assert_not_called()


if __name__ == "__main__":
    unittest.main()
