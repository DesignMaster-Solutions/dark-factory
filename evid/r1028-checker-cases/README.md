# R1028 live rooms, 6-7 Dec 2026 21:17-21:24 BRT: the Checker checks the job's cases, and only PASSED closes a job

Open from R1027: the room closed with a test file that had no case 7, and the Checker passed it.

- fix 1: `mandates/checker.md` steps 2-3: run the exact command the item states, then open the test file it runs and
  find each case the check names; a named case no test exercises is BLOCKED.
- this folder (room 9241a2b4, fix 1 only): case 7 is in the tests, but the Checker ran nothing. The Planner named both
  seats, the Checker echoed the Builder ("Tests passed: 2 passed") and `route.closing_report` took that as a verdict
  and closed the job.
- fix 2: `band/route.py` `verdict()`: a job closes only on a Checker reply that starts with PASSED, and the report
  lists only replies that start with PASSED or BLOCKED. `route.py test` failed on the 9241a2b4 message before the
  change (AssertionError) and prints `route ok` after.
- `../r1028-checker-cases2/` (room 858e5a37, both fixes): Planner > Builder > Checker one item per turn, the Checker
  read test_mathx.py and ran `python3 -m pytest -q`; cases 0, 1, -2 and 7 are in the file (lines 4-7, 10-13);
  "Job closed" in 94 s, final `pytest -q`: 2 passed.
  Still open: the Planner wrote its own per-item checks ("file exists") instead of copying the job's check; the
  Checker posted one confused BLOCKED on item 4 and then PASSED; a PASSED that does not start the reply is left out of
  the report (3 lines for 4 items). One run each, so no rate is claimed.
