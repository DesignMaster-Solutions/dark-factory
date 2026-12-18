# Exposure run 16, 17 Dec 2026

Room `53ee8a26` ([timeline](room.txt), UTC) opened stage 1 at 22:05 local time (UTC-3). At 22:59 the Checker ran `sh check.sh 1` on commit `dd08d34`: every rule held in all three quarters at 56.5% of the starting policy's loss, `Check exit: 0`, and it passed the item. Eight minutes later, the runner's own final gate refused the same commit: all three quarters [stopped on day 84 to 86 of 90](final_gate.txt) after 450 seconds.

Nothing in the room was wrong. That service needs about seven minutes for a quarter, and this Mac is shared: under a heavier load the same work took longer than 450 seconds. The 450-second limit exists only so that a seat's check fits in the 600 seconds a seat's command may last. The final gate is run by the runner, outside any seat, and the event's own limit is an hour for a whole suite.

The final gate now gives each quarter 1,200 seconds and has 1,800 seconds in all ([new_run.sh](../../band/new_run.sh), [rehearse.sh](../../band/rehearse.sh)). A pass in the room, under the tighter limit, therefore also passes the final gate unless the machine slows down by more than half. Run again with that limit, the refused commit passed in 6 min 59 s with the same losses. Regression, seen failing first: `test_final_gate_gives_quarters_more_time_than_a_seat_has` ([test_quarters.py](../../band/test_quarters.py)).

Usage: Planner 25,503 in / 337 out (5 events), Builder 461,250 / 60,107 (3), Checker 119,679 / 2,770 (3).
