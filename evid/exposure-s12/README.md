# Exposure run 12, 16 and 17 Dec 2026

Room `0a278aef` ([timeline](room.txt), UTC, tool events removed). It opened at 21:46 local time (UTC-3) and used its full four hours without a pass. The last commit, at 00:55, is the first service from this factory that [kept every rule in all three quarters](final_gate.txt). The check still refused it: its plans are the starting policy, at 100% of that policy's loss, and at most 75% is accepted.

Usage, from the `Token usage` events in the room: Planner 21,612 in / 325 out (5 events), Builder 1,552,748 / 173,819 (8), Checker 142,299 / 1,768 (8).

## What the factory did wrong

- **A server error came without its cause.** From 22:31 to 00:55 the check said `POST /plans answered 500` and nothing else. The service had printed a traceback each time, inside a container that only the check could read. The cause was one line: JSON had turned integer keys into text after a restart. The Builder even reshaped its log lines hoping the check would relay them.
- **A slow service ended the check without a word.** To survive a restart, the service rewrote everything it knew on every request, 4.6 MB by the end of a quarter. A check then took longer than the ten minutes a seat's command may last. Builder and Checker both got an empty answer for the last 50 minutes, so nobody in the room learned that the rules now held or that the plans were the next problem.
- **The machine ended the run.** A cleanup job on this Mac stops any orphan process of a project after four hours. It stopped the runner at 01:49 and then the room's script during the final check, so there is no `result.txt`, and no second stage could have opened even after a pass. The same job had stopped run 11's runner at 4.0 hours.

## The changes

- A server error, or no answer in time, now comes with the service's own last traceback ([quarters.py](../../gate/quarters.py)).
- Quarters have 450 seconds. One that runs out says on which day, that every rule held until then, and how the time of the first and last ten days compares.
- The runner and the seats carry `--daemon`, the mark that cleanup job reads for processes that outlive their parent on purpose. A stopped runner now writes its end to `meta.txt`.
- A room may take eight hours.
- The Builder mandate asks for tracebacks on standard error and for saving what a request changed instead of everything the service knows.

## What I checked before the next run

On commit `3b82ed9`, with the old error, the new check prints `TypeError: '<=' not supported between instances of 'str' and 'int'` and the line of the service it came from. On the last commit, it stops each quarter after about 459 seconds, on day 72 or 73 of 90. The plan loss stays hidden until the service is fast enough to finish.

Regressions, each seen failing first: `test_server_error_comes_with_the_traceback_the_service_printed`, `test_service_that_slows_down_is_stopped_and_told_where_the_time_went` and `test_detached_processes_say_that_they_are_meant_to_outlive_their_parent` ([test_quarters.py](../../band/test_quarters.py)).
