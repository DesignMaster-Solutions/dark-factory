# Exposure run 6, 16 Dec 2026

Room `de0dece5` ([timeline](room.txt), UTC, tool events removed), fresh standalone repository with the event scaffold committed under `stage-1/`, the Exposure dispatch and a 4 h limit. Kick-off at 04:31 local time (UTC-3). The room ended at 05:21 with `Job blocked. No Checker verdict after two requests`, 50 minutes in. The [runner's check](final_gate.txt) on `c0f567b` claimed no stage: 5 of 8 tests passed ([result](result.txt)). The failures are `POST /tokens` answering 404, a plan that left a slot unused while an upgrade would close `A2`, and the stage claim.

## What happened

1. The startup item passed, and the Planner handed off the final item at 07:34 UTC.
2. The Checker replied twice without a verdict, at 07:56 and 07:57. The Planner asked for one after each.
3. From 08:01 to 08:20 the Checker blocked every revision the Builder handed over (`5c2bf84`, `605ddb0`, `c0f567b`), each time with the measured failure. Builder turns again ended at the denial limit after it tried the integration check itself.
4. At 08:21 the Checker gave one more reply with no verdict, and the Planner ended the job with 2 h 10 min of the limit left.

Run 5's fix counts verdict requests only since the Checker's last `BLOCKED`. The merged timeline shows those `BLOCKED` verdicts, and a replay of it gives the right answer (ask again). The Planner never saw them. BAND gives each key only the posts it sent or was named in, and the `BLOCKED` verdicts name the Builder. In the Planner's own view, the two requests from 07:56 and 07:57 were followed directly by the unclear reply at 08:21.

Usage, from the `Token usage` events in the room: Planner 32,395 in / 555 out (7 turns), Builder 627,573 / 134,095 (20), Checker 1,371,460 / 14,831 (22).

## The change

Whenever the Planner reads the room to decide on closing, it merges its own view with the Checker's, deduplicated by message id and ordered by time. The Checker's view comes from the Checker key and is read-only. The seat process does that reading, not the model. Regression: `test_planner_reads_the_checker_view_before_counting_verdict_requests` in [test_closing_report.py](../../band/test_closing_report.py). It builds both views from one room and was seen failing before the change.

The Builder still keeps trying to run the integration check itself. That is unchanged.

**Not ready for submission.** Next: Exposure run 7 with a new room, repository and memory.
