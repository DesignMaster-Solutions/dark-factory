# Exposure run 7, 16 Dec 2026

Room `c4d3262f` ([timeline](room.txt), UTC, tool events removed), fresh standalone repository with the event scaffold committed under `stage-1/`, the Exposure dispatch and a 4 h limit. Kick-off at 06:12 local time (UTC-3). The room ended at 06:18 with `Job blocked. No Checker verdict after two requests`, 6 minutes in. The [runner's check](final_gate.txt) on `78b5928` claimed no stage: 1 of 8 tests passed ([result](result.txt)). The service closed connections on every other request.

## What happened

1. The startup item passed on `52e50ba` after one request for a verdict.
2. The Planner handed off the final item. The Builder implemented the API, committed `78b5928` and its turn went to review.
3. Three times in a row, the Checker read HEAD and ran `sh offline.sh stage-1 60 --ready 8080 /health`, the startup check, then replied `PASSED: <commit>` ([raw replies](checker-replies.txt)). The final item's check is `sh check.sh 1`. The Checker never ran it, so none of the replies counted, and the third one ended the job.

The startup check is the last line of the dispatch, and the dispatch is quoted as reference just before the line `Current item only`. The retry prompt also asked for "the active check above the reference".

Usage, from the `Token usage` events in the room: Planner 25,664 in / 547 out (8 turns), Builder 36,397 / 11,807 (2), Checker 62,040 / 1,342 (5).

## The change

Every staged review prompt now ends with `Your check for this item, and only this one: <command>`. For startup items it names the probe. For the final item it names the job's check. The retry prompt points to that line. The review rule that binds a verdict to the Checker's own output uses the same function to choose the command. Regression: `test_reviewer_prompt_ends_with_the_one_check_of_the_active_item` in [test_closing_report.py](../../band/test_closing_report.py), seen failing before the change.

**Not ready for submission.** Next: Exposure run 8 with a new room, repository and memory.
