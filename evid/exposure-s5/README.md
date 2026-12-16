# Exposure run 5, 15–16 Dec 2026

Room `e91bcc42` ([timeline](room.txt), UTC, tool events removed), fresh standalone repository with the event scaffold committed under `stage-1/`, the Exposure dispatch and a 4 h limit. Kick-off at 23:36 local time (UTC-3). The room ended at 00:11 with `Job blocked. No Checker verdict after two requests`, 35 minutes in. The [runner's check](final_gate.txt) on `ad9c320` claimed no stage: 1 of 8 tests passed ([result](result.txt)). Most failures are 404 on `/deployments/d1/...` and 422 on `POST /tokens`.

## What happened

1. The startup item passed on `d5a570a` at 23:42, and the Planner handed off the final item.
2. Builder committed 7 more revisions. In almost every turn it tried `sh check.sh 1` itself (40 attempts, 42 denied commands in all), hit the denial limit, and the turn went to review. The Checker blocked each revision with the measured failure, now with the full assertion message.
3. The Checker gave three replies with no verdict: at 23:52, at 00:10 and at 00:11. The Planner asked for a verdict after the first two. Four `BLOCKED` verdicts sat between those two requests, but the request budget counted every Planner request back to the last handoff to the Builder. For the final item that is the whole job. So the third unclear reply ended the job with 3 h 25 min of the limit left.
4. The slow room read from run 4 recurred once at 23:56 ([dump-fails.txt](dump-fails.txt)); the runner retried and carried on.

Usage, from the `Token usage` events in the room: Planner 31,673 in / 399 out (7 turns), Builder 669,152 / 43,452 (11), Checker 1,038,988 / 89,084 (13).

## The change

A Checker `BLOCKED` answers the verdict requests before it, so only requests since the last `BLOCKED` count toward the two-request limit. A bare `PASSED` does not reset the count, because it may still lack the gate output. Regression: `test_verdict_requests_count_only_since_the_last_verdict` in [test_closing_report.py](../../band/test_closing_report.py), seen failing before the change.

Not changed: the Builder may not run the integration check. It keeps asking, and each turn ends at the denial limit. The Checker's independent run remains the only measured verdict.

**Not ready for submission.** Next: Exposure run 6 with a new room, repository and memory.
