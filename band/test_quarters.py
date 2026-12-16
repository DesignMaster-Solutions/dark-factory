"""The stage gate plays whole quarters: a broken rule, a lost restart or a weak plan blocks, a good service passes."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORLD = '''
import os
class WorldError(Exception): pass
def make_quarter(seed): return {"seed": seed}
class Result: loss = 0
class Http:
    slowest = 0.1
    def __init__(self, url): self.client = self; self.url = url
    def reset(self, body): pass
    def reconnect(self): print("reconnected")
    def get(self, path, timeout): return self
    def post(self, path, json, timeout): self.status_code, self.text = int(os.environ.get("IMPORT", "204")), "no"; return self
    def json(self): return {}
class World:
    def __init__(self, quarter, service, stage): self.day, self.result, self.service = 0, Result(), service; self.mine = hasattr(service, "url")
    def finished(self): return self.day == 40
    def replay_last(self): print("replayed on day", self.day)
    def step(self):
        if self.mine and os.environ.get("BREAK") == str(self.day): raise WorldError("day 5: exposures differ")
        self.day += 1
    def play(self): self.result.loss = 200; return self.result
def audit(world): world.result.loss = int(os.environ.get("LOSS", "100"))
'''
DRIVER = '''
def build_image(path): assert (path / "Dockerfile").is_file(); return path.name
def start_service(image): print("started", image); return image, "http://x", None
def wait_healthy(url, container): pass
def stop(name): pass
def remove_image(name): pass
'''


class QuarterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="df-quarters-"))
        self.addCleanup(shutil.rmtree, self.tmp)
        tests = self.tmp / "challenges/t/test"
        for folder in (tests, self.tmp / "harness", self.tmp / "bin", self.tmp / "repo/stage-1", self.tmp / "repo/stage-2"):
            folder.mkdir(parents=True)
        (tests / "world_1.py").write_text(WORLD)
        (tests / "world_2.py").write_text("from world_1 import *\n")
        (self.tmp / "harness/docker_driver.py").write_text(DRIVER)
        (self.tmp / "bin/docker").write_text('#!/bin/sh\necho "docker $1" >> "$0.log"\n')
        (self.tmp / "bin/docker").chmod(0o755)
        for n in (1, 2):
            (self.tmp / f"repo/stage-{n}/Dockerfile").write_text("FROM scratch\n")

    def play(self, stage=1, track="t", **env):
        return subprocess.run([sys.executable, str(ROOT / "gate/quarters.py"), str(self.tmp), track, str(stage),
                               str(self.tmp / "repo")], capture_output=True, text=True, timeout=20,
                              env=dict(os.environ, PATH=f"{self.tmp / 'bin'}:{os.environ['PATH']}", **env))

    def test_good_service_passes_after_a_restart(self):
        result = self.play()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.count("replayed on day 20"), 3)
        self.assertEqual((self.tmp / "bin/docker.log").read_text().split("\n")[:2], ["docker kill", "docker start"])
        self.assertIn("Loss: 50.0%", result.stdout)

    def test_broken_rule_blocks_with_the_reason_and_the_other_quarters_still_run(self):
        result = self.play(BREAK="5")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout.count("BROKEN: WorldError: day 5: exposures differ"), 3)

    def test_plans_no_better_than_allowed_block(self):
        self.assertEqual(self.play(LOSS="160").returncode, 1)
        self.assertEqual(self.play(LOSS="160", DF_MAX_LOSS="90").returncode, 0)

    def test_later_stage_also_starts_on_the_previous_folder(self):
        result = self.play(2)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("replayed on day 30", result.stdout)
        self.assertIn("QUARTER 1 started on stage 1 kept every rule", result.stdout)
        refused = self.play(2, IMPORT="422")
        self.assertEqual(refused.returncode, 1)
        self.assertIn("import of a stage 1 export answered 422", refused.stdout)

    def test_dispatch_carries_this_and_earlier_specs_only(self):
        spec = self.tmp / "challenges/t/spec"
        spec.mkdir()
        for n in (1, 2, 3):
            (spec / f"stage-{n}.md").write_text(f"SPEC {n}\n")

        def job(n):
            return subprocess.run(["sh", str(ROOT / "band/dispatch.sh"), str(n)], check=True, capture_output=True, text=True,
                                  env=dict(os.environ, DF_KIT=str(self.tmp), DF_TRACK="t")).stdout
        self.assertNotIn("SPEC 2", job(1))
        self.assertNotIn("Start from:", job(1))
        self.assertIn("SPEC 1", job(2))
        self.assertNotIn("SPEC 3", job(2))
        sys.path.insert(0, str(ROOT / "band"))
        import route
        first = route.with_job_check("", [{"message_type": "text", "sender_id": "u", "content": job(2)}], {"planner": "p"})
        self.assertIn("Startup only: if the new folder does not exist yet, run `cp -R stage-1 stage-2` once, then build",
                      first)
        self.assertTrue(first.rstrip().endswith("Check: `sh offline.sh stage-2 60 --ready 8080 /health`"), first[-200:])

    def test_a_track_without_a_simulator_is_left_alone(self):
        self.assertEqual(self.play(3).returncode, 0)


if __name__ == "__main__":
    unittest.main()
