# Exposure run 20

## Stage 1 — passed in 1 h 33 min

Opened 2026-12-18 15:33 (SP), after the seat model answered three probes in a row. The Checker passed
`36ac68a` at 17:02 and the final gate agreed at 17:06: shipped checks through stage 1, three quarters
with every rule kept, loss 56.5% of the starting policy (at most 75%), slowest answer 0.19 s
(`stage-1/final_gate.txt`). Stage 2 opened on the same commit.

Tokens (input / output): Planner 25,484 / 336 · Builder 882,986 / 87,978 · Checker 177,298 / 31,160.
2 Builder turns hit the 25 min OpenCode limit.

## Stage 2 — passed in the room, refused by the final gate

The Checker passed `67f8b18` at 18:31 (shipped checks through stage 2, loss 59.0%). The Planner's turn then
hit its 5 min limit and nobody posted the close, so the room sat idle until its 8 h cap (fixed in `838ec7e`:
a Planner timeout now posts the close or the next item from the verdicts).

At the cap the final gate checked the same commit and refused it: on quarter 1 the service was killed on
day 1, and the repeated `POST /plans` with its key answered `401 unauthenticated` instead of the first
answer. The service writes its state to disk in the background, so a kill right after a write sometimes
loses it; the Checker's run had been lucky (`stage-2/final_gate.txt`). The submission stays on stage 1.

Tokens (input / output): Planner 22,207 / 513 · Builder 469,899 / 75,394 · Checker 73,915 / 1,503.
