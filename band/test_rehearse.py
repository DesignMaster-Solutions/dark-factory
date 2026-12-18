"""Run the real shell entry point with isolated BAND and Docker substitutes."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


RUNNER = Path(__file__).with_name("rehearse.sh")


class RehearseTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="dark-factory-rehearse-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        for name in ("band", "gate", "bin"):
            (self.root / name).mkdir()
        shutil.copyfile(RUNNER, self.root / "band/rehearse.sh")
        self.write_script("band/seats.sh", 'printf "%s\\n" "$DOCKER_HOST" > "$FIXTURE/seats-docker-host"\n: > "$2/pids"\n')
        self.write_script("bin/docker", '''printf '%s|%s\\n' "${DOCKER_HOST:-}" "$*" >> "$FIXTURE/docker-calls.txt"
case "$1" in
  port) printf '127.0.0.1:41234\\n' ;;
  info) [ "$FIXTURE_DIND_DOWN" = 1 ] && exit 1 ;;
esac
exit 0
''')
        self.write_script("bin/sleep", "exit 0\n")
        self.write_script("bin/timeout", 'shift\nexec "$@"\n')
        self.write_script("bin/mktemp", 'mkdir "$FIXTURE/workspace"\nprintf "%s\\n" "$FIXTURE/workspace"\n')
        self.write_script("bin/uv", '''printf '%s\\n' "$*" >> "$FIXTURE/uv-calls.txt"
case "$3" in
  new_room.py) printf 'room fixture-room\\n' ;;
  live.py)
    case "$4" in
      dump)
        echo x >> "$FIXTURE/dumps"
        [ "$(wc -l < "$FIXTURE/dumps")" -le "${FIXTURE_DUMP_FAIL:-0}" ] && exit 124
        [ "$FIXTURE_CLOSED" = 1 ] && printf '%s\\n' "${FIXTURE_CLOSURE:-Job closed}" ;;
      kickoff) printf 'ok\\n' ;;
      leave) printf '%s\\n' "${FIXTURE_LEAVE:-ok}" ;;
      *) exit 99 ;;
    esac ;;
  *) exit 99 ;;
esac
exit 0
''')
        self.write_script("gate/offline.sh", '''printf '%s %s\\n' "$3" "$4" >> "$FIXTURE/gate-calls.txt"
printf '%s\\n' "$DOCKER_HOST" >> "$FIXTURE/gate-docker-host"
case "$3" in
  */add*)
    if [ "$FIXTURE_GATE_FAIL" = 1 ]; then
      printf 'BLOCKED add fixture\\n'
      exit 7
    fi ;;
esac
printf 'PASSED fixture\\n'
''')
        self.output = self.root / "fresh output"
        self.env = dict(os.environ, FIXTURE=str(self.root), FIXTURE_CLOSED="1",
                        FIXTURE_GATE_FAIL="0", FIXTURE_DIND_DOWN="0", PATH=f"{self.root / 'bin'}:{os.environ['PATH']}")

    def write_script(self, path, content):
        target = self.root / path
        target.write_text("#!/bin/sh\n" + content)
        target.chmod(0o755)

    def run_rehearsal(self, maximum=2):
        return subprocess.run(
            ["zsh", str(self.root / "band/rehearse.sh"), str(self.output), str(maximum)],
            env=self.env, capture_output=True, text=True, timeout=10,
        )

    def assert_cleaned_up(self, code):
        self.assertIn("live.py leave fixture-room", (self.root / "uv-calls.txt").read_text())
        self.assertTrue((self.output / "meta.txt").read_text().endswith(f": fim rc={code}\n"))

    def assert_both_gates_ran(self):
        self.assertEqual((self.root / "gate-calls.txt").read_text().splitlines(), [
            "http://127.0.0.1:8000/add?a=2&b=3 5",
            "http://127.0.0.1:8000/health ok",
        ])

    def practice_repo(self):
        repo = self.root / "isolated result"
        self.git_repo(repo)
        (repo / "stage-1").mkdir()
        (repo / "stage-1/app.py").write_text("# initial\n")
        subprocess.run(["git", "-C", str(repo), "add", "stage-1"], check=True)
        self.commit(repo)
        shutil.copyfile(RUNNER.parent.parent / "gate/check.sh", repo / "check.sh")
        (self.root / ".venv/bin").mkdir(parents=True)
        return repo

    def commit(self, repo):
        subprocess.run(["git", "-C", str(repo), "-c", "user.name=Fixture", "-c", "user.email=ci@example.test",
                        "commit", "-qm", "fixture"], check=True)

    def test_stage_gate_requires_a_stable_committed_product(self):
        repo = self.practice_repo()
        self.write_script(".venv/bin/python", """
echo "called" >> "$FIXTURE/calls"
echo "claimed stage: 1"
if [ "$CHANGE" = edit ]; then echo changed >> "$PRODUCT/stage-1/app.py"; fi
if [ "$CHANGE" = commit ]; then
  git -C "$PRODUCT" -c user.name=Fixture -c user.email=ci@example.test commit --allow-empty -qm changed
fi
""")

        def check(change=""):
            return subprocess.run(["sh", str(repo / "check.sh"), "1"], cwd=self.root,
                                  env=dict(os.environ, FIXTURE=str(self.root), PRODUCT=str(repo),
                                           CHANGE=change, DF_TRACK="toy", DF_KIT=str(self.root)),
                                  capture_output=True, text=True, timeout=5)

        def blocked(result):
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Check exit: 1", result.stdout)
            self.assertNotIn("Check exit: 0", result.stdout)

        new = repo / "stage-1/RUN.md"
        new.write_text("Run the service\n")
        blocked(check())
        subprocess.run(["git", "-C", str(repo), "add", "stage-1"], check=True)
        blocked(check())
        self.assertFalse((self.root / "calls").exists())
        self.commit(repo)
        revision = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
        clean = check()
        self.assertEqual(clean.returncode, 0, clean.stdout)
        self.assertIn(revision, clean.stdout)
        (repo / ".git/info/exclude").write_text("local.cache\n")
        ignored = repo / "stage-1/local.cache"
        ignored.write_text("build input outside version control")
        blocked(check())
        ignored.unlink()
        blocked(check("commit"))
        blocked(check("edit"))
        blocked(check())
        self.assertEqual((self.root / "calls").read_text().splitlines(), ["called"] * 3)

    def test_stage_gate_plays_quarters_and_keeps_earlier_stages_final(self):
        # Exposure run 10 (9a40491f): claimed stage 1 on the sample and broke a rule on day 1 to 3 of every quarter.
        repo = self.practice_repo()
        self.write_script(".venv/bin/python", """
case $1 in -m) echo "claimed stage: 2";; *) echo "QUARTER 1 $QUARTER"; [ "$QUARTER" = fine ];; esac
""")
        (self.root / "challenges/toy/test").mkdir(parents=True)
        (self.root / "challenges/toy/test/world_2.py").write_text("")
        base = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()

        def check(quarter):
            return subprocess.run(["sh", str(repo / "check.sh"), "2"], cwd=self.root, capture_output=True, text=True,
                                  timeout=5, env=dict(os.environ, DF_TRACK="toy", DF_KIT=str(self.root),
                                                      DF_QUARTERS="quarters.py", DF_BASE=base, QUARTER=quarter))
        good, bad = check("fine"), check("BROKEN")
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        self.assertTrue(good.stdout.endswith("QUARTER 1 fine\nCheck exit: 0\n"), good.stdout)
        self.assertEqual(bad.returncode, 1)
        self.assertTrue(bad.stdout.endswith("QUARTER 1 BROKEN\nCheck exit: 1\n"), bad.stdout)
        (repo / "stage-1/app.py").write_text("# changed after stage 2 opened\n")
        subprocess.run(["git", "-C", str(repo), "commit", "-qam", "x"], check=True, env=dict(
            os.environ, GIT_AUTHOR_NAME="F", GIT_AUTHOR_EMAIL="f@example.test", GIT_COMMITTER_NAME="F",
            GIT_COMMITTER_EMAIL="f@example.test"))
        late = check("fine")
        self.assertEqual(late.returncode, 1)
        self.assertIn("stage-1/ changed after this stage opened", late.stdout)

    def test_stage_gate_relays_the_full_assertion_message(self):
        # Exposure run 3, room 7f6b6c9e: the summary cut the 422 body at "me..." and the Builder gave up,
        # saying it could not debug without the failure. The pytest E line carries the whole message.
        repo = self.practice_repo()
        self.write_script(".venv/bin/python", """
while [ "$1" != --out ]; do shift; done
mkdir -p "$2"
cat > "$2/stage-1.log" <<'LOG'
>       answer(post(fleet.ops, "/tokens", {"token": "t-2", "day": 0}),
>       assert resp.status_code == expected, \\
E       AssertionError: expected 200, got 422. POST /tokens -> 422 '{"error": {"code": "validation_failed", "message": "token missing"}}'
FAILED challenges/x/test_sample.py::test_token - AssertionError: expected 200, got 422. POST /tokens -> 422 '{"error": {"me...
1 failed, 3 passed in 1.00s
LOG
echo "claimed stage: none"
exit 1
""")
        result = subprocess.run(["sh", str(repo / "check.sh"), "1"], cwd=self.root,
                                env=dict(os.environ, DF_TRACK="toy", DF_KIT=str(self.root)),
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn('"message": "token missing"', result.stdout)
        # Run 11: the refusal without the request cost the Builder four guesses at the body.
        self.assertIn('Request: answer(post(fleet.ops, "/tokens", {"token": "t-2", "day": 0}),', result.stdout)
        self.assertNotIn("resp.status_code", result.stdout)
        self.assertTrue(result.stdout.endswith("Check exit: 1\n"), result.stdout)

    def test_stage_gate_says_which_case_of_a_repeated_check_failed(self):
        # Exposure run 13, stage 2: one of four ecosystems failed and the room saw only the assertion.
        # The Builder fixed another ecosystem for eight hours.
        repo = self.practice_repo()
        self.write_script(".venv/bin/python", """
while [ "$1" != --out ]; do shift; done
mkdir -p "$2"
cat > "$2/stage-1.log" <<'LOG'
fleet = namespace(body={'teams': [{'team_id': 't1', 'token': 'team-token-t1'}]}, ops=<Api object>)
post = <function post.<locals>._post at 0x1>, ecosystem = 'crane', older = '1.0~rc1-1', newer = '1.0-1'
>       assert [e["deployment_id"] for e in listed] == ["d1"]
resp = <Response [501 Not Implemented]>, expected = 201
E       AssertionError: assert [] == ['d1']
FAILED challenges/x/test_sample.py::test_versions[crane-1.0~rc1-1-1.0-1] - AssertionError: assert [] == ['d1']
1 failed, 11 passed in 1.00s
LOG
echo "claimed stage: none"
exit 1
""")
        result = subprocess.run(["sh", str(repo / "check.sh"), "1"], cwd=self.root,
                                env=dict(os.environ, DF_TRACK="toy", DF_KIT=str(self.root)),
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("Case: ecosystem = 'crane', older = '1.0~rc1-1', newer = '1.0-1'\n", result.stdout)
        self.assertNotIn("team-token", result.stdout)
        self.assertNotIn("Case: expected", result.stdout)  # a helper's arguments, not the case

    def test_stage_gate_names_the_call_that_timed_out(self):
        # Exposure run 17, stage 1: the reset hung and the room saw only "httpx.ReadTimeout".
        # The Builder tuned serialization for four hours.
        repo = self.practice_repo()
        self.write_script(".venv/bin/python", """
while [ "$1" != --out ]; do shift; done
mkdir -p "$2"
cat > "$2/stage-1.log" <<'LOG'
>       refused = reset(body, raw=True)
challenges/x/conftest.py:67:
/kit/harness/plugin.py:179: in _reset
    ???
/usr/local/lib/python3.12/site-packages/httpx/_api.py:304: in post
    return request(
challenges/x/world_1.py:441: in __init__
    service.reset(reset)
challenges/x/world_1.py:365: in reset
    resp = self.client.post("/_test/reset", json=body, timeout=10)
/usr/local/lib/python3.12/site-packages/httpx/_client.py:1144: in post
    return self.request(
E           httpx.ReadTimeout: timed out
FAILED challenges/x/test_sample.py::test_a_quarter - httpx.ReadTimeout: timed out
ERROR challenges/x/test_sample.py::test_a_scan - httpx.ReadTimeout: timed out
LOG
echo "claimed stage: none"
exit 1
""")
        result = subprocess.run(["sh", str(repo / "check.sh"), "1"], cwd=self.root,
                                env=dict(os.environ, DF_TRACK="toy", DF_KIT=str(self.root)),
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn('Request: resp = self.client.post("/_test/reset", json=body, timeout=10)\n', result.stdout)
        self.assertIn("In: plugin.py:179: in _reset\n", result.stdout)
        self.assertNotIn("site-packages", result.stdout)
        self.assertNotIn("__init__", result.stdout)

    def test_stage_gate_relays_why_the_harness_could_not_start(self):
        # Exposure run 15, stage 2: Docker had no network left and the room saw only "Check exit: 3".
        repo = self.practice_repo()
        self.write_script(".venv/bin/python", """
echo "harness could not complete: could not create network df-run-1: all predefined address pools have been fully subnetted"
echo "claimed stage: none"
exit 3
""")
        result = subprocess.run(["sh", str(repo / "check.sh"), "1"], cwd=self.root,
                                env=dict(os.environ, DF_TRACK="toy", DF_KIT=str(self.root)),
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 3, result.stdout)
        self.assertIn("harness could not complete: could not create network", result.stdout)
        self.assertIn("not a fault in the service", result.stdout)

    def test_readiness_review_checks_the_commit_before_and_after_docker(self):
        repo = self.practice_repo()
        (repo / "stage-1/Dockerfile").write_text("FROM scratch\n")
        (repo / "stage-1/RUN.md").write_text("Run the service\n")
        probe = RUNNER.parent.parent / "gate/offline.sh"
        (self.root / "bin/mktemp").unlink()  # The readiness probe needs a real temporary log.
        self.write_script("bin/docker", """
if [ "$1" = build ]; then
    echo build >> "$FIXTURE/builds"
    if [ "$CHANGE" = edit ]; then echo changed >> stage-1/app.py; fi
    if [ "$CHANGE" = commit ]; then
        git -c user.name=Fixture -c user.email=ci@example.test commit --allow-empty -qm changed
    fi
fi
exit 0
""")

        def check(seat="checker", change=""):
            return subprocess.run(["sh", str(probe), "stage-1", "1", "--ready", "8080", "/health"],
                                  env=dict(self.env, DF_SEAT=seat, DF_JOB="Deliver RUN.md", CHANGE=change),
                                  cwd=repo, capture_output=True, text=True, timeout=5)

        def blocked(result):
            self.assertEqual(result.returncode, 1, result.stdout)
            self.assertIn("BLOCKED:", result.stdout)
            self.assertNotIn("PASSED:", result.stdout)

        blocked(check())
        subprocess.run(["git", "-C", str(repo), "add", "stage-1"], check=True)
        blocked(check())
        self.assertFalse((self.root / "builds").exists())
        self.assertIn("PASSED:", check("builder").stdout)
        self.commit(repo)
        revision = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
        clean = check()
        self.assertEqual(clean.returncode, 0, clean.stdout + clean.stderr)
        self.assertIn(f"Checking revision: {revision}\nPASSED:", clean.stdout)
        blocked(check(change="commit"))
        blocked(check(change="edit"))
        blocked(check())
        self.assertEqual((self.root / "builds").read_text().splitlines(), ["build"] * 4)

    def test_readiness_requires_the_requested_run_instructions_before_building(self):
        repo = self.practice_repo()
        (repo / "stage-1/Dockerfile").write_text("FROM scratch\n")
        probe = RUNNER.parent.parent / "gate/offline.sh"
        for empty in (False, True):
            if empty:
                (repo / "stage-1/RUN.md").touch()
            result = subprocess.run(["/bin/sh", str(probe), "stage-1", "1", "--ready", "8080", "/health"],
                                    env=dict(os.environ, DF_JOB="Deliver RUN.md", PATH="/usr/bin:/bin"),
                                    cwd=repo, capture_output=True, text=True, timeout=5)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("BLOCKED: supply stage-1/RUN.md", result.stdout)

    def test_integration_is_available_only_on_final_assignment_for_staged_seats(self):
        repo = self.practice_repo()
        self.write_script(".venv/bin/python", """
echo called >> "$FIXTURE/calls"
echo "claimed stage: 1"
""")
        scope = self.root / "seat scope"
        for item in (None, "startup", "final", "slice"):
            if item:
                scope.write_text(item)
            result = subprocess.run(["sh", str(repo / "check.sh"), "1"], cwd=self.root,
                                    env=dict(os.environ, FIXTURE=str(self.root), DF_TRACK="toy",
                                             DF_KIT=str(self.root), DF_CHECK_SCOPE=str(scope)),
                                    capture_output=True, text=True, timeout=5)
            if item == "final":
                self.assertEqual(result.returncode, 0)
            else:
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("only for the final item", result.stdout)
        self.assertEqual((self.root / "calls").read_text().splitlines(), ["called"])

    def test_integration_relays_the_http_reason_without_sending_a_seat_after_test_paths(self):
        repo = self.practice_repo()
        self.write_script(".venv/bin/python", """
for target do :; done
mkdir "$target"
cat > "$target/stage-1.log" <<'LOG'
resp = <Response [501 Unsupported method ('{}GET')]>, expected = 200
FAILED challenges/sample/test/test_service.py::test_state - AssertionError: expected 200, got 501
1 failed, 7 passed
LOG
echo "resp = <Response [403 Later probe]>" > "$target/stage-2.log"
echo "claimed stage: 1 (88% of its suites)"
exit 1
""")
        result = subprocess.run(["sh", str(repo / "check.sh"), "1"], cwd=self.root,
                                env=dict(os.environ, DF_TRACK="toy", DF_KIT=str(self.root)),
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 1)
        self.assertIn("501 Unsupported method ('{}GET')", result.stdout)
        self.assertIn("expected 200, got 501", result.stdout)
        self.assertNotIn("test_service.py", result.stdout)
        self.assertNotIn("Later probe", result.stdout)

    def test_check_uses_own_repository_and_keeps_harness_failure(self):
        repo = self.practice_repo()
        check = repo / "check.sh"
        self.write_script(".venv/bin/python", '''
printf '%s\\n' "$@" > "$FIXTURE/args"
for target do :; done
mkdir "$target"
printf '%s\\n' 'FAILED increment: expected 200, got 501' > "$target/stage-1.log"
printf '%s\\n' 'FAILED next-stage probe' > "$target/stage-2.log"
echo "  stage 2: fail (log: $target/stage-2.log)"
echo "report: $target/report.json"
echo "claimed stage: $CLAIM"
exit "$RC"
''')
        for stage, code, expected in [("1", 0, 0), ("none", 0, 1), ("10", 0, 1), ("1", 3, 3)]:
            with self.subTest(claim=stage, code=code):
                result = subprocess.run(["sh", str(check), "1"], cwd=self.root,
                                        env=dict(os.environ, FIXTURE=str(self.root), DF_TRACK="toy",
                                                 DF_KIT=str(self.root), CLAIM=stage, RC=str(code)),
                                        capture_output=True, text=True, timeout=5)
                self.assertEqual(result.returncode, expected, result.stderr)
                self.assertIn(f"Check exit: {expected}", result.stdout)
                if code:
                    self.assertIn("FAILED increment: expected 200, got 501", result.stdout)
                    self.assertIn("Check exit: 3", result.stdout)
                self.assertNotIn("stage 2:", result.stdout)
                self.assertNotIn(str(self.root), result.stdout)
                self.assertNotIn("FAILED next-stage probe", result.stdout)
                args = (self.root / "args").read_text().splitlines()
                self.assertEqual(Path(args[args.index("--repo") + 1]), repo.resolve())
                self.assertEqual(args[args.index("--mode") + 1], "isolated")
        self.assertEqual(len(list((self.root / "checks").glob("*/check.log"))), 4)

    def test_closed_room_and_both_gates_pass(self):
        result = self.run_rehearsal()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.output / "result.txt").read_text().strip(),
                         "closed_rc=0 add_rc=0 health_rc=0 integrity_rc=0")
        self.assert_both_gates_ran()
        self.assert_cleaned_up(0)

    def test_failed_add_gate_still_runs_health_and_returns_failure(self):
        self.env["FIXTURE_GATE_FAIL"] = "1"
        result = self.run_rehearsal()
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("add_rc=7 health_rc=0", (self.output / "result.txt").read_text())
        self.assertIn("BLOCKED add", (self.output / "final_gate.txt").read_text())
        self.assertIn("PASSED", (self.output / "final_health.txt").read_text())
        self.assert_both_gates_ran()
        self.assert_cleaned_up(1)

    def test_planner_can_close_on_first_line_of_message(self):
        self.env["FIXTURE_CLOSURE"] = "09:23:00 [DF Planner] Job closed."
        result = self.run_rehearsal()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_cleaned_up(0)

    def test_terminal_planner_block_stops_after_one_dump_without_claiming_success(self):
        self.env["FIXTURE_CLOSURE"] = "18:03:29 [DF Planner] @[[human-id]] Job blocked. No Checker verdict after two requests."
        result = self.run_rehearsal(maximum=1)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual((self.root / "uv-calls.txt").read_text().count("live.py dump"), 1)
        self.assertIn("closed_rc=1", result.stdout)
        self.assert_both_gates_ran()
        self.assert_cleaned_up(1)

    def test_a_slow_dump_does_not_end_the_room(self):
        # Exposure run 4 (c3674bac): one dump hit its 45 s timeout at 23:27 and set -e ended the run after 11 min.
        self.env["FIXTURE_DUMP_FAIL"] = "2"
        result = self.run_rehearsal(maximum=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.root / "uv-calls.txt").read_text().count("live.py dump"), 3)
        self.assert_cleaned_up(0)

    def test_timeout_without_closure_fails_even_when_gates_pass(self):
        self.env["FIXTURE_CLOSED"] = "0"
        result = self.run_rehearsal(maximum=0)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual((self.output / "result.txt").read_text().strip(),
                         "closed_rc=1 add_rc=0 health_rc=0 integrity_rc=0")
        self.assert_both_gates_ran()
        self.assert_cleaned_up(1)

    def test_existing_evidence_directory_is_never_reused(self):
        self.output.mkdir()
        previous = self.output / "room.txt"
        previous.write_text("Job closed from an older run\n")
        result = self.run_rehearsal()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(previous.read_text(), "Job closed from an older run\n")
        self.assertFalse((self.root / "uv-calls.txt").exists())
        self.assertFalse((self.output / "meta.txt").exists())

    def test_seats_and_gates_use_a_dedicated_daemon_removed_at_the_end(self):
        result = self.run_rehearsal()
        self.assertEqual(result.returncode, 0, result.stderr)
        dedicated = "tcp://127.0.0.1:41234"
        self.assertEqual((self.root / "seats-docker-host").read_text().strip(), dedicated)
        self.assertEqual((self.root / "gate-docker-host").read_text().splitlines(), [dedicated, dedicated])
        calls = (self.root / "docker-calls.txt").read_text().splitlines()
        self.assertTrue(calls[0].startswith("|run -d --privileged --name df-dind-"), calls)
        self.assertTrue(calls[-1].startswith("|rm -fv df-dind-"), calls)  # host daemon, not the dedicated one
        self.assert_cleaned_up(0)

    def test_dedicated_daemon_down_fails_before_any_room(self):
        self.env["FIXTURE_DIND_DOWN"] = "1"
        result = self.run_rehearsal()
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertFalse((self.root / "uv-calls.txt").exists())
        self.assertIn("never answered", (self.output / "dind.txt").read_text())
        self.assertTrue((self.root / "docker-calls.txt").read_text().splitlines()[-1].startswith("|rm -fv df-dind-"))
        self.assertTrue((self.output / "meta.txt").read_text().endswith(": fim rc=1\n"))

    def git_repo(self, path):
        path.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(path)], check=True)

    def test_job_folder_beside_another_repo_fails_before_any_room(self):
        # R1160: run 6e35370e's Builder left result/ for its parent and looped on git add (40+ declined) beside toy-result/
        parent = self.root / "band-work"
        self.git_repo(parent / "result")
        self.git_repo(parent / "toy-result")
        self.env["DF_WS"] = str(parent / "result")
        result = self.run_rehearsal()
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertFalse((self.root / "uv-calls.txt").exists())
        self.assertIn("toy-result", (self.output / "meta.txt").read_text())

    def test_job_folder_that_is_not_its_own_repo_fails_before_any_room(self):
        self.git_repo(self.root / "outer")
        (self.root / "outer/job").mkdir()
        self.env["DF_WS"] = str(self.root / "outer/job")
        result = self.run_rehearsal()
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertFalse((self.root / "uv-calls.txt").exists())
        self.assertIn("own git repository", (self.output / "meta.txt").read_text())

    def test_lone_job_repo_runs(self):
        self.git_repo(self.root / "alone/result")
        self.env["DF_WS"] = str(self.root / "alone/result")
        result = self.run_rehearsal()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_cleaned_up(0)

    def test_leave_error_reported_with_exit_zero_is_not_success(self):

        self.env["FIXTURE_LEAVE"] = "builder not removed: unavailable"
        result = self.run_rehearsal()
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assert_cleaned_up(1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
