# Exposure run 3, 15 Dec 2026

Room `7f6b6c9e` ([timeline](room.txt), UTC, tool events removed), fresh standalone repository with the event scaffold committed under `stage-1/`, the pinned kit and the Exposure dispatch (`DF_TRACK=exposure`), 4 h limit. The room ran from 21:24 to 22:08 local time (UTC-3) and ended `Job blocked. No Checker verdict after two requests`. The [runner's check](final_gate.txt) on `2e339e3` claimed stage 1 on the shipped checks but passed 4 of 8 tests ([result](result.txt)).

## What happened

1. The startup item passed on `ba0095d` after one verdict request (the fix from [run 2](../exposure-s2/README.md) held), and the Planner handed off the final item at 00:26 UTC.
2. Builder committed 14 revisions in 40 minutes and ended at 4 of 8. Two failures remained: `POST /tokens` answered 422, and the exposure list differed from the reference world on day 3.
3. The gate printed pytest's summary line, which cuts the message (`'{"error": {"code": "validation_failed", "me...`). Builder wrote several times that it could not debug further without running the tests itself, then answered only `BLOCKED - cannot resolve`.
4. Checker kept measuring `Check exit: 1`, but three of its [raw replies](checker-replies.txt) opened with `**FINAL BLOCKED**` and ran no command in that turn. The verdict rule only accepts a reply that starts with `PASSED` or `BLOCKED`, so each became `No explicit review verdict`. After two verdict requests the Planner ended the job with 3 h 15 min of the limit left.

Usage, from the `Token usage` events in the room: Planner 26,153 in / 883 out (8 turns), Builder 880,846 / 128,848 (30), Checker 556,303 / 31,692 (34).

## The changes

- `FINAL BLOCKED` reads as `BLOCKED`. Only the failure verdict takes the heading; a pass still needs the measured pass line.
- The stage gate relays pytest's `E` lines (the full assertion message, up to 600 characters each) with the summary, so the Builder sees the whole failure it is asked to fix. The tests themselves stay in the kit; only the measured failure reaches the room.

Regressions: `test_final_blocked_heading_is_a_failure_verdict` in [test_closing_report.py](../../band/test_closing_report.py) and `test_stage_gate_relays_the_full_assertion_message` in [test_rehearse.py](../../band/test_rehearse.py), both seen failing before the change.

**Not ready for submission.** Next: Exposure run 4 with a new room, repository and memory.
