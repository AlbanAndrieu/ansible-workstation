"""Tests purs de l'inventaire de démarrage (W10) : HOME temporaire, sans systemctl."""

import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/audit-user-startup.py"
spec = importlib.util.spec_from_file_location("userstartup", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def desktop(home, name, extra=""):
    path = home / ".config/autostart" / f"{name}.desktop"
    path.parent.mkdir(parents=True, exist_ok=True)
    exec_line = f"Exec=/home/secret/bin/{name} --token=abc"
    path.write_text(f"[Desktop Entry]\nType=Application\n{exec_line}\n{extra}")


def enable(home, unit, target_exists=True):
    user = home / ".config/systemd/user"
    (user / "default.target.wants").mkdir(parents=True, exist_ok=True)
    target = user / unit
    if target_exists:
        target.write_text("[Service]\nExecStart=/bin/true\n")
    os.symlink(target, user / "default.target.wants" / unit)


class UserStartupContracts(unittest.TestCase):
    def run_main(self, home):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = mod.main(["--home", str(home)])
        return code, json.loads(out.getvalue()), out.getvalue()

    def test_empty_isolated_home_is_inventoried(self):
        with tempfile.TemporaryDirectory() as d:
            code, report, _ = self.run_main(Path(d))
        self.assertEqual((code, report["startup_audit"]), (0, "inventoried"))
        self.assertEqual(report["autostart"]["enabled"], [])

    def test_states_and_no_exec_or_path_leak(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            desktop(home, "deskflow")
            desktop(home, "barrier", "Hidden=true\n")
            desktop(home, "synergy", "X-GNOME-Autostart-enabled=false\n")
            (home / ".config/autostart/broken.desktop").write_text("not an ini")
            enable(home, "cleanup.timer")
            code, report, raw = self.run_main(home)
        self.assertEqual(code, 0)
        self.assertEqual(report["startup_audit"], "inventoried_with_warnings")
        self.assertEqual(
            report["autostart"],
            {
                "enabled": ["deskflow"],
                "disabled": ["barrier", "synergy"],
                "unreadable": ["broken"],
            },
        )
        self.assertEqual(report["systemd_user"]["enabled"], ["cleanup.timer"])
        for secret in ("--token", "abc", "/home/secret", d):
            self.assertNotIn(secret, raw)

    def test_openclaw_gateway_reactivation_fails(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            enable(home, "openclaw-gateway.service")
            code, report, _ = self.run_main(home)
        self.assertEqual(
            (code, report["startup_audit"]),
            (2, "forbidden_startup_enabled"),
        )
        self.assertEqual(report["forbidden_enabled"], ["openclaw-gateway.service"])

    def test_dangling_enabled_unit_is_a_warning(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            enable(home, "gone.service", target_exists=False)
            code, report, _ = self.run_main(home)
        self.assertEqual(
            (code, report["systemd_user"]["dangling"]),
            (0, ["gone.service"]),
        )


if __name__ == "__main__":
    unittest.main()
