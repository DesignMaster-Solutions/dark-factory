# Exposure run 21

First run with the gate naming the call a timeout waited on (`207b764`) and the Planner-timeout close (`838ec7e`).

## Stage 1 — passed in 1 h 05 min

Opened 2026-12-19 01:13 (SP). The final gate passed `cfeda87`: shipped checks through stage 1, three quarters
with every rule kept, loss 56.5% of the starting policy (at most 75%) (`stage-1/final_gate.txt`).

Tokens (input / output): Planner 25,456 / 336 · Builder 465,496 / 68,863 · Checker 56,501 / 1,917.

## Stage 2 — ended unverified after 2 h 31 min, refused by the final gate

The Builder built the stage-2 features in 21 commits (02:20–03:41 SP); three of its turns hit the 25 min limit.
From 03:49 the Checker ran `sh check.sh 2` on `363e701`. Each run took about 8 min and failed
(`QUARTER 1 BROKEN: too slow: stopped on day 89 of 90 after 454 s`), yet it posted no verdict: it tried to edit
the product (denied), reran the check and hit its 20 min limit three turns in a row. After two requests the
Planner closed the job unverified at 04:49, with 5 h 30 min of the room cap unused.

The factory let a measured failure go unreported: the turn ended only after 3 failing runs (`RERUN_LIMIT`), and
three 8 min runs never fit in a 20 min turn. Fixed after this run: one failing run on HEAD is the verdict
(`RERUN_LIMIT = 1`; the BLOCKED carries the measured output). A rerun on the same revision could only pass by luck,
the false PASSED of run 20.

The final gate agreed with the measurement: every quarter broke on `POST /deployments/{id}/scans: no response
within 1 s` (`stage-2/final_gate.txt`). Stages passed: 1.

Tokens (input / output): Planner 55,429 / 324 · Builder 965,847 / 136,592 · Checker 447,062 / 44,702.
