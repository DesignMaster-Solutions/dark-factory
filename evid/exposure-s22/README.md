# Exposure run 22

First run with one failing check on HEAD as the Checker's verdict (`414d08b`). It worked as meant: each of the
11 Builder turns that hit the 25 min limit got a measured BLOCKED within 2 to 8 min, never a silent Checker turn.

## Stage 1 — not passed after 5 h 40 min

Opened 2026-12-19 05:08 (SP). The Builder never got the product past the final check (61 commits). The BLOCKED
outputs moved through the gate's failures: a repeated `POST /plans` after the restart answered 401, then a
fresh 201, then 409, then 500; the container failing to start; `/summary` disagreeing with the world; and,
on the last commit `137fbc6`, every rule kept but loss 100% of the starting policy (at most 75%).

At 10:48 the BAND API failed six room reads in 3 min (`stage-1/dump-fails.txt`) and the watch ended the room
2 h 20 min before its cap. Fixed after this run: 18 failed reads in a row (about 15 min) now end the watch.

The final gate refused `137fbc6` (`stage-1/final_gate.txt`). Stages passed: none.

Tokens (input / output): Planner 16,679 / 483 · Builder 3,316,093 / 262,167 · Checker 17,118 / 264.
