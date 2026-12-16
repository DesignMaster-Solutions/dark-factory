# Exposure run 2, 15 Dec 2026

Room `75a0fbf0` ([timeline](room.txt), UTC), fresh standalone repository with the event scaffold committed under `stage-1/`, the pinned kit and the Exposure dispatch from `evid/r1162-startup/dispatch.sh` (`DF_TRACK=exposure`), 4 h limit. The room ran from 16:45 to 16:52 local time (UTC-3) and ended `Job blocked`. The [runner's check](final_gate.txt) on `a1c43e4` claimed no stage ([result](result.txt)): 7 of 8 tests failed with 401/403.

## What happened

1. Planner handed off the startup item after one nudge.
2. Builder hit the denial limit, committed `a1c43e4` and the turn went to review.
3. Checker blocked it once (uncommitted product changes), then the probe passed on `a1c43e4`. Its [raw reply](checker-replies.txt) was a preamble, `**PASSED**`, the probe's pass line inside a code fence, and a plain-text `@handle`. The R1167 rule reads the last line, which was the handle, so the reply became `No explicit review verdict`.
4. Planner asked again. Checker answered with the bare pass line, which went through as `PASSED on a1c43e4…`.
5. Planner's model then wrote text that named no seat. Its nudges were spent, so the adapter posted `Job blocked. Planner exhausted its retries…` instead of the staged final item.

Usage, from the 10 events in the room: Planner 17,537 in / 789 out, Builder 83,058 / 11,534, Checker 132,061 / 1,230.

## The changes

- The closing line of a review ignores code-fence lines and lines that are only handles, and reads `**PASSED**` as `PASSED`. The measured probe output must still contain that line on the handed-off commit.
- A Planner text that names no seat now goes through the same closing report as an empty or closing text before any nudge or `Job blocked`. After a PASSED, the report yields the next staged item from the dispatch or the close; before any verdict it yields nothing and the nudge path is unchanged.

Both regressions in [test_closing_report.py](../../band/test_closing_report.py) replay this room and failed before the change.

**Not ready for submission.** Next: Exposure run 3 with a new room, repository and memory.
