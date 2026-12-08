# R1059: missing gate evidence cannot close a job

This is a tested preparation increment for the registered [Dark Factory Hackathon](https://starfieldlabs.ai/ai-hackathons/dark-factory-hackathon) project, not the final submission or an additional live rehearsal.

## Official requirement and destination

The official event page, read on 8 December 2026, requires at least three BAND agents to plan, hand off and check work without human steering. Stage tests, app quality and collaboration inform judging; exact tests and weights are released at kick-off. Preparing the factory beforehand is permitted; the submitted run starts on 14 December at 17:00 UTC, and submission closes on 21 December at 17:00 UTC. This report is linked from the repository README, the public preparation material for the candidature. No new submission field was sent today.

## Before and after

`closing_report()` requested the mandatory gate output twice. On a third bare `PASSED`, the retry limit prevented another request but also let control fall through to `Job closed`. The adapter could then deliver the Planner's unsupported "The job is complete" alongside that report to the job author.

Now exhausted requests produce `Job blocked`, addressed to the original job author, without the unsupported completion text. Repeated bare verdicts do not repost the blocked report. A later Checker message containing the expected gate output can still close the job. Missing final handoffs still go to Builder; a BLOCKED Checker verdict still cannot close it. This is a bounded, truthful failure report, not a request for human steering or a successful competition run.

The summary also now extracts the verdict line from each Checker message instead of its first line. The fixture uses the exact 09:37:06 Checker reply in [R1058 room 3](../r1058-live/3/room.txt): its preamble said it needed to run verification, but the following line contained the gate's actual passing result. That result, including HTTP status and body, now appears in the closing report.

## Verification

```sh
uv run --project band python band/test_closing_report.py
uv run --project band python -m unittest discover -s band -p 'test_*.py' -v
uv run --project band python band/route.py
```

- [red.txt](red.txt): before the fix, six new test methods ran with five assertion failures (including subcases) and one error. The retry-exhaustion case visibly returned `Job closed` without gate output; the adapter test delivered that unsupported claim.
- [green.txt](green.txt): the same six tests pass after the fix.
- [tests.txt](tests.txt): all 15 tests pass, including the nine existing rehearsal-runner tests.
- [route.txt](route.txt): the existing routing self-check prints `route ok`.

Tests execute the real report function and adapter fallback method. Network delivery is captured with a transport substitute. One input is copied from the previously published live transcript; the exhausted-retry histories are synthetic fixtures. No new BAND room, model request, Docker build or competition score was measured in this round. These results do not establish live reliability or increased winning probability.

## Submission readiness audit

**Not ready for final submission.** Blockers remain: official task, execution during the competition window, BAND Desktop export and a video of the submitted room. R1058's Planner rereading/timeout failure remains unresolved; this patch fixes a separate false-success route found while investigating it. Shared-Docker isolation must be resolved before further autonomous container rehearsals.

| Claim | Evidence | Boundary |
| --- | --- | --- |
| Retry exhaustion no longer yields success | red/green tests and adapter capture | Tested locally; no live BAND transport |
| Report preserves the actual verdict line | archived R1058 Checker reply replayed by test | Existing live evidence, not a new live run |
| Existing runner behavior remains passing | 15-test suite and route self-check | Does not prove all task shapes or multi-page histories |
| Ready to win or submit | None | Not claimed; blockers above remain |

No figures or numerical score tables are introduced. General advertised prizes are USD 750/500/250; payment history is not verified. Small-model prize eligibility remains unconfirmed. No fee, revenue or receipt resulted from this increment.
