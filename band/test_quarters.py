"""The stage gate plays whole quarters: a broken rule, a lost restart or a weak plan blocks, a good service passes."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORLD = '''
import os, time
class WorldError(Exception): pass
def make_quarter(seed): return {"seed": seed, "days": [0] * 40}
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
    def send(self, path, token, body, *expected): pass
    def step(self):
        if self.mine and os.environ.get("HANG"): time.sleep(30)
        if self.mine and os.environ.get("SLOW"): time.sleep(0.02 * self.day)
        if self.mine and os.environ.get("CRASH") == str(self.day):
            raise WorldError("POST /plans {'day': 1} answered 500: {'error': 'internal_error'}")
        if self.mine and self.day == 0:
            self.send("/advisories", "t", {"advisory_id": "A1", "day": 0}, 201)
            self.send("/advisories", "t", {"advisory_id": "A10", "day": 0}, 201)
        if self.mine and self.day in (1, 3):
            runs = [{"package": "p", "version": f"1.{self.day}.0"}, {"package": "other", "version": "9.9.9"}]
            self.send("/deployments/d1/scans", "t", {"day": self.day, "packages": runs}, 200)
            self.send("/deployments/d2/scans", "t", {"day": self.day, "packages": runs}, 200)
        if self.mine and os.environ.get("REFUSE") == str(self.day):
            self.send("/tokens", "ops", {"role": "scanner", "token": "s-2", "day": self.day}, 200)
            self.send("/deployments/d3/scans", "s-2", {"day": self.day, "packages": [{"package": "p"}]}, 200)
            raise WorldError("POST /deployments/d3/scans {'packages': [{'package': 'p'}]} answered 401")
        if self.mine and os.environ.get("BREAK") == str(self.day):
            row = {"deployment_id": "d1", "advisory_id": "A1", "package": "p"}
            raise WorldError(f"day 5: exposures differ; listed but not open [{ {**row, 'opened_day': 3} }]; "
                             f"open but not listed [{ {**row, 'opened_day': 1} }]")
        self.day += 1
    def play(self): self.result.loss = 200; return self.result
def audit(world): world.result.loss = int(os.environ.get("LOSS", "100"))
'''
DRIVER = '''
import os
def build_image(path): assert (path / "Dockerfile").is_file(); return path.name
def start_service(image): print("started", image, flush=True); return image, "http://x", None
def wait_healthy(url, container): pass
def logs(name, tail): return os.environ["LOGS"]
def stop(name): open(os.environ["STOPPED"], "a").write(name + "\\n")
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

    def environ(self, **env):
        return dict(os.environ, PATH=f"{self.tmp / 'bin'}:{os.environ['PATH']}", STOPPED=str(self.tmp / "stopped"), **env)

    def play(self, stage=1, track="t", **env):
        return subprocess.run([sys.executable, str(ROOT / "gate/quarters.py"), str(self.tmp), track, str(stage),
                               str(self.tmp / "repo")], capture_output=True, text=True, timeout=20,
                              env=self.environ(**env))

    def test_good_service_passes_after_a_restart(self):
        result = self.play()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        # one quarter restarts at once, so a service that keeps nothing on disk shows it in its first check
        self.assertEqual(sorted(re.findall(r"replayed on day (\d+)", result.stdout)), ["1", "20", "35"])
        self.assertEqual(sorted((self.tmp / "bin/docker.log").read_text().split("\n")[:-1]),
                         ["docker kill"] * 3 + ["docker start"] * 3)
        self.assertEqual(len((self.tmp / "stopped").read_text().splitlines()), 3)
        self.assertIn("Loss: 50.0%", result.stdout)

    def test_broken_rule_blocks_with_the_reason_and_the_other_quarters_still_run(self):
        result = self.play(BREAK="5")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout.count("BROKEN: WorldError: day 5: exposures differ"), 3)

    def test_broken_rule_comes_with_what_the_service_was_told_about_that_row(self):
        # Exposure run 11: two differing dates alone, and the Builder flipped between day and day - 1 for two hours.
        out = self.play(BREAK="5", DF_SEEDS="1").stdout
        told = out[out.index("What the service was told about A1, d1"):].splitlines()
        self.assertIn("(the service was killed and started again on day 1)", told[2])
        self.assertEqual([line.strip() for line in told[1:] if "POST" in line], [
            'POST /advisories {"advisory_id": "A1", "day": 0}',
            'POST /deployments/d1/scans {"day": 1, "packages": [{"package": "p", "version": "1.1.0"}]}',
            'POST /deployments/d1/scans {"day": 3, "packages": [{"package": "p", "version": "1.3.0"}]}'])
        self.assertNotIn("A10", out)
        self.assertIn("'opened_day': 3", out)
        self.assertIn("'opened_day': 1", out)

    def test_refused_caller_comes_with_its_token_and_the_restart(self):
        out = self.play(REFUSE="25", DF_SEEDS="1 2").stdout
        told = out[out.index("What the service was told", out.index("QUARTER 2 BROKEN")):].splitlines()
        self.assertEqual([line.strip() for line in told[1:]], [
            "(the service was killed and started again on day 20)",
            'POST /tokens {"role": "scanner", "token": "s-2", "day": 25}',
            'POST /deployments/d3/scans {"day": 25, "packages": [{"package": "p"}]}'])

    def test_server_error_comes_with_the_traceback_the_service_printed(self):
        # Exposure run 12: "answered 500" alone, and the Builder looked for one TypeError for over two hours.
        logs = "old noise\nTraceback (most recent call last):\n  File \"app.py\", line 7, in plan\nTypeError: no key\nafter"
        out = self.play(CRASH="3", DF_SEEDS="1", LOGS=logs).stdout
        self.assertIn("answered 500", out)
        self.assertIn('  File "app.py", line 7, in plan', out)
        self.assertIn("TypeError: no key", out)
        self.assertNotIn("old noise", out)
        self.assertIn("only line", self.play(CRASH="3", DF_SEEDS="1", LOGS="only line").stdout)
        self.assertNotIn("old noise", self.play(BREAK="5", DF_SEEDS="1", LOGS=logs).stdout)

    def test_service_that_slows_down_is_stopped_and_told_where_the_time_went(self):
        # Run 12 again: its next version rewrote all it knew on every request, and the check died without a word.
        result = self.play(SLOW="1", DF_SEEDS="1", DF_QUARTER_SECONDS="4")
        self.assertEqual(result.returncode, 1)
        self.assertRegex(result.stdout, r"QUARTER 1 BROKEN: too slow: stopped on day \d+ of 40 after \d+ s, with every rule kept")
        first, last = map(float, re.search(r"first 10 days took ([\d.]+) s and the last 10 ([\d.]+) s", result.stdout).groups())
        self.assertGreater(last, first)

    def test_quarters_play_side_by_side_and_a_killed_check_leaves_no_container(self):
        # Run 11: OpenCode ended 11 of 21 checks at 120 s and 104 service containers stayed behind.
        began = subprocess.Popen([sys.executable, str(ROOT / "gate/quarters.py"), str(self.tmp), "t", "1",
                                  str(self.tmp / "repo")], stdout=subprocess.PIPE, text=True, env=self.environ(HANG="1"))
        self.addCleanup(began.stdout.close)
        stuck = threading.Timer(15, began.kill)
        stuck.start()
        self.addCleanup(stuck.cancel)
        self.assertEqual([began.stdout.readline() for _ in range(3)], ["started stage-1\n"] * 3)
        began.terminate()
        self.assertEqual(began.wait(timeout=5), 143)
        self.assertEqual(len((self.tmp / "stopped").read_text().splitlines()), 3)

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

    def test_detached_processes_say_that_they_are_meant_to_outlive_their_parent(self):
        # Exposure run 12: this machine ends an orphan of a project after 4 h unless its command says --daemon. It took
        # the runner and then the room's own end, so no later stage could open and no result was written.
        for script, name in (("new_run.sh", "new_run.sh"), ("seats.sh", "seat.py")):
            lines = [line for line in (ROOT / "band" / script).read_text().splitlines() if "nohup" in line and name in line]
            self.assertEqual(len(lines), 1, script)
            self.assertIn(" --daemon ", lines[0])

    def test_final_gate_gives_quarters_more_time_than_a_seat_has(self):
        # Exposure run 16: the Checker's check passed a commit in 7 minutes; an hour later, on a busier machine,
        # the final gate stopped the same quarters at 450 s. That limit only exists to fit a seat's 600 s command.
        final = re.search(r'DF_FINAL="([^"]*)"', (ROOT / "band/new_run.sh").read_text()).group(1)
        seconds = int(re.search(r"DF_QUARTER_SECONDS=(\d+)", final).group(1))
        cap = int(re.search(r"timeout (\d+) zsh -c \"\$DF_FINAL\"", (ROOT / "band/rehearse.sh").read_text()).group(1))
        self.assertGreaterEqual(seconds, 2 * 450)
        self.assertGreater(cap, seconds + 300)

    def test_a_track_without_a_simulator_is_left_alone(self):
        self.assertEqual(self.play(3).returncode, 0)


if __name__ == "__main__":
    unittest.main()
