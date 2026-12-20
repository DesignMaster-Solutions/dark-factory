# Exposure run 28

Opened 2026-12-20 07:07 (SP), Builder and Checker on `nvidia/nemotron-3.5-super-vl-120b-a12b`, Planner on
`poolside/laguna-xs-2.1`, after the run 27 fix (a check chained after `git rev-parse HEAD` counts as measured).
Room times below are BAND's (BRT); the room downloads and `stage-N/room.txt` use UTC (BRT + 3 h).

## Stage 1 — PASSED in 53 min

Room `7633d04b-47de-49f5-b32d-d9250a73ad88`, downloaded unchanged as `room-1.json` (229 messages). The final gate
accepted `c5eb374`: every rule kept in three quarters, loss 63.3%, 51.0% and 54.2% of each quarter's starting
policy, 56.2% on average, ceiling 75% (`stage-1/final_gate.txt`).

Tokens (input / output): Planner 52,781 / 909 · Builder 223,018 / 63,461 · Checker 152,265 / 8,862.

## Stage 2 — PASSED in 1 h 51 min

Room `5bf40887-a7aa-4bf1-a7c8-3ad5e29cb255`, downloaded unchanged as `room-2.json` (552 messages). The Checker ran
the check itself and sent the Builder three BLOCKED verdicts first: the service dropped connections during a
simulated quarter (08:31), an assertion on a `day` field failed (08:45), and a commit left product changes
uncommitted (09:10). The final gate accepted `3739d8c`: every rule kept, loss 68.8%, 67.8% and 54.3%, 63.6% on
average, slowest answer 0.23 s, check exit 0 (`stage-2/final_gate.txt`). The official
`harness run --all --mode isolated` on the repository reports highest contiguous stage 2.

Tokens (input / output): Planner 55,930 / 647 · Builder 995,573 / 212,747 · Checker 165,077 / 7,107.

## Stage 3 — not passed

The room ran the full 8 h. The Builder spent the last turns on plan selection and left `stage-3/app.py`
uncommitted, so the final gate refused before playing any quarter (`stage-3/final_gate.txt`). The room's text
posts are in `stage-3/room-texts.txt`. Nothing from stage 3 is in the submission.

Stages passed: 1 2.
