# R1036: a PASSED item handed again is the end of the plan

Live room fa68f716 (same job, verdict fix 1095ba4 in): the product in product/ passes the repo gate with the probe
(final_gate.txt: `GET http://127.0.0.1:8000/health = 200, body ok`), offline.sh untouched. The room never closed:
the Planner handed Builder the same item ("Create app.py ... port 8000") 95 times, Builder answered "already exists",
the Checker said PASSED 96 times. The handoff named Builder, so the closing path (final item, then "Job closed")
never ran.

Change: `repeats_passed()` spots a Planner handoff equal to an earlier one that a Checker PASSED followed; that turn
goes to `closing_report` instead (the job's own check as the final item, then the close). Tests: unit cases plus the
fallback path with the room's text, seen red (NameError; then AssertionError with the rule switched off), "route ok".
Not yet exercised live. One room; no pass rate claimed.
