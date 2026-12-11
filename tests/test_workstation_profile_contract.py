"""Contrat du profil minimal (question 11) : seules les tâches essentielles."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ESSENTIAL = {
    "security",
    "network",
    "system_tuning",
    "git",
    "editor",
    "python",
    "runtime_mise_uv",
    "container",
    "backup",
}


class WorkstationProfileContract(unittest.TestCase):
    def test_minimal_profile_skips_every_non_essential_import(self):
        lines = (ROOT / "tasks/workstation.yml").read_text().splitlines()
        imports = [
            (i, m.group(1))
            for i, line in enumerate(lines)
            if (m := re.search(r"import_tasks: (\w+)\.yml$", line))
        ]
        self.assertGreater(len(imports), 40)
        for i, name in imports:
            guard = "\n".join(lines[i + 1 : i + 3])
            self.assertEqual(
                "workstation_profile != 'minimal'" in guard,
                name not in ESSENTIAL,
                name,
            )

    def test_full_profile_stays_the_default(self):
        self.assertIn(
            "workstation_profile: full",
            (ROOT / "defaults/main.yml").read_text(),
        )


if __name__ == "__main__":
    unittest.main()
