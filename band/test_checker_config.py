"""The staged reviewer may inspect a revision and run the two dispatched checks."""
import json
import os
from pathlib import Path
import subprocess
import unittest

SCRIPT = Path(__file__).with_name("checker_config.py")
PROBE = "sh offline.sh stage-1 60 --ready 8080 /health"
JOB = f"@Planner Build the service.\nStartup check: `{PROBE}`\nCheck: `sh check.sh 1`."


class CheckerConfigTests(unittest.TestCase):
    def config(self, job):
        return subprocess.run(["python3", str(SCRIPT)], env=dict(os.environ, DF_JOB=job),
                              capture_output=True, text=True, timeout=5)

    def test_staged_reviewer_only_has_inspection_and_named_checks(self):
        result = self.config(JOB)
        self.assertEqual(result.returncode, 0, result.stderr)
        rules = json.loads(result.stdout)["permission"]
        self.assertEqual(rules["edit"], "deny")
        self.assertEqual(rules["task"], "deny")
        self.assertEqual(list(rules["bash"])[0], "*")
        self.assertEqual(rules["bash"]["*"], "deny")
        self.assertEqual({k for k, v in rules["bash"].items() if v == "allow"},
                         {PROBE, "sh check.sh 1", "git rev-parse HEAD", "git status --short"})

    def test_invalid_or_missing_probe_is_not_a_wildcard(self):
        for cmd in ["sh offline.sh . *", PROBE + " && echo wrong", PROBE + " > file", ""]:
            self.assertNotEqual(self.config(JOB.replace(PROBE, cmd)).returncode, 0)

    def test_ordinary_jobs_keep_their_previous_checks(self):
        self.assertEqual(json.loads(self.config("Check: `pytest -q`").stdout),
                         {"permission": {"edit": "deny", "task": "deny"}})
