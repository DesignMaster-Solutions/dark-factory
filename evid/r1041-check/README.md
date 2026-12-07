# R1041b: the job's check is appended to a Planner handoff that lacks it (07/12/2026)

Before (r1041-rate room 1): the handoff "1. Create Dockerfile ... port 8000" had no check; Builder served `{"status": "ok"}`,
the trusted gate BLOCKED both URLs and the room never closed. route.py test written from that handoff failed first
(NameError: with_job_check), then passed with the fix (route/scope/gate tests green, commit c1b15f9).

After (room in meta.txt, same /add job): the handoff reached Builder with `Check: sh offline.sh . 30 ".../add?a=2&b=3" 5`
appended (room.txt line 10), Job closed in 107 room lines, 0 declined calls, trusted gate PASSED on /add (body 5), no tamper.

Still wrong: /health answered `OK`, the job said `ok`. The job's only check covers /add, so nothing in the room tested /health.
One room only; no pass rate claimed. Next: a job sentence with a body the check does not cover must become its own check.
