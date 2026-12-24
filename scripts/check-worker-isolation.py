#!/usr/bin/env python3
"""W16 : isolement réel du worker OpenHands du poste (spécification du pod et réseau).

Lecture seule : `kubectl get`, puis des connexions TCP sans donnée ouvertes depuis
le pod. Chaque cible interdite est d'abord jointe depuis le poste : une cible
arrêtée ne prouve aucun filtrage. Une cible admise doit répondre depuis le pod,
sinon un réseau mort passerait pour un isolement réussi.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys

NAMESPACE = "openhands"
SELECTOR = "app.kubernetes.io/name=agent-server,nabla.io/worker=taloswkws"
CONTAINER = "agent-server"
ALLOWED = {"litellm": ("172.17.0.24", 4000), "github": ("github.com", 443)}
DENIED = {
    "workstation_ollama": ("172.17.0.57", 11434),
    "workstation_node_exporter": ("172.17.0.57", 9100),
    "truenas_ui": ("172.17.0.24", 443),
    "truenas_ssh": ("172.17.0.24", 9922),
    "truenas_prometheus": ("172.17.0.24", 9090),
    "router": ("172.17.0.1", 80),
    "internet": ("example.com", 443),
}
# Exécuté tel quel dans le pod ; les cibles arrivent en argument.
PROBE = """
import json, socket, sys
out = {}
for name, (host, port) in json.loads(sys.argv[1]).items():
    try:
        socket.create_connection((host, port), 4).close()
        out[name] = True
    except OSError:
        out[name] = False
print(json.dumps(out))
"""


def spec_findings(pod: dict) -> list[str]:
    """Écarts d'isolement déclarés ; liste vide si le contrat est tenu."""
    spec = pod["spec"]
    found = [f"host:{k}" for k in ("hostNetwork", "hostPID", "hostIPC") if spec.get(k)]
    if spec.get("automountServiceAccountToken") is not False:
        found.append("service_account_token")
    allowed_volumes = {"emptyDir", "secret", "configMap"}
    found += [
        f"volume:{volume['name']}"
        for volume in spec.get("volumes", [])
        if not (set(volume) - {"name"}) <= allowed_volumes
    ]
    pod_context = spec.get("securityContext", {})
    for container in spec.get("initContainers", []) + spec["containers"]:
        context = {**pod_context, **container.get("securityContext", {})}
        limits = container.get("resources", {}).get("limits", {})
        rules = {
            "privileged": bool(context.get("privileged")),
            "privilege_escalation": context.get("allowPrivilegeEscalation")
            is not False,
            "root": context.get("runAsNonRoot") is not True,
            "writable_root": context.get("readOnlyRootFilesystem") is not True,
            "capabilities": context.get("capabilities") != {"drop": ["ALL"]},
            "seccomp": context.get("seccompProfile", {}).get("type")
            != "RuntimeDefault",
            "no_limits": not {"cpu", "memory"} <= set(limits),
            "device": any("/" in name for name in limits),
        }
        found += [f"{container['name']}:{name}" for name, bad in rules.items() if bad]
    return sorted(found)


def network_verdict(from_host: dict, from_pod: dict) -> dict:
    """PASS exige des témoins positifs ; une fuite l'emporte sur tout le reste."""
    leaks = sorted(name for name in DENIED if from_pod.get(name) is not False)
    unproven = sorted(name for name in DENIED if not from_host.get(name))
    dead = sorted(name for name in ALLOWED if not from_pod.get(name))
    status = "FAIL" if leaks else "NOT_PROVEN" if unproven or dead else "PASS"
    return {
        "status": status,
        "leaks": leaks,
        "target_down_from_host": unproven,
        "allowed_unreachable": dead,
    }


def reachable(targets: dict) -> dict:
    result = {}
    for name, target in targets.items():
        try:
            socket.create_connection(target, 4).close()
            result[name] = True
        except OSError:
            result[name] = False
    return result


def kubectl(*args: str, stdin: str | None = None) -> str:
    return subprocess.run(
        ["kubectl", "-n", NAMESPACE, *args],
        input=stdin,
        capture_output=True,
        text=True,
        check=True,
        timeout=90,
    ).stdout


def main() -> int:
    if os.environ.get("AGENT_EXECUTION_MODE") != "workstation":
        print(json.dumps({"overall": "NOT_RUN", "reason": "workstation_mode_required"}))
        return 2
    try:
        pods = json.loads(kubectl("get", "pods", "-l", SELECTOR, "-o", "json"))["items"]
        running = [p for p in pods if p["status"]["phase"] == "Running"]
        if len(running) != 1:
            raise ValueError("one running worker expected")
        pod = running[0]
        targets = json.dumps({**ALLOWED, **DENIED})
        command = ("--", "python3", "-", targets)
        name = pod["metadata"]["name"]
        output = kubectl("exec", "-i", name, "-c", CONTAINER, *command, stdin=PROBE)
        from_pod = json.loads(output)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        # Le message de kubectl peut citer le cluster : seul le type est publié.
        reason = type(error).__name__
        print(json.dumps({"overall": "NOT_RUN", "reason": reason}))
        return 2
    findings = spec_findings(pod)
    network = network_verdict(reachable(DENIED), from_pod)
    overall = "FAIL" if findings else network["status"]
    report = {
        "schema": "nabla.worker-isolation.v1",
        "overall": overall,
        "node": pod["spec"].get("nodeName"),
        "spec_findings": findings,
        "network": network,
    }
    print(json.dumps(report, indent=2))
    return 0 if overall == "PASS" else 2


if __name__ == "__main__":
    sys.exit(main())
