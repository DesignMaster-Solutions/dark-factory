# What happens when Builder keeps hitting a denied command?

In practice room `2a11cfc2` Builder retried one denied parent-directory `git status` 37 times until the room expired. Nobody reviewed its last revision. I kept the permissions unchanged. The [adapter](../../band/route.py) now counts bash results that OpenCode reports as errors in one Builder turn. A command that fails still completes with its exit code. A permission denial comes back as an error. At the third (five since the third room below), the adapter aborts the turn and posts a note to Checker with the current item. That note claims no success. The [regression](../../band/test_closing_report.py) replays two denials (no stop), then more (one stop) and checks the handoff.

## Two unscored toy rooms on 15 Dec 2026

Both used fresh standalone repositories with the scaffold committed, the pinned kit and the [practice setup](../../FACTORY.md#rehearse-on-a-fresh-practice-repository). Timestamps are UTC. I replaced the workspace path and participant IDs and kept the seat posts and the denied tool results.

| Room | Limit | Stops after denials | Outcome |
| --- | ---: | ---: | --- |
| `3f92bf8b` ([timeline](room1.txt)) | 600 s | 2 | Checker blocked the 501 and sent it back. Time ran out with `app.py` uncommitted. The runner's [check](final1.txt) blocked the dirty folder. |
| `553573ac` ([timeline](room2.txt)) | 1500 s | 2 | The runner's [independent check](final2.txt) on `9a50bd5` passed 8 of 8 toy tests with exit 0. The room ended as `Job blocked`. |

In both rooms the denial stop fired and the work went to Checker instead of stalling. Builder's denied commands were mostly `git add -A && git commit` in one line and reads outside the allowed set. Its mandate already says to run them separately.

## The gap the second room exposed

The denial note carried no revision. Checker's rule requires the full handed-off commit, so each review answered `post the full current commit` with the HEAD it found. Builder never resent it. Planner then asked twice for a verdict and stopped the job. The adapter now appends `Current commit: <HEAD>` to the denial note and to the time-limit note. It reads the revision only and never commits for Builder. The same regression checks the line.

**Not ready for submission.** A further practice room has to close with this fix before the Exposure run.

## A third room, with the revision in the note

In `4fd22924` ([timeline](room3.txt)) the cycle kept turning: 15 Checker rejections went back to Builder within 25 minutes, each naming the 501. Builder opened almost every turn with the same `find` over the workspace. That command was denied 36 times, so the turn ended at the third denial before any edit. The runner's [check](final3.txt) still failed 7 of 8.

I raised the limit to five and told Builder in [its mandate](../../mandates/df-builder.md) to list and read files with the workspace tools, and that repeated denials end its turn. The permissions did not change.

## A fourth room: the product passed, the review stalled

In `6ca933bc` ([timeline](room4.txt)) Builder's first handoff left out the full revision. Checker asked for it twice, once in reply to each of Planner's verdict requests, and Planner stopped the job after two minutes of review. The runner's [independent check](final4.txt) on `f9ae930` passed 8 of 8 with exit 0. That is the startup commit, so nobody approved work that already met the specification.

The adapter now appends `Current commit: <HEAD>` to every Builder handoff that lacks the full current revision. Checker still has to read HEAD and run the active check in its own turn.

## A fifth room: two reads in two turns

In `e5b2e5ed` ([timeline](room5.txt)) Checker ran the readiness probe in its first turn and `git rev-parse HEAD` alone in each retry. The adapter required both in one turn, so all three replies counted as no verdict and the job stopped within two minutes. The probe's own first line, `Checking revision: 1521ec5…`, came from the gate reading and verifying HEAD inside Checker's call. The adapter now accepts that line as the revision read. A wrong handed-off revision still blocks, and a quoted pass without the gate's line still counts as no verdict.

## A sixth room: the reviewer looped too

In `218fa264` ([timeline](room6.txt)) the startup review worked as intended. Checker blocked a reset bug, Builder fixed it, and Checker approved `e935cff` with its own probe. Planner then assigned integration. Checker measured 7 of 8 on `6a86fb1`, then tried `git diff`, `git log`, `ls` and `find` until its turn timed out, three times in a row. It never posted the block, so Planner stopped the job. The denial limit now applies to Checker as well. When it ends a review turn, the adapter turns the measured gate failure into a block for Builder. Without a measured result the reply still counts as no verdict. [Checker's mandate](../../mandates/df-checker.md) now says the same about file tools.

## A seventh room: no stall in 30 minutes

`9dd943b8` ([timeline](room7.txt)) ran its full 30 minutes without a `Job blocked`. Checker approved startup on `50a8e9d` and Planner assigned integration. Each later Builder turn, whether it ended on denials or on its time limit, reached Checker with its revision. Every review returned the measured failure to Builder. Builder never fixed the remaining 501, and the runner's [check](final7.txt) failed 7 of 8. The review loop held. What remains is the product work, and nobody may hint at it.

## An eighth room: green evidence, no decision

In `c94806e7` ([timeline](room8.txt)) Checker's last two turns each read `0859edc…` and ran the readiness probe, which passed on that revision. Builder's handoff carried the same full commit. Both replies still counted as no verdict and Planner stopped the job. The seat log keeps only the 75-character note that replaced the reply. My best guess is that the model ended without a text verdict. The adapter now logs the first 300 characters of each staged review reply before applying the rules. A measured pass still cannot stand in for Checker's decision.

**Not ready for submission.** Next: one more practice room to read that log, then the Exposure run with a new room, repository and memory.
