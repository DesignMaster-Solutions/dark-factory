# Exposure run 26

Opened 2026-12-19 11:42 (SP), after five probes in a row in which the seat model and BAND both answered.

## Stage 1 — ended unverified after 1 h 25 min

The startup item passed at 11:48; the Builder worked the final item (12 commits, two turns hit the 25 min limit)
and got two measured BLOCKEDs. At 13:05 the seat model (NVIDIA API) answered `APIError` at once, three turns
in a row (`stage-1/checker-api-errors.txt`). Each empty Checker turn posted "No explicit review verdict", the
Planner asked twice, and at 13:08 it closed the job unverified, 6 h 35 min before the room cap.

Fixed after this run: a turn that ends on a model API error with no text and no measured check posts nothing;
the same turn is replayed every 2 min, up to 30 times in a row (about 1 h of outage).

The final gate refused the last commit: every rule kept, loss 100% (`stage-1/final_gate.txt`). Stages passed: none.

Tokens (input / output): Planner 41,316 / 884 · Builder 549,469 / 54,181 · Checker 35,805 / 600.
