# Exposure run 9, 16 Dec 2026

Room `1ce7b13d` ([timeline](room.txt), UTC, tool events removed). The run used a fresh standalone repository with the event scaffold committed under `stage-1/`, the Exposure dispatch and a 4 h limit. Kick-off was at 11:30 local time (UTC-3). The room ended at 14:14 with `Job blocked. No Checker verdict after two requests`, 2 h 44 min in. The last complete check, on `50dee48`, passed 3 of 8 tests and claimed no stage. The [runner's check](final_gate.txt) at the end refused to run because an edit was not committed ([result](result.txt)).

## What happened

1. The startup item passed. The final item went through 68 runs of the harness by the two seats.
2. The count stayed at 1 of 8 for almost two hours, reached 3 of 8 at 13:31 and never moved again. The Builder committed about 30 more revisions in those 36 minutes, most of them reworking the same request handler.
3. At 14:12 the Builder hit its turn limit with an uncommitted edit. The gate blocked the review before it printed a revision. The Checker never ran `git rev-parse HEAD`, so the adapter had no revision to attach the failure to and reported "no explicit review verdict". The same thing happened after both requests, and that ended the job.

Usage, from the `Token usage` events in the room: Planner 38,922 in / 464 out (7 events), Builder 4,793,810 / 102,708 (31), Checker 3,742,624 / 6,828 (47).

## The changes

A gate that blocks before naming a revision now counts as the measured result. The Builder gets the gate's own message (`commit product changes...`) with the assignment. Regression: `test_dirty_checkout_goes_back_to_builder_without_a_git_read` in [test_closing_report.py](../../band/test_closing_report.py), seen failing before the change.

The seats now run the model their mandate names on its `Model:` line, through [models_config.py](../../band/models_config.py). Before, the id was written in three places.

**Not ready for submission.** Runs 8 and 9 gave this Builder model 4 h 44 min and it never passed half of the stage 1 sample. The comparison of other open models is in [models/README.md](../../models/README.md).
