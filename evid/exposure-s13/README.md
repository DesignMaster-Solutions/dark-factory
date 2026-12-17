# Exposure run 13, stage 1, 17 Dec 2026

Room `f809497c` ([timeline](room.txt), UTC, tool events removed). It opened at 02:26 local time (UTC-3) and passed at 05:20, after 2 h 54 min. The accepted commit `1c694f2` [kept every rule in all three quarters](final_gate.txt) with a loss of 61.1% of the starting policy's, where at most 75% is accepted, and no answer slower than 0.25 s. The runner then opened stage 2 in a new room on that commit ([meta](meta.txt), [result](result.txt)).

Usage, from the `Token usage` events in the room: Planner 25,236 in / 692 out (4 events), Builder 1,065,490 / 99,644 (7), Checker 100,265 / 3,596 (7).

## What the check refused before it passed

The Checker blocked five handoffs. Each time the Builder read the reason in the room and changed the service, with no person in between.

- `8054eaa`: on day 3 the service listed an exposure that was not open. The refusal named the deployment, the advisory and the scans the service had been sent.
- `2456035`, `757a46a`, `904cd0a`: correct but too slow. The quarters stopped on day 51, then 71, then 89 of 90, every rule kept until then. The Builder cut what each request read and wrote until one quarter finished at 100% of the starting policy's loss.
- `27798a1`: the new plans brought one quarter to 66%, and another quarter broke because a scan took more than one second to answer.

`1c694f2` kept the faster plans and saved only what a request changed.

## What did not go well

The Builder's turn ended in an OpenCode timeout four times, each after about 25 minutes, and each time the Checker went on to check the last commit within minutes. This costs time, not correctness, and it is the first thing to look at if a later stage runs out of its eight hours.
