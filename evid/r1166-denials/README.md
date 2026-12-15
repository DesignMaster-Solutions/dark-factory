# What happens when Builder keeps hitting a denied command?

In practice room `2a11cfc2` Builder retried one denied parent-directory `git status` 37 times until the room expired. Nobody reviewed its last revision. I kept the permissions unchanged. The [adapter](../../band/route.py) now counts bash results that OpenCode reports as errors in one Builder turn. A command that fails still completes with its exit code. A permission denial comes back as an error. At the third, the adapter aborts the turn and posts a note to Checker with the current item. That note claims no success. The [regression](../../band/test_closing_report.py) replays two denials (no stop), then more (one stop) and checks the handoff.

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
