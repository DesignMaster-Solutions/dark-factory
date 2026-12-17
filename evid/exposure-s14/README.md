# Exposure run 14, 17 Dec 2026

Room `6088e90b` ([timeline](room.txt), UTC) opened at 13:29 local time (UTC-3) and ended at 14:56 with no commit. Every Builder and Checker turn ran into OpenCode's limit, and the Planner closed the job after two requests for a verdict ([last check](final_gate.txt), on the scaffold).

The factory was not at fault. At 15:00 the model behind Builder and Checker, `nvidia/nemotron-3-ultra-550b-a55b` on NVIDIA's free API Catalog, was still listed but did not answer a five-token request within 45 or 110 seconds. The Planner's model answered in half a second. The next run waits until the model answers again.

The last check also showed a flaw in the change made after run 13: it relayed a helper's `expected = 201` as if it were the failing case. The summary now reads only the test's own arguments ([check.sh](../../gate/check.sh), regression in `test_stage_gate_says_which_case_of_a_repeated_check_failed`).
