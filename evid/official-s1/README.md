# First official-style run: Exposure stage 1 (14 Dec 2026, kick-off)

Fresh room `6e35370e`, fresh result repository, three seats (OpenCode + `poolside/laguna-xs-2.1`).
Dispatched at 14:00 SP by `band/rehearse.sh` with `DF_JOB` = task line + the full `stage-1.md` + check
(`job-stage-1.txt`); check = `sh check.sh 1` (the event harness, isolated mode) prints `claimed stage: 1`.
No human message after the dispatch. Room timeout 4 h.

Result: **failed, not a submission candidate.** `closed_rc=1`; final official check (`final-check/`):
`service did not become healthy ... within 60s`, `claimed stage: none`. No git commit was made.

What happened (from `room.txt`, timestamps UTC):

| time | event |
|---|---|
| 17:00-17:05 | Planner reads the repo and hands item 1 to Builder |
| 17:05-17:13 | Builder writes `stage-1/` (Dockerfile, RUN.md, 54 KB app.py, copied in `product/`); turn hits the 300 s limit |
| 17:10-18:00 | Checker runs the harness 6 times (1-2 min each): no Dockerfile yet, then service never healthy |
| 17:20 | Builder loops on `git add` in the parent folder (outside the workspace, denied 10+ times); never commits |
| after 17:13 | `app.py` never changes again |
| 17:30-21:03 | Checker turns time out with no verdict; Planner re-asks; 3 h with no product change |
| 21:03 | Planner names a NameError in app.py and @mentions the person instead of Builder |

Factory defects to fix before the next fresh run:
1. A BLOCKED verdict never reached Builder as a fix request, so the failing startup log was never acted on.
2. Checker turns time out (300 s) while the model loops, not because the harness is slow (1-2 min).
3. Builder runs git outside the workspace; the job/repo root must be the only git target. **Fixed R1160:** `rehearse.sh` refuses a DF_WS that is not its own repo or that sits beside another repo (toy-result/ drew the Builder to band-work/); the seat note says git runs only in its directory.
4. Planner diagnosed the bug itself and addressed the person mid-run (autonomy rule).
5. A 3B-active model wrote a 54 KB single file that does not start: items must be smaller than "stage 1".

Fixed after the run (R1159, 14 Dec): defects 1 and 2 had a common cause in our routing glue, not only in the model.
`route.py` read the room context once (`page=1, page_size=100`). BAND serves that context oldest first, so in this
room (1,300+ events) the Planner's close logic never saw the Checker's latest post or the VERDICT_ASKs already sent:
the "ask at most twice" cap never fired (6 asks went out) and no verdict could be routed. `whole_room()` now reads
every page; the self-check serves a finished room in pages of 2 and fails without it (seen red, then `route ok`).
