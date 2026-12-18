# Exposure run 18 — stage 1 functional, planning no better than the starting policy

Opened 2026-12-18 05:54 (SP), first run with `207b764`. The room ended at 12:35, before the 8 h cap.

- 06:17: the shipped stage 1 checks pass (`highest contiguous stage: 1`) and stay passing.
- For ~3 h the quarters broke the same way: `POST /plans` repeated with its idempotency key
  answered `409 already_planned` instead of the first answer (40 checks).
- From 09:44 every rule held, but each quarter lost exactly what the starting policy loses:
  `Loss: 100.0%`, against at most 75%. The final gate refused `0e73dd4` for that alone
  (`final_gate.txt`).
- 11:35–12:35: the seat model stopped answering (`evid/model-up.sh` exit 1). The Checker had the
  check output at 11:49 but never posted; three turns timed out and the Planner closed the job.

Tokens (input / output): Planner 41,429 / 526 · Builder 3,623,846 / 260,117 · Checker 416,615 / 2,581.
11 Builder turns hit the 25 min OpenCode limit; 39 commits.
