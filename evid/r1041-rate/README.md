# R1041: pass rate of the /add job, code at 606afaa (07/12/2026)

Three rooms in a row, same job as r1040-query, no code change between them. Honest count:

| room | Job closed | trusted gate /add (body 5) | trusted gate /health (body ok) | why it failed |
|---|---|---|---|---|
| 1 c1996ffe | no | BLOCKED (body `{"status": "ok"}`) | BLOCKED | Planner handoff "1. Create Dockerfile ... port 8000" carried no check, so Builder built a generic service; Planner then re-read app.py until its turn timed out |
| 2 50922624 | no | PASSED | PASSED | product right; Checker turn timed out (5 min) with no verdict, so the close never ran |
| 3 69853398 | no | BLOCKED (no Dockerfile) | BLOCKED | Planner tried `write`/`shell` (tools it lacks) and ended silent; no nudge reached the room |

Rate: 0/3 rooms closed, 1/3 products pass the trusted gate. The single r1040 close was not representative.
Fix for room 1 in this round (route appends the job's check to a Planner handoff that lacks it): see ../r1041-check.
Rooms 2 and 3 are separate failures, still open.
