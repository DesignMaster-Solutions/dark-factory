# Exposure run 8, 16 Dec 2026

Room `8c6426f7` ([timeline](room.txt), UTC, tool events removed). The run used a fresh standalone repository with the event scaffold committed under `stage-1/`, the Exposure dispatch and a 4 h limit. Kick-off was at 08:06 local time (UTC-3). The room ended at 10:06 with `Job blocked. No Checker verdict after two requests`, 2 hours in. The [runner's check](final_gate.txt) on `1b972c9` claimed no stage: 2 of 8 tests passed ([result](result.txt)).

## What happened

1. The startup item passed. The final item went through about 20 Builder turns over the next 90 minutes. Most of them hit the turn limit or the denial limit. Each one went to review and came back BLOCKED with the measured failure, so the fixes from runs 5 to 7 held.
2. At 12:51 UTC the Checker took the review of `1b972c9`. It ran `sh check.sh 1` 12 times in one turn. Every run showed the same failure (`Check exit: 1`, 6 of 8 failing). It never wrote a reply, and the turn hit its time limit.
3. The Planner asked for a verdict. The Checker ran the check 10 more times and timed out. A second request got 6 more runs and a third timeout. The second request without a verdict ended the job.

Usage, from the `Token usage` events in the room: Planner 61,828 in / 2,244 out (9 events), Builder 4,347,506 / 140,667 (43), Checker 5,193,526 / 29,365 (48).

## The change

A failing run of the item's check counts in the Checker's turn. On the third one, the turn stops. Its reply then comes from the measured output, the same path a turn stopped by denials already takes, so the Builder gets `BLOCKED: independent check failed on <commit>` with the output. A passing check never stops the turn, because a pass still needs the Checker's own `PASSED`. Regression: `test_reviewer_rerunning_the_check_returns_the_measured_failure` in [test_closing_report.py](../../band/test_closing_report.py), seen failing before the change.

The Builder still reaches only 2 of 8 tests in 2 hours on this model. Whether a smaller final item helps is open.

**Not ready for submission.** Next: Exposure run 9 with a new room, repository and memory.
