# Exposure run 27

Opened 2026-12-20 05:31 (SP). From 13:20 on 19 Dec, NVIDIA answered HTTP 400 "DEGRADED function cannot be
invoked" for `nvidia/nemotron-3-ultra-550b-a55b`, the Builder and Checker model, and kept doing so for 16 h. This
run puts Builder and Checker on `nvidia/nemotron-3.5-super-vl-120b-a12b` (same free endpoint; it answered a
tool call in 2 s). Planner keeps `poolside/laguna-xs-2.1`.

## Stage 1 — PASSED in 1 h 25 min

The final gate accepted the last commit: every rule kept, loss 56.5% of the starting policy
(`stage-1/final_gate.txt`), the same figure as runs 20 and 21 on the larger model.

Tokens (input / output): Planner 39,774 / 331 · Builder 786,260 / 160,779 · Checker 126,479 / 3,864.

## Stage 2 — ended unverified after 8 min

The startup item was built and the Checker ran its probe: `PASSED: built and ready on PORT=8080, GET /health = 200`.
On its second turn it ran `git rev-parse HEAD && sh offline.sh stage-2 60 --ready 8080 /health` as one call and
replied `PASSED` with that output (`stage-2/checker-calls.txt`, `stage-2/checker-replies.txt`). The adapter only
counted the probe when it ran alone, so the measured pass had no output behind it and became "No explicit review
verdict". Two asks later the Planner closed the job unverified.

Fixed after this run: a `git rev-parse HEAD && <check>` call is split at the revision line, the revision counts as
the Git read and the rest as the check's output. Any other shape stays unmeasured.

Tokens (input / output): Planner 39,592 / 512 · Builder 75,250 / 3,525 · Checker 60,445 / 1,147.

Stages passed: 1.
