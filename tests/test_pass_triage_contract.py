"""The workstation routes to one installed engine, never an OS apply."""

import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PassTriageContract(unittest.TestCase):
    def test_existing_gates_and_only_explicit_local_root(self):
        tasks = tomllib.loads((ROOT / "mise.toml").read_text())["tasks"]
        for action in ("start", "check", "report"):
            self.assertEqual(
                tasks[f"agent-pass-{action}"]["run"],
                f'pass-triage {action} --root "$(git rev-parse --show-toplevel)"',
            )
        self.assertIn("test-offline", tasks["quality"]["run"])
        self.assertNotIn("pass-triage", tasks["quality"]["run"])

    def test_policy_requires_opt_in_and_actual_tool_call(self):
        policy = " ".join((ROOT / "AGENTS.md").read_text().split())
        for marker in (
            "isolated worktree",
            "reviewed user-installed",
            "calls a tool",
            "do not install automatically",
            "NOT_RUN",
        ):
            self.assertIn(marker, policy)
        self.assertFalse((ROOT / "scripts/devbox-pass-triage.py").exists())


if __name__ == "__main__":
    unittest.main()
