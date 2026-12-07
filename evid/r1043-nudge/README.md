# R1043: the Planner nudge, seen live for the first time (band/route.py NUDGE)

Why: in r1041-rate room 3 (69853398) the Planner ended its turn silent and no NUDGE reached OpenCode. The seat log had
no line about it: the nudge ran as a background task that logged nothing, gave up silently after 60 s busy, and an
exception in it was never retrieved. R1031 never saw the nudge live either (the Planner did not go silent there).

Change: `_nudge` logs `nudge N room=...`, a warning when it gives up, and the exception if it raises (logger
`df.route`, INFO enabled in seat.py). Self-check in `route.py test`: seen red (`('gave up', [])`) before, green after.
`DF_MUTE_PLANNER=N` drops the first N Planner texts so a live room has to go through the nudge.

Room d12879b8 (run.sh, DF_MUTE_PLANNER=1, same /add job):
- 06:51:07 first Planner turn muted; `df.route: nudge 1`; 06:51:07 new `prompt_async start` in the same session.
- 06:51:19 the nudged turn delivered an 869-char handoff; the room went on to Builder and Checker.
- "Job closed" posted; trusted gate PASSED on /add (body 5) and /health (body ok); no tamper.txt.
- The Tracebacks at 06:54 are the event stream closing when run.sh kills the seats.
Not explained yet: why room 69853398 got no prompt (old code left no trace). The next silent room will say which branch.
One room, no rate claimed.
