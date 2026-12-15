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
| 17:30-18:03 | Checker posts six timeout notices. Planner requests a verdict five times. |
| 18:03:29 | Planner suggests a diagnosis and asks the person for permission to write. No further seat messages appear before the four-hour cutoff. |

Factory defects to fix before the next fresh run:
1. A BLOCKED verdict never reached Builder as a fix request, so the failing startup log was never acted on.
2. Checker turns time out (300 s) while the model loops, not because the harness is slow (1-2 min).
3. Builder runs git outside the workspace; the job/repo root must be the only git target. **Fixed R1160:** `rehearse.sh` refuses a DF_WS that is not its own repo or that sits beside another repo (toy-result/ drew the Builder to band-work/); the seat note says git runs only in its directory.
4. Planner asked the person for permission mid-run. [Adapter fix and local replay](#planner-autonomy-test) below. Live validation remains open.
5. A 3B-active model wrote a 54 KB single file that does not start: items must be smaller than "stage 1". The [startup replay](../r1162-startup/README.md) identified the 401 and tests a separate readiness assignment.

Fixed after the run (R1159, 14 Dec): defects 1 and 2 had a common cause in our routing glue, not only in the model.
`route.py` read the room context once (`page=1, page_size=100`). BAND serves that context oldest first, so in this
room (1,300+ events) the Planner's close logic never saw the Checker's latest post or the VERDICT_ASKs already sent:
the "ask at most twice" cap never fired (five requests for six timeouts) and no verdict could be routed. `whole_room()` now reads
every page. A self-check serves a finished room in pages of two and fails without pagination.

## Planner autonomy test

The [stage rules](https://github.com/band-ai/starfield-buildathon-2026/blob/main/docs/participant-guide.md#build-and-check-each-stage)
require the team to make its own decisions after dispatch. In the [practice transcript](room.txt#L3579-L3588),
the last Checker timeout at 18:03:14 UTC led to a direct tool call 15 seconds later. Planner asked the
dispatcher for write access. The plain text router never saw that call. The proposed diagnosis was unverified.

I restricted Planner to the dispatched text and the room history. The adapter delivers its replies.
On a missing verdict it asks Checker up to twice per item. After that it reports the blocker and ends
the rehearsal with a failing exit code, even if the separate final checks pass.

Run these checks from the factory root with OpenCode 1.18.30 and the pinned BAND SDK 6.0.1.

```sh
uv run --project band python band/probe_planner.py
uv run --project band python -m unittest discover -s band
uv run --project band python band/route.py
python3 band/scope.py test
```

The probe starts a local OpenCode server with an inert MCP tool and a local provider that records
the tool names offered for each prompt. It isolates the adapter rules from the separate seat server settings.
I ran the same probe against the adapter at `5570bd5` and the patched adapter.

| Tools offered in this fixture | Before | After |
| --- | ---: | ---: |
| Planner | 12 | 0 |
| Builder | 12 | 12 |
| Checker | 12 | 12 |

The 24 tests passed. The [routing tests](../../band/test_closing_report.py) replay the actual request
as text after the recorded timeout with zero, one, two and five prior requests. The first two cases go
to Checker. The last two produce only a blocked report. A separate test exhausts the Planner retries
without a handoff. The [runner test](../../band/test_rehearse.py) observes one room read and exit 1
on a terminal blocker. Both routing and scope self-checks passed.

This checks tool visibility and message delivery locally. It does not establish a live stage pass,
a working service, or a change in score. The next practice run must exercise smaller work items.
