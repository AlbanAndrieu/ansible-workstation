#!/usr/bin/env python3
"""Inventaire en lecture seule du démarrage utilisateur (W10).

Autostarts XDG et unités systemd --user.

Lit uniquement des fichiers du HOME (ou de ``--home``, pour un HOME isolé) :
aucun appel à systemctl, aucune écriture, aucun réseau. Le rapport ne contient
que des noms de fichiers, jamais les lignes Exec ni les chemins (données
personnelles possibles).
"""

from __future__ import annotations

import argparse
import configparser
import importlib.util
from pathlib import Path
import re

_COMMON = importlib.util.spec_from_file_location(
    "audit_common",
    Path(__file__).with_name("audit_common.py"),
)
common = importlib.util.module_from_spec(_COMMON)
_COMMON.loader.exec_module(common)

# La Gateway OpenClaw source est arrêtée depuis le 03/11 : elle ne doit pas revenir
# par une réparation automatique (roadmap W10).
FORBIDDEN = re.compile(r"(?i)^openclaw-gateway")
UNIT = re.compile(r"[\w@.:-]{1,128}\.(service|timer|socket|path|target)")
MAX_ENTRIES = 500


def _desktop_enabled(path):
    parser = configparser.RawConfigParser(strict=False, interpolation=None)
    parser.optionxform = str
    try:
        parser.read_string(path.read_text(encoding="utf-8", errors="replace"))
        entry = parser["Desktop Entry"]
    except (configparser.Error, KeyError):
        return None  # illisible : ni activé ni désactivé
    if entry.get("Hidden", "").strip().lower() == "true":
        return False
    return entry.get("X-GNOME-Autostart-enabled", "true").strip().lower() != "false"


def autostarts(home):
    folder = home / ".config/autostart"
    found = {"enabled": [], "disabled": [], "unreadable": []}
    if not folder.is_dir():
        return found
    for path in sorted(folder.glob("*.desktop"))[:MAX_ENTRIES]:
        if path.is_symlink() or not path.is_file():
            found["unreadable"].append(path.stem)
            continue
        state = _desktop_enabled(path)
        found[
            "unreadable" if state is None else "enabled" if state else "disabled"
        ].append(path.stem)
    return found


def user_units(home):
    folder = home / ".config/systemd/user"
    found = {"enabled": [], "dangling": [], "defined": []}
    if not folder.is_dir():
        return found
    for wants in sorted(folder.glob("*.wants"))[:MAX_ENTRIES]:
        for link in sorted(wants.iterdir())[:MAX_ENTRIES]:
            if not UNIT.fullmatch(link.name):
                continue
            # Lien cassé : unité activée dont la cible a disparu.
            found[
                "dangling" if link.is_symlink() and not link.exists() else "enabled"
            ].append(link.name)
    found["defined"] = sorted(
        p.name for p in folder.iterdir() if p.is_file() and UNIT.fullmatch(p.name)
    )[:MAX_ENTRIES]
    found["enabled"] = sorted(set(found["enabled"]))
    return found


def audit(home):
    starts, units = autostarts(home), user_units(home)
    forbidden = sorted(
        {n for n in starts["enabled"] + units["enabled"] if FORBIDDEN.match(n)},
    )
    if forbidden:
        verdict = "forbidden_startup_enabled"
    elif units["dangling"] or starts["unreadable"]:
        verdict = "inventoried_with_warnings"
    else:
        verdict = "inventoried"
    return {
        "schema": "user-startup-audit/v1",
        "read_only": True,
        "startup_audit": verdict,
        "forbidden_enabled": forbidden,
        "autostart": starts,
        "systemd_user": units,
        "system_autostart": "not_examined",
        "effective_session_state": "not_verified",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--home",
        type=Path,
        default=Path.home(),
        help="HOME à inventorier (HOME isolé pour un test)",
    )
    args = parser.parse_args(argv)
    try:
        result = audit(args.home)
    except OSError:
        result = {"startup_audit": "home_unreadable", "read_only": True}
    common.emit(result, indent=2)
    return (
        2
        if result["startup_audit"] in ("forbidden_startup_enabled", "home_unreadable")
        else 0
    )


if __name__ == "__main__":
    raise SystemExit(main())
