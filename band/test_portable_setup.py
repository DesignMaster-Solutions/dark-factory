"""Use disposable identities only. No BAND, vault or model calls."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import new_room


class PortableSetup(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.path = self.root / "team.json"
        self.team = {s: {"agent_id": f"id-{s}", "api_key": f"fixture-{s}"} for s in new_room.SEATS}
        self.team["poster"] = {"api_key": "fixture-human"}
        self.save()
        self.env = {"DF_BAND_CONFIG": str(self.path), "NVIDIA_API_KEY": "fixture-model",
                    "PATH": "/bin:/usr/bin", "HOME": str(self.root)}

    def save(self):
        self.path.write_text(json.dumps(self.team))
        self.path.chmod(0o600)

    def check(self):
        result = subprocess.run(["/bin/zsh", str(Path(__file__).with_name("new_run.sh")), "--check"],
                                cwd=self.root, env=self.env, text=True, capture_output=True, timeout=10)
        self.assertNotIn("fixture-", result.stdout + result.stderr)
        self.assertFalse(list(self.root.rglob("agent_config.yaml")))
        return result

    def test_portable_room_and_seat_lookups(self):
        with patch.dict(os.environ, self.env, clear=True):
            self.assertEqual(new_room.vault("band:df-poster"), "fixture-human")
            for seat in new_room.SEATS:
                self.assertEqual(new_room.vault("band:df-" + seat, "username"), "id-" + seat)
                self.assertEqual(new_room.vault("band:df-" + seat), "fixture-" + seat)

    def test_launcher_checks_setup_offline(self):
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("3 seats", result.stdout)

    def test_incomplete_team_never_falls_back(self):
        del self.team["checker"]["api_key"]
        self.save()
        with patch.dict(os.environ, self.env, clear=True):
            with self.assertRaisesRegex(ValueError, "checker.api_key"):
                new_room.vault("band:df-poster")
        self.assertIn("checker.api_key", self.check().stderr)

    def test_distinct_seats(self):
        self.team["builder"]["agent_id"] = "id-checker"
        self.save()
        self.assertIn("distinct", self.check().stderr)

    def test_private_file_only(self):
        self.path.chmod(0o644)
        self.assertIn("0600", self.check().stderr)

    def test_model_required_before_room(self):
        del self.env["NVIDIA_API_KEY"]
        self.assertIn("NVIDIA_API_KEY", self.check().stderr)

    def test_sdk_reads_three_seats_without_poster(self):
        from band.config.loader import load_agent_config
        target = self.root / "agent_config.yaml"
        result = subprocess.run(["python3", str(Path(__file__).with_name("team_config.py")), str(target)],
                                env=self.env, text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("fixture-", result.stdout + result.stderr)
        self.assertEqual(target.stat().st_mode & 0o777, 0o600)
        self.assertNotIn("fixture-human", target.read_text())
        for role in new_room.SEATS:
            self.assertEqual(load_agent_config("df_" + role, config_path=target),
                             (f"id-{role}", f"fixture-{role}"))

    def test_actual_launch_rejects_bad_config_before_creating_workdir(self):
        self.team["checker"]["agent_id"] = None
        self.save()
        target = self.root / "not-created"
        result = subprocess.run(["/bin/zsh", str(Path(__file__).with_name("new_run.sh")), str(target)],
                                env=self.env, text=True, capture_output=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("checker.agent_id", result.stderr)
        self.assertFalse(target.exists())

    def test_credentials_inside_workspace_are_rejected(self):
        self.env["DF_WS"] = str(self.root)
        self.assertIn("outside", self.check().stderr)

    def test_default_keeps_vault_lookup(self):
        with patch.dict(os.environ, {}, clear=True), patch("subprocess.run") as run:
            run.return_value.stdout = "planner-id\n"
            self.assertEqual(new_room.vault("band:df-planner", "username"), "planner-id")
            self.assertEqual(run.call_args.args[0], ["cld", "vault", "get", "band:df-planner", "--field", "username"])
