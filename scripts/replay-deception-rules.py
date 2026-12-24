#!/usr/bin/env python3
"""W15 / HP-03 : rejouer les règles Suricata du labo sur des captures fabriquées.

Aucun trafic réel : les paquets sont écrits dans un fichier par ce script, entre
adresses de documentation, puis lus par un vrai Suricata dans un conteneur sans
réseau, sans capacité et à racine en lecture seule. Chaque EVE passe par la
projection du dépôt, `summarize-deception-eve.py`.

Une capture à laquelle il manque un segment ne prouve pas l'absence de marqueur :
les scénarios `lost_*` exigent que le moteur signale ce trou.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
RULES = ROOT / "files/deception/synthetic.rules"
CONFIG = ROOT / "files/deception/suricata-offline.yaml"
# Même version et même empreinte que l'App Suricata de nabla-compose.
IMAGE = (
    "jasonish/suricata:8.0.9@sha256:"
    "95cdabc09d8b52c0c783e421793e9434568b7bafba3b8cf9e192e00593f39cdf"
)
SUBJECT, OTHER, SENSOR = "192.0.2.10", "192.0.2.99", "192.0.2.2"
URI = "/nabla-lab/hp03-synthetic"
MARKER = "NABLA-LAB-SYNTHETIC-HP10-V1"
SYN, ACK, PSH_ACK, FIN_ACK = 0x02, 0x10, 0x18, 0x11
EPOCH = 1_766_000_000  # horodatage fixe : captures identiques d'un rejeu à l'autre

_SPEC = importlib.util.spec_from_file_location(
    "summarize_eve",
    Path(__file__).with_name("summarize-deception-eve.py"),
)
eve = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(eve)


def request(uri: str, body: str = "") -> bytes:
    head = f"POST {uri} HTTP/1.1\r\nHost: lab.invalid\r\nContent-Length: {len(body)}"
    return f"{head}\r\n\r\n{body}".encode()


def checksum(data: bytes) -> int:
    data += b"\0" * (len(data) % 2)
    total = sum(struct.unpack(f"!{len(data) // 2}H", data))
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return ~total & 0xFFFF


def packet(src, dst, sport, dport, seq, ack, flags, payload=b"") -> bytes:
    """Trame Ethernet/IPv4/TCP avec sommes de contrôle valides."""
    addresses = b"".join(bytes(map(int, ip.split("."))) for ip in (src, dst))
    tcp = struct.pack("!HHIIBBHHH", sport, dport, seq, ack, 5 << 4, flags, 65535, 0, 0)
    pseudo = addresses + struct.pack("!BBH", 0, 6, len(tcp) + len(payload))
    tcp = tcp[:16] + struct.pack("!H", checksum(pseudo + tcp + payload)) + tcp[18:]
    size = 20 + len(tcp) + len(payload)
    ip = struct.pack("!BBHHHBBH", 0x45, 0, size, 0, 0x4000, 64, 6, 0) + addresses
    ip = ip[:10] + struct.pack("!H", checksum(ip)) + ip[12:]
    return b"\x02\0\0\0\0\x02\x02\0\0\0\0\x01\x08\0" + ip + tcp + payload


def session(segments, src=SUBJECT, dst=SENSOR, drop: int | None = None) -> list[bytes]:
    """Session TCP complète ; `drop` retire un segment client de la capture."""
    client, server, sport = 1000, 5000, 40000
    out = [
        packet(src, dst, sport, 80, client, 0, SYN),
        packet(dst, src, 80, sport, server, client + 1, SYN | ACK),
        packet(src, dst, sport, 80, client + 1, server + 1, ACK),
    ]
    seq, server = client + 1, server + 1
    for index, data in enumerate(segments):
        if index != drop:
            out.append(packet(src, dst, sport, 80, seq, server, PSH_ACK, data))
        seq += len(data)
        # Le serveur acquitte tout : l'octet manquant l'est pour le capteur seul.
        out.append(packet(dst, src, 80, sport, server, seq, ACK))
    reply = b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\n\r\n"
    out.append(packet(dst, src, 80, sport, server, seq, PSH_ACK, reply))
    server += len(reply)
    out.append(packet(src, dst, sport, 80, seq, server, FIN_ACK))
    out.append(packet(dst, src, 80, sport, server, seq + 1, FIN_ACK))
    out.append(packet(src, dst, sport, 80, seq + 1, server + 1, ACK))
    return out


def pcap(packets: list[bytes]) -> bytes:
    out = struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1)
    for index, data in enumerate(packets):
        out += struct.pack("<IIII", EPOCH, index * 1000, len(data), len(data)) + data
    return out


def scenarios() -> dict[str, tuple[list[bytes], tuple[int, int], bool]]:
    """Nom → (paquets, (alertes URI, alertes corps), trou de capture attendu)."""
    both = request(URI, MARKER)
    cut = both.index(MARKER.encode()) + 9
    filler = "x" * 400
    long_body = request("/ordinary", filler + MARKER + filler)
    start = long_body.index(MARKER.encode())
    end = start + len(MARKER)
    pieces = [long_body[:start], long_body[start:end], long_body[end:]]
    last = request("/ordinary", filler + MARKER)
    return {
        "witness": (session([request("/ordinary", "hello")]), (0, 0), False),
        "both_markers": (session([both]), (1, 1), False),
        "encoded_uri": (
            session([request(URI.replace("nabla", "%6eabla"))]),
            (1, 0),
            False,
        ),
        "marker_split_in_two": (session([both[:cut], both[cut:]]), (1, 1), False),
        "near_miss": (session([request(URI + "x", MARKER[:-1])]), (0, 0), False),
        "other_source": (session([both], src=OTHER), (0, 0), False),
        "lost_in_the_middle": (session(pieces, drop=1), (0, 0), True),
        "lost_at_the_end": (
            session([last[:start], last[start:]], drop=1),
            (0, 0),
            True,
        ),
    }


def suricata(work: Path, *arguments: str) -> None:
    command = ["docker", "run", "--rm", "--network", "none", "--cap-drop", "ALL"]
    command += ["--security-opt", "no-new-privileges", "--read-only"]
    command += ["--memory", "1g", "--cpus", "2", "--tmpfs", "/tmp"]  # nosec B108
    command += ["--tmpfs", "/var/run/suricata", "--entrypoint", "suricata"]
    command += ["--user", f"{os.getuid()}:{os.getgid()}"]
    command += ["-v", f"{RULES}:/rules:ro", "-v", f"{CONFIG}:/config:ro"]
    command += ["-v", f"{work}:/work", IMAGE]
    command += ["-c", "/config", "-S", "/rules", "-l", "/work"]
    command += ["--runmode", "single", *arguments]
    subprocess.run(command, check=True, capture_output=True, timeout=120)


def capture_gaps(path: Path) -> int | None:
    """Trous vus par le moteur ; None si les statistiques manquent.

    `reassembly_gap` seul ne voit pas une perte en fin d'échange, faute de données
    après le trou ; `ack_unseen_data` compte les acquittements de données jamais vues.
    """
    gaps = None
    for line in path.read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        if record.get("event_type") == "stats":
            tcp = record["stats"]["tcp"]
            gaps = tcp["reassembly_gap"] + tcp["ack_unseen_data"]
    return gaps


def judge(summary: dict, gaps: int | None, expected: tuple, gap_expected: bool) -> bool:
    observed = (summary["uriAlerts"], summary["bodyAlerts"])
    return gaps is not None and observed == expected and (gaps > 0) is gap_expected


def replay(work: Path) -> dict:
    suricata(work, "-T")
    results = {}
    for name, (packets, expected, gap_expected) in scenarios().items():
        folder = work / name
        folder.mkdir(mode=0o700)
        (folder / "in.pcap").write_bytes(pcap(packets))
        suricata(folder, "-r", "/work/in.pcap")
        source = folder / "eve.json"
        source.chmod(0o600)
        summary, gaps = eve.summarize(source), capture_gaps(source)
        results[name] = {
            "ok": judge(summary, gaps, expected, gap_expected),
            "uri": summary["uriAlerts"],
            "body": summary["bodyAlerts"],
            "gaps": gaps,
        }
    passed = all(row["ok"] for row in results.values())
    return {
        "overall": "PASS" if passed else "FAIL",
        "engine": IMAGE,
        "rules_sha256": hashlib.sha256(RULES.read_bytes()).hexdigest(),
        "scenarios": results,
    }


def main() -> int:
    if os.environ.get("AGENT_EXECUTION_MODE") != "workstation":
        report = {"overall": "NOT_RUN", "reason": "workstation_mode_required"}
    else:
        os.umask(0o077)
        with tempfile.TemporaryDirectory(prefix="deception-replay-") as temp:
            try:
                report = replay(Path(temp).resolve())
            except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
                report = {"overall": "NOT_RUN", "reason": type(error).__name__}
    print(json.dumps(report, indent=2))
    return 0 if report["overall"] == "PASS" else 2


if __name__ == "__main__":
    sys.exit(main())
