# Project description (submission form)

The Exposure numbers below are from run 28 (20 Dec 2026) and run 10. The room exports are `room-1.json` and `room-2.json` in the repository, one per stage. The room video is https://youtu.be/SOt6Dv6fY_w. The form was first submitted on 18 Dec 2026 with stage 1 and updated on 20 Dec 2026 with stage 2.

## Title (80 characters at most)

Dark Factory: nothing ships without a measured check

## Short (280 characters at most)

A person who hands a job to coding agents and walks away cannot tell a green sample from a service that breaks the rules. Three seats plan, build and check it; only the Checker's verdict closes an item.

## Description

A person who hands a job to coding agents and walks away cannot tell a green sample from a service that breaks the rules. Dark Factory is a three-seat band: Planner, Builder and Checker, each its own BAND participant with its own generic mandate (`mandates/`). A person @mentions Planner once with the job. Planner splits it into ordered items and hands one item at a time to Builder, copying the job's own check into the item. Builder implements that item and @mentions Checker with the change and the check output. Checker answers PASSED (to Planner) or BLOCKED (to Builder). Planner never advances on Builder's word, and reports back to the person only after the last PASSED, or when the job does not say how to check an item.

On 11 Dec 2026 those three participants were saved in Band Desktop 0.6.3 as the team Dark Factory (`band team list`: 3 members, id 8e9717f5-1b31-41b6-99f2-456b2426caac). The room exports of the passing run are `room-1.json` and `room-2.json`. The video is https://youtu.be/SOt6Dv6fY_w.

The mandates name no endpoint, field or error code; the task goes in the job pasted into the room. The service is accepted only by `gate/offline.sh`, which builds and runs it with `--network none` and prints PASSED only when the container comes up healthy.

What we fixed from real rehearsal failures, each with a red test first and the room evidence in `evid/`:
- a Planner that asks the person instead of handing off is nudged back into the loop (`evid/r1072-ask-nudge`);
- the job's check travels on the @Builder line even when the Planner stated it earlier (`evid/r1073-check-on-handoff`);
- a Planner restating "prints PASSED" from the job can no longer close a room before any Checker verdict (`evid/r1074-rate`);
- missing gate evidence blocks completion (`evid/r1059-gate-proof`);
- every rehearsal runs on its own Docker daemon, so seats and gates cannot reach the host's (`evid/r1071-dind`).

Rehearsal numbers, on toy jobs, not the competition task: 3 fresh BAND rooms on 9 Dec, 2 closed with both gates green; the one that stalled led to the last fix above, and a 4th room closed after it. Three rooms is not a success rate.

Models: Planner runs `poolside/laguna-xs-2.1` (33B total, 3B active per token), Builder and Checker run `nvidia/nemotron-3.5-super-vl-120b-a12b`, all through OpenCode on the NVIDIA API Catalog free endpoint. Builder and Checker ran `nvidia/nemotron-3-ultra-550b-a55b` until 19 Dec 2026, when NVIDIA reported it degraded for 16 hours; run 27 passed stage 1 on the smaller model and it stayed. No API key is in the repo.

After kick-off, measured on the official Exposure track, not a toy job. Run 28 passed stages 1 and 2 on 20 Dec 2026, one room per stage. Stage 1, room 7633d04b, commit c5eb374, 53 min: every rule kept in three quarters, loss 63.3%, 51.0% and 54.2% of each quarter's starting policy, 56.2% on average, where at most 75% is accepted. Stage 2, room 5bf40887, commit 3739d8c, 1 h 51 min, after the Checker sent back three BLOCKED verdicts: every rule kept, loss 68.8%, 67.8% and 54.3%, 63.6% on average, slowest answer 0.23 s, check exit 0 (evid/exposure-s28). Stage 3 did not pass. Earlier, run 15 passed stage 1 on 17 Dec 2026 at 56.5%.

Bad result the factory caught: run 10 closed in 17 minutes with two passes on the shipped sample, then broke a rule in all three quarters. An exposure that had been open since day 0 came back with a later opening day (evid/exposure-s10/quarters.txt). The check now plays those quarters and refuses that service.

Cost of the two passing rooms, summed from the 32 Token usage lines in evid/exposure-s28: Planner 108,711 in / 1,556 out (14 events), Builder 1,218,591 / 276,208 (7), Checker 317,342 / 15,969 (11). Total 1,644,644 input and 293,733 output tokens, delivery time 2 h 44 min across both rooms. The seats used the NVIDIA API Catalog free endpoint, so model charges were US$0. The room exports are `room-1.json` and `room-2.json`. The video is https://youtu.be/SOt6Dv6fY_w.
