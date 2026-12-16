# Exposure run 10, 16 Dec 2026

Room `9a40491f` ([timeline](room.txt), UTC, tool events removed). First run with Nemotron 3 Ultra as Builder and Checker. Kick-off at 15:33 local time (UTC-3), closed by the Planner at 15:50 with two Checker passes. Our own rerun of the check after the room ended agreed: [claimed stage 1](final_gate.txt), [all result codes zero](result.txt).

Usage, from the `Token usage` events in the room: Planner 25,273 in / 426 out (5 events), Builder 119,706 / 32,299 (2), Checker 41,905 / 743 (2).

## The pass was not a working stage

The shipped sample is 3% of the stage 1 suite. I played three quarters against this service with the event kit's own simulator. [All three broke a rule within the first days](quarters.txt): an exposure that had been open since day 0 came back with a later opening day. Wired to restart on day 2, the service also refused its own ops token after a `docker kill`, and a fresh copy answered 403 to an import. A quarter that breaks a rule scores zero, so this folder would have earned nothing on the Exposure score.

Nobody in the room had looked. The Checker ran the one command it was given and the command was green.

## The changes

- The integration check now plays three whole quarters after the sample passes, with a restart and a repeated request on day 20, the kit's audit at the end and, from stage 2 on, one quarter that moves over from the previous folder by export and import ([quarters.py](../../gate/quarters.py)).
- It compares each quarter's loss with the starting policy of the specification, worked out from the simulator's own state, and accepts at most 75% of it. The number is an acceptance criterion in the dispatch. How to get there is the Builder's decision.
- On the final item the Checker can start its own container and try rules the check does not show. Before, it could only run the named command.
- [new_run.sh](../../band/new_run.sh) opens one room per stage in the same repository, with no input in between. A stage opens only when our own check of the one before it passed, and the check blocks a later stage that touches an earlier folder.

Regressions, each seen failing first: `test_stage_gate_plays_quarters_and_keeps_earlier_stages_final`, `test_later_stage_lets_only_builder_copy_the_finished_folder` and [test_quarters.py](../../band/test_quarters.py).
