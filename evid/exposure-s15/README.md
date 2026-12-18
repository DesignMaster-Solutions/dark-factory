# Exposure run 15, 17 Dec 2026

Room `a2e0a9c9` ([timeline](room.txt), UTC) opened stage 1 at 15:08 local time (UTC-3), after the seat model came back ([run 14](../exposure-s14/README.md)), and passed at 18:39, after 3 h 31 min. The accepted commit `944a532` [kept every rule in all three quarters](final_gate.txt) at 56.5% of the starting policy's loss, where at most 75% is accepted, with no answer slower than 0.10 s. Stage 2 opened on that commit.

Usage, from the `Token usage` events in the room: Planner 34,085 in / 411 out (6 events), Builder 1,298,430 / 124,905 (7), Checker 190,138 / 2,452 (7).

## What the check refused before it passed

The Checker refused four handoffs. Three times the service reported a deployment differently from what its scans said, in two of the three quarters. Once every rule held and the quarters ran out of time on day 85 to 87 of 90. The Builder fixed both from the reasons in the room. One more refusal was for uncommitted changes in the stage folder.

## Stage 2: the machine ran out of networks

Room `8dbf7164` ([timeline](stage-2/room.txt.gz), compressed, [last check](stage-2/last-check.log)) opened at 18:39 and was closed by the Planner at 22:01 without a pass. The only failure that reached the service was a server error on a scan in the `wren` case, which the check named with the new `Case:` line (`too many values to unpack`).

From 19:36 on, no check reached the service. The kit's harness creates a Docker network for each check and removes it only when it exits normally; checks killed by a seat's command limit leave it behind. This Mac's Docker is shared with other projects, which held 32 networks, and the third leftover took the last address pool. 484 of the room's 511 checks then failed with `could not create network ... all predefined address pools have been fully subnetted`, and the room saw only `Check exit: 3`. Builder and Checker handed the same commit back and forth until the Planner closed the job.

Usage: Planner 45,464 in / 329 out (8 events), Builder 3,408,198 / 192,891 (106), Checker 4,416,961 / 119,132 (257).

The changes:

- Before each check, [sweep.py](../../gate/sweep.py) removes our own containers and networks (`df-svc-`, `df-runner-`, `df-run-`) older than an hour, longer than any check takes. Run on this Mac, it removed the 3 leftover networks and 2 containers and touched nothing else; Docker could create a network again.
- When the harness cannot start, the room now gets its reason and is told that the fault is not in the service.

Regressions, each seen failing first: `test_removes_our_old_leftovers_and_spares_what_a_running_check_uses` ([test_sweep.py](../../band/test_sweep.py)) and `test_stage_gate_relays_why_the_harness_could_not_start` ([test_rehearse.py](../../band/test_rehearse.py)).
