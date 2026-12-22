# Exposure run 31

Opened 2026-12-22 01:58 (SP), last try at stage 3 before the 22 Dec 17:00 UTC deadline. Same factory and models as
run 28, 7 h cap per room. Ended 10:25 in stage 2. Times are SP; `stage-2/checker-replies.txt` is in UTC (SP + 3 h).

## Stage 1: passed

The final gate accepted `2a24202`: every rule kept, loss 64.6%, 52.5% and 54.3%, 57.1% on average
(`stage-1/final_gate.txt`). The room closed at 03:14, 1 h 15 min after it opened.

Room `6744c49b-e066-43e3-9153-c45fa7e35248`. Tokens (input / output): Planner 28,766 / 431 · Builder 521,280 / 118,517 ·
Checker 162,097 / 19,771.

## Stage 2: not passed

The room reached the 7 h cap at 10:20 without closing. After the readiness item, the Checker answered BLOCKED 17
times and never PASSED (`stage-2/checker-replies.txt`). The last commit is `13a0696`.

- Loss: the ceiling is 75% on average. The lowest figures seen in the room for each quarter were 86.4%, 101.3% and
  75.5%, so no version got under it. The Builder tried one ranking rule after another, and the last commit was worse:
  175.6%, 371.8% and 244.5% (`stage-2/final_gate.txt`).
- Import: a repeated `POST /plans` after the move from stage 1 failed the check in 48 of the 49 outputs in
  the room that report the import case, and the other one shows it broken too. The Builder reported it fixed.

Room `581bfd40-0094-456b-9b91-54337fc7f6eb`. Tokens (input / output): Planner 21,064 / 391 · Builder 2,361,706 / 374,896 ·
Checker 170,257 / 42,769.

Not changed in the factory. The submission stays at stages 1 and 2 from run 28. Stages passed: 1.
