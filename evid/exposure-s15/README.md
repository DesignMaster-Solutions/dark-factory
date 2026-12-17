# Exposure run 15, 17 Dec 2026

Room `a2e0a9c9` ([timeline](room.txt), UTC) opened stage 1 at 15:08 local time (UTC-3), after the seat model came back ([run 14](../exposure-s14/README.md)), and passed at 18:39, after 3 h 31 min. The accepted commit `944a532` [kept every rule in all three quarters](final_gate.txt) at 56.5% of the starting policy's loss, where at most 75% is accepted, with no answer slower than 0.10 s. Stage 2 opened on that commit.

Usage, from the `Token usage` events in the room: Planner 34,085 in / 411 out (6 events), Builder 1,298,430 / 124,905 (7), Checker 190,138 / 2,452 (7).

## What the check refused before it passed

The Checker refused four handoffs. Three times the service reported a deployment differently from what its scans said, in two of the three quarters. Once every rule held and the quarters ran out of time on day 85 to 87 of 90. The Builder fixed both from the reasons in the room. One more refusal was for uncommitted changes in the stage folder.
