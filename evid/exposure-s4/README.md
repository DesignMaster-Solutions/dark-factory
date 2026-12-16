# Exposure run 4, 15 Dec 2026

Room `c3674bac` ([timeline](room.txt), UTC, tool events removed, last successful read), fresh standalone repository with the event scaffold committed under `stage-1/`, the Exposure dispatch and a 4 h limit. Kick-off at 23:17 local time (UTC-3). The runner stopped at 23:28 with [`fim rc=124`](meta.txt) and wrote no `result.txt`; the [seats were removed](leave.txt) from the room. The product repository has only the scaffold commit.

## What happened

1. The Planner handed off the startup item at 23:17.
2. The Builder spent its whole 300 s turn without committing (25,387 in / 18,394 out) and the turn went to review at 23:22. The Checker opened its session at 23:22:22.
3. At 23:27 one `live.py dump` of the room hit its 45 s `timeout`. The output file stayed empty, `dump.err` stayed empty, and the exit status 124 ended `band/rehearse.sh` through `set -e` while the Checker was still reviewing. The cleanup killed the seats and skipped the final gate, so no `result.txt` existed for the watch to read.

The room never failed; the runner's watch of it did. Usage before the stop: Planner 7,906 in / 294 out, Builder 25,387 / 18,394; the Checker reported none.

## The change

A failed room read keeps the last timeline, is logged to `dump-fails.txt` and is retried after 10 s. Six failed reads in a row (about 5 min) end the watch as not closed, and the final checks and `result.txt` still run. Regression: `test_a_slow_dump_does_not_end_the_room` in [test_rehearse.py](../../band/test_rehearse.py) returned 124 before the change.

**Not ready for submission.** Next: Exposure run 5 with a new room, repository and memory.
