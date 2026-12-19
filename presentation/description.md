# Project description (submission form)

The Exposure numbers below are from run 15 (17 Dec 2026) and run 10. The room export is `room.json` in the repository. The room video is https://youtu.be/CmYg3BL5skg. The form was submitted on 18 Dec 2026.

## Title (80 characters at most)

Dark Factory: nothing ships without a measured check

## Short (280 characters at most)

A person who hands a job to coding agents and walks away cannot tell a green sample from a service that breaks the rules. Three seats plan, build and check it; only the Checker's verdict closes an item.

## Description

A person who hands a job to coding agents and walks away cannot tell a green sample from a service that breaks the rules. Dark Factory is a three-seat band: Planner, Builder and Checker, each its own BAND participant with its own generic mandate (`mandates/`). A person @mentions Planner once with the job. Planner splits it into ordered items and hands one item at a time to Builder, copying the job's own check into the item. Builder implements that item and @mentions Checker with the change and the check output. Checker answers PASSED (to Planner) or BLOCKED (to Builder). Planner never advances on Builder's word, and reports back to the person only after the last PASSED, or when the job does not say how to check an item.

On 11 Dec 2026 those three participants were saved in Band Desktop 0.6.3 as the team Dark Factory (`band team list`: 3 members, id 8e9717f5-1b31-41b6-99f2-456b2426caac). The room export of the passing run is `room.json`. The video is https://youtu.be/CmYg3BL5skg.

The mandates name no endpoint, field or error code; the task goes in the job pasted into the room. The service is accepted only by `gate/offline.sh`, which builds and runs it with `--network none` and prints PASSED only when the container comes up healthy.

What we fixed from real rehearsal failures, each with a red test first and the room evidence in `evid/`:
- a Planner that asks the person instead of handing off is nudged back into the loop (`evid/r1072-ask-nudge`);
- the job's check travels on the @Builder line even when the Planner stated it earlier (`evid/r1073-check-on-handoff`);
- a Planner restating "prints PASSED" from the job can no longer close a room before any Checker verdict (`evid/r1074-rate`);
- missing gate evidence blocks completion (`evid/r1059-gate-proof`);
- every rehearsal runs on its own Docker daemon, so seats and gates cannot reach the host's (`evid/r1071-dind`).

Rehearsal numbers, on toy jobs, not the competition task: 3 fresh BAND rooms on 9 Dec, 2 closed with both gates green; the one that stalled led to the last fix above, and a 4th room closed after it. Three rooms is not a success rate.

Models: Planner runs `poolside/laguna-xs-2.1` (33B total, 3B active per token), Builder and Checker run `nvidia/nemotron-3-ultra-550b-a55b`, all through OpenCode on the NVIDIA API Catalog free endpoint. No API key is in the repo.

After kick-off, measured on the official Exposure track, not a toy job. Stage 1 passed on 17 Dec 2026 in run 15, room a2e0a9c9, commit 944a532, in 3 h 31 min. The gate in evid/exposure-s15/final_gate.txt kept every rule in three quarters: loss 63.9%, 51.2% and 54.3% of each quarter's starting policy, 56.5% on average, where at most 75% is accepted, slowest answer 0.10 s, check exit 0. Stage 2 of that run did not pass.

Bad result the factory caught: run 10 closed in 17 minutes with two passes on the shipped sample, then broke a rule in all three quarters. An exposure that had been open since day 0 came back with a later opening day (evid/exposure-s10/quarters.txt). The check now plays those quarters and refuses that service.

Cost of the passing room, summed from the 20 Token usage lines in evid/exposure-s15/room.txt: Planner 34,085 in / 411 out (6 events), Builder 1,298,430 / 124,905 (7), Checker 190,138 / 2,452 (7). Total 1,522,653 input and 127,768 output tokens. The seats used the NVIDIA API Catalog free endpoint, so model charges were US$0. The room export is `room.json`. The video is https://youtu.be/CmYg3BL5skg.
