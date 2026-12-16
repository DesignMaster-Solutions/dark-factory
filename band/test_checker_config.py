"""The staged reviewer may inspect a revision and run the two dispatched checks."""
import json
import os
from pathlib import Path
import subprocess
import unittest

SCRIPT = Path(__file__).with_name("checker_config.py")
PROBE = "sh offline.sh stage-1 60 --ready 8080 /health"
JOB = f"@Planner Build the service.\nStartup check: `{PROBE}`\nCheck: `sh check.sh 1`."

TRIAL = {"docker build *", "docker run -d *", "docker rm *", "docker logs *", "docker restart *",
         "curl *localhost:18080*", "curl *127.0.0.1:18080*", "sleep ?", "python3 -m json.tool"}


class CheckerConfigTests(unittest.TestCase):
    def config(self, job, *args):
        return subprocess.run(["python3", str(SCRIPT), *args], env=dict(os.environ, DF_JOB=job),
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
                         {PROBE, "sh check.sh 1", "git rev-parse HEAD", "git status --short"} | TRIAL)

    def test_staged_builder_can_commit_but_cannot_search_the_host_shell(self):
        result = self.config(JOB, "builder")
        self.assertEqual(result.returncode, 0, result.stderr)
        rules = json.loads(result.stdout)["permission"]
        self.assertEqual(rules["external_directory"], "deny")
        self.assertEqual(rules["task"], "deny")
        self.assertNotEqual(rules.get("edit"), "deny")
        allowed = rules["bash"]
        self.assertEqual(allowed["*"], "deny")
        self.assertEqual({k for k, v in allowed.items() if v == "allow"},
                         {PROBE, "sh check.sh 1", "git rev-parse HEAD", "git status --short",
                          "git add -A", "git commit -m *"} | TRIAL)
        # last match wins: a request to the trial port may not also read a host file or leave the machine
        self.assertEqual(list(allowed)[-3:], ["curl *file:*", "curl *https:*", "docker *--host*"])
        self.assertTrue(all(allowed[k] == "deny" for k in list(allowed)[-3:]))
        self.assertEqual(json.loads(self.config("Ordinary job", "builder").stdout), {})

    def test_later_stage_lets_only_builder_copy_the_finished_folder(self):
        job = JOB.replace("\n", "\nStart from: `cp -R stage-1 stage-2`\n", 1)
        copy = {"cp -R stage-1 stage-2", "git checkout * -- stage-*"}
        builder = json.loads(self.config(job, "builder").stdout)["permission"]["bash"]
        self.assertTrue(copy <= set(builder))
        self.assertFalse(copy & set(json.loads(self.config(job).stdout)["permission"]["bash"]))
        other = json.loads(self.config(job.replace("cp -R stage-1 stage-2", "cp -R / stage-2"), "builder").stdout)
        self.assertFalse([k for k in other["permission"]["bash"] if k.startswith("cp")])

    def test_invalid_or_missing_probe_is_not_a_wildcard(self):
        for cmd in ["sh offline.sh . *", PROBE + " && echo wrong", PROBE + " > file", ""]:
            self.assertNotEqual(self.config(JOB.replace(PROBE, cmd)).returncode, 0)

    def test_ordinary_jobs_keep_their_previous_checks(self):
        self.assertEqual(json.loads(self.config("Check: `pytest -q`").stdout),
                         {"permission": {"edit": "deny", "task": "deny"}})
