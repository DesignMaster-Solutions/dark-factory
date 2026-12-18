# Exposure run 20

## Stage 1 — passed in 1 h 33 min

Opened 2026-12-18 15:33 (SP), after the seat model answered three probes in a row. The Checker passed
`36ac68a` at 17:02 and the final gate agreed at 17:06: shipped checks through stage 1, three quarters
with every rule kept, loss 56.5% of the starting policy (at most 75%), slowest answer 0.19 s
(`stage-1/final_gate.txt`). Stage 2 opened on the same commit.

Tokens (input / output): Planner 25,484 / 336 · Builder 882,986 / 87,978 · Checker 177,298 / 31,160.
2 Builder turns hit the 25 min OpenCode limit.
