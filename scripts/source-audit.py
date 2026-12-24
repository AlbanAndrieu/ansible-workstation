#!/usr/bin/env python3
"""H13 / SAST-01 : audit SARIF des sources, sans réseau ni accès au HOME.

Le contrat (scan, reçu, validation OASIS, baseline) reste celui de nabla-compose,
`scripts/security/sast-sarif.py` ; ce lanceur ne fait que l'isoler :

- scanner et règles refusés si leur empreinte diffère de `opengrep-pins.json` ;
- dépôt cloné dans un répertoire privé, à une révision commitée ;
- bubblewrap : aucun réseau, seulement /usr, Python et les entrées en lecture seule.

`corpus` déroule des sources synthétiques (vulnérable, déplacé, corrigé,
régression, interruption, règles modifiées) ; `scan` analyse ce dépôt.
Lancer avec un Python qui a jsonschema : `mise run source-audit-corpus`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

REPO = Path(__file__).resolve().parents[1]
PROJECT = "AlbanAndrieu/ansible-workstation"
SYNTHETIC = "nabla-synthetic/source-audit"
GIT_IDENTITY = ("-c", "user.name=corpus", "-c", "user.email=corpus@invalid")
VULNERABLE = (
    "import subprocess\n\n\n"
    "def run(name):\n"
    '    subprocess.call("ls " + name, shell=True)\n'
)
# Une étape par commit ; chaque scénario compare deux étapes consécutives.
STEPS = {
    "vulnerable": VULNERABLE,
    "moved": "# entête ajouté\n\n" + VULNERABLE,
    "fixed": (
        "import subprocess\n\n\n"
        "def run(name):\n"
        '    subprocess.call(["ls", "--", name])\n'
    ),
    "regression": VULNERABLE,
}


class Refused(Exception):
    """Entrée non conforme : rien n'est analysé."""


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verified_inputs(compose: Path, scanner: Path) -> tuple[Path, str]:
    """Règles et empreinte épinglées par nabla-compose, après contrôle des octets."""
    pins = json.loads(
        (compose / "config/security/opengrep-pins.json").read_text(encoding="utf-8"),
    )
    rules = compose / pins["rules"]["path"]
    if sha256(scanner) != pins["scanner"]["sha256"]:
        raise Refused("scanner digest mismatch")
    if sha256(rules) != pins["rules"]["sha256"]:
        raise Refused("rules digest mismatch")
    return rules, pins["rules"]["sha256"]


def sandbox(work: Path, readonly: list[Path]) -> list[str]:
    """Liste blanche : ce qui n'est pas monté ici n'existe pas pour le scanner."""
    command = ["bwrap", "--unshare-all", "--die-with-parent", "--clearenv"]
    command += ["--setenv", "PATH", "/usr/bin", "--setenv", "HOME", "/tmp"]  # nosec B108
    command += ["--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp"]  # nosec B108
    command += ["--ro-bind", "/usr", "/usr"]
    for name in ("bin", "lib", "lib64"):
        command += ["--symlink", f"usr/{name}", f"/{name}"]
    for path in readonly:
        command += ["--ro-bind", str(path), str(path)]
    return [*command, "--bind", str(work), str(work), "--chdir", str(work)]


class Audit:
    def __init__(self, args: argparse.Namespace, work: Path) -> None:
        self.work, self.scanner, self.schema = work, args.scanner, args.schema
        self.rules, self.rules_sha = verified_inputs(args.compose, args.scanner)
        self.cli = args.compose / "scripts/security/sast-sarif.py"
        # Python et jsonschema vivent sous HOME (uv) : seuls ces dossiers sont montés.
        python = {Path(sys.base_prefix), Path(sys.prefix)}
        python |= {Path(p) for p in sys.path if p.endswith("site-packages")}
        python = {p.resolve() for p in python if p.is_dir()} | python
        inputs = {args.compose, args.scanner, args.schema}
        self.readonly = sorted(
            p for p in python | inputs if p.exists() and not p.is_relative_to("/usr")
        )
        self.python_path = ":".join(p for p in sys.path if p.endswith("site-packages"))

    def closed(self) -> bool:
        """Le bac à sable ne voit ni les clés du HOME ni le réseau."""
        test = (
            "import os, socket, sys\n"
            "if any(map(os.path.exists, sys.argv[1:])): sys.exit(3)\n"
            "try: socket.create_connection(('1.1.1.1', 443), 3)\n"
            "except OSError: sys.exit(0)\n"
            "sys.exit(4)\n"
        )
        private = [str(Path.home() / name) for name in (".ssh", ".gnupg", ".config")]
        python = str(Path(sys.executable).resolve())
        command = [*sandbox(self.work, self.readonly), python, "-c", test, *private]
        return subprocess.run(command, timeout=30, check=False).returncode == 0

    def run(self, *arguments: str) -> tuple[int, dict]:
        command = sandbox(self.work, self.readonly)
        command += ["--setenv", "PYTHONPATH", self.python_path]
        command += [str(Path(sys.executable).resolve()), "-B", str(self.cli)]
        result = subprocess.run(
            [*command, *arguments],
            capture_output=True,
            text=True,
            timeout=1000,
        )
        try:
            return result.returncode, json.loads(result.stdout)
        except ValueError:
            return result.returncode or 1, {}

    def scan(self, root: Path, name: str, project: str, **override) -> tuple[int, dict]:
        return self.run(
            *("scan", "--root", str(root), "--output", str(self.work / name)),
            *("--project", project, "--rules", str(self.rules)),
            *("--rules-sha256", override.get("rules_sha", self.rules_sha)),
            *("--scanner", str(override.get("scanner", self.scanner))),
        )

    def baseline(self, before: str, after: str) -> tuple[int, dict]:
        output = self.work / f"{before}-{after}.sarif"
        return self.run(
            *("baseline", str(self.work / before), str(self.work / after)),
            *("--schema", str(self.schema), "--output", str(output)),
        )


# La configuration git du poste (gabarits, hooks) n'entre pas dans un clone jetable.
GIT_ENV = {"PATH": "/usr/bin", "GIT_CONFIG_GLOBAL": "/dev/null"}


def git(root: Path, *arguments: str) -> None:
    command = ["git", "-C", str(root), *arguments]
    subprocess.run(command, check=True, timeout=60, env=GIT_ENV)


def corpus(audit: Audit) -> dict:
    """Résultat attendu de chaque scénario ; True si le contrat est tenu."""
    root = audit.work / "corpus"
    root.mkdir()
    git(root, "init", "-q")
    git(root, "remote", "add", "origin", f"https://github.com/{SYNTHETIC}")
    checks = {"sandbox_closed": audit.closed()}
    for step, source in STEPS.items():
        (root / "app.py").write_text(source, encoding="utf-8")
        git(root, "add", "app.py")
        git(root, *GIT_IDENTITY, "commit", "-q", "--no-gpg-sign", "-m", step)
        code, found = audit.scan(root, step, SYNTHETIC)
        expected = step != "fixed"
        checks[step] = code == 0 and (found["findings"] > 0) is expected
    states = {
        ("vulnerable", "moved"): "unchanged",
        ("moved", "fixed"): "absent",
        ("fixed", "regression"): "new",
    }
    for (before, after), state in states.items():
        code, counts = audit.baseline(before, after)
        others = {"new", "unchanged", "updated", "absent"} - {state}
        # « absent » reste une observation : la clôture n'est jamais autorisée.
        checks[f"{before}->{after}={state}"] = (
            code == 0
            and counts[state] > 0
            and not any(counts[name] for name in others)
            and counts["closure_authorized"] is False
        )
    interrupted = audit.work / "interrupted-scanner"
    interrupted.write_text("#!/bin/sh\nprintf '{\"version\":'\nkill -TERM $$\n")
    interrupted.chmod(0o700)
    code, _ = audit.scan(root, "interrupted", SYNTHETIC, scanner=interrupted)
    receipt = audit.work / "interrupted/sast-receipt.json"
    # Le rapport partiel prouve que le scan a bien démarré avant l'interruption.
    partial = (audit.work / "interrupted/opengrep.sarif").exists()
    checks["interrupted_has_no_receipt"] = (
        code != 0 and partial and not receipt.exists()
    )
    checks["interrupted_is_not_a_baseline"] = (
        audit.baseline("regression", "interrupted")[0] != 0
    )
    code, _ = audit.scan(root, "other-rules", SYNTHETIC, rules_sha="0" * 64)
    checks["changed_rules_refused"] = code != 0
    return {"checks": checks, "overall": "PASS" if all(checks.values()) else "FAIL"}


def scan_repository(audit: Audit, output: Path | None) -> dict:
    """Compteurs seulement ; le rapport reste privé, hors du dépôt."""
    root = audit.work / "source"
    subprocess.run(
        ["git", "clone", "-q", "--no-hardlinks", str(REPO), str(root)],
        check=True,
        timeout=120,
        env=GIT_ENV,
    )
    git(root, "remote", "set-url", "origin", f"https://github.com/{PROJECT}")
    code, report = audit.scan(root, "snapshot", PROJECT)
    if code:
        return {"overall": "FAIL", "reason": "scan_refused_or_interrupted"}
    snapshot = audit.work / "snapshot"
    valid, _ = audit.run("validate", str(snapshot), "--schema", str(audit.schema))
    if output:
        shutil.copytree(snapshot, output)
    receipt = json.loads((snapshot / "sast-receipt.json").read_text())
    return {
        "overall": "OBSERVED" if valid == 0 else "FAIL",
        "revision": receipt["revision"],
        "oasis_valid": valid == 0,
        **report,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("corpus", "scan"))
    for name in ("--compose", "--scanner", "--schema"):
        parser.add_argument(name, type=lambda v: Path(v).resolve(), required=True)
    parser.add_argument("--output", type=Path, help="nouveau dossier privé du rapport")
    args = parser.parse_args()
    if args.output and args.output.resolve().is_relative_to(REPO):
        parser.error("--output must stay outside this repository")
    with tempfile.TemporaryDirectory(prefix="source-audit-") as temp:
        try:
            audit = Audit(args, Path(temp).resolve())
            report = (
                corpus(audit)
                if args.mode == "corpus"
                else scan_repository(audit, args.output)
            )
        except (Refused, OSError, KeyError, ValueError) as error:
            report = {"overall": "REFUSED", "reason": str(error)[:120]}
    print(json.dumps(report, indent=2))
    return 0 if report["overall"] in {"PASS", "OBSERVED"} else 2


if __name__ == "__main__":
    sys.exit(main())
