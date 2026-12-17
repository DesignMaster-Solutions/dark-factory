# Project description (submission form)

Draft written before kick-off. The paragraph marked "after kick-off" is filled in from the submitted run; nothing below claims a result on the competition task.

## Title (80 characters at most)

Dark Factory: nothing ships without a measured check

## Short (280 characters at most)

Three coding-agent seats in one BAND room plan, build and check a job; the Checker's PASSED or BLOCKED, from a check the job itself states, is the only way an item closes.

## Description

Dark Factory is a three-seat band: Planner, Builder and Checker, each its own BAND participant with its own generic mandate (`mandates/`). A person @mentions Planner once with the job. Planner splits it into ordered items and hands one item at a time to Builder, copying the job's own check into the item. Builder implements that item and @mentions Checker with the change and the check output. Checker answers PASSED (to Planner) or BLOCKED (to Builder). Planner never advances on Builder's word, and reports back to the person only after the last PASSED, or when the job does not say how to check an item.

On 11 Dec 2026 those three participants were saved in Band Desktop 0.6.3 as the team Dark Factory (`band team list`: 3 members, id 8e9717f5-1b31-41b6-99f2-456b2426caac). The room export and the video of that room are not done; they start at kick-off.

The mandates name no endpoint, field or error code; the task goes in the job pasted into the room. The service is accepted only by `gate/offline.sh`, which builds and runs it with `--network none` and prints PASSED only when the container comes up healthy.

What we fixed from real rehearsal failures, each with a red test first and the room evidence in `evid/`:
- a Planner that asks the person instead of handing off is nudged back into the loop (`evid/r1072-ask-nudge`);
- the job's check travels on the @Builder line even when the Planner stated it earlier (`evid/r1073-check-on-handoff`);
- a Planner restating "prints PASSED" from the job can no longer close a room before any Checker verdict (`evid/r1074-rate`);
- missing gate evidence blocks completion (`evid/r1059-gate-proof`);
- every rehearsal runs on its own Docker daemon, so seats and gates cannot reach the host's (`evid/r1071-dind`).

Rehearsal numbers, on toy jobs, not the competition task: 3 fresh BAND rooms on 9 Dec, 2 closed with both gates green; the one that stalled led to the last fix above, and a 4th room closed after it. Three rooms is not a success rate.

Models: Planner runs `poolside/laguna-xs-2.1` (33B total, 3B active per token), Builder and Checker run `nvidia/nemotron-3-ultra-550b-a55b`, all through OpenCode on the NVIDIA API Catalog free endpoint. No API key is in the repo.

After kick-off: the stages and tests the room passed, the room export, and the link to the room recording.
