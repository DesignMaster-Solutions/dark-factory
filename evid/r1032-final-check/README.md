# R1032: final item carries the job's own check

Change: `band/route.py` refuses to close a job whose `Check:` command never reached Builder in a Planner handoff;
it sends Builder "Final item: the job's own check, unchanged. Check: `<cmd>`" instead. Unit test in `route.py test`,
seen red with the rule disabled.

Live room c7494dd6: did NOT exercise the rule. Builder wrote app.py and a Dockerfile (HEALTHCHECK uses curl,
which python:3.12-slim lacks, so the container never turns healthy), ran `sh offline.sh . 60` (BLOCKED), then ran
`docker run` in the foreground, which never returns; OpenCode timed out the turn and the room never reached
"Job closed". final_gate.txt: `BLOCKED: not healthy after 30s (running starting)`.

Next: Builder mandate must forbid foreground `docker run` (use `-d`, or just run offline.sh) and tell it the
slim image has no curl (healthcheck in python). One room only; no pass rate claimed.
