# Which code did the check measure?

A maintainer following a green check back to Git needs to be able to reproduce it. In BAND practice room `01b4373a`, I found two different results labeled with the same revision. Here is how I separated them and changed the review process.

## One revision, two numbers

All three reports below come from the unscored toy track on 15 December 2026. I used the [event kit](https://github.com/band-ai/starfield-buildathon-2026/tree/4c874963df9ac43f06327dd9367e254a2c697dd1) in isolated mode. The first-stage suite digest is identical in all three.

| Input | Revision recorded | Checks passed | Interpretation |
| --- | --- | ---: | --- |
| [Clean scaffold](scaffold.json) | e0c5ad9 | 2/8 | I compared the stage directory to the kit scaffold before running. |
| [Builder's working tree](uncommitted.json) | e0c5ad9 | 7/8 | Four pending files. This result cannot be attributed to the recorded commit. |
| [Clean checkout after Builder committed](committed.json) | 41f9d85 | 7/8 | I independently reproduced the count. The [increment case](clean-output.txt) failed with HTTP 501 on a read. |

The reports contain full revision IDs, times and counts. The practice repository is local. At 03:26:44 UTC Builder committed the changes. I stopped this room after Builder tried to locate the kit outside its workspace. There was no independent Checker verdict in that room. My reruns are operator measurements. The harness reported a partial stage claim for 7/8 and exited 1. I did not count it as a pass.

I reapplied the two commits' difference to a disposable copy at the older revision. It matched the four recorded Git status entries. The [new wrapper](../../gate/check.sh) [stopped before starting the harness](blocked.txt). The regression also covers pending additions to the index, ignored files, a change to HEAD during the run and edits left by the check. Files outside the stage folders, including the runner itself, do not trigger this test.

## The return trip

The [guide](https://github.com/band-ai/starfield-buildathon-2026/blob/main/docs/participant-guide.md#build-and-check-each-stage) requires complete handoffs and independent review. I replayed three actual missing-Dockerfile replies from the [first development room](../official-s1/room.txt) through the adapter. The test identifies them by the following usage events at 17:10:24, 17:15:46 and 17:20:53 UTC. I paired each with the same staged assignment and intercepted delivery locally.

| What reached Builder | Before | After |
| --- | ---: | ---: |
| Rejections carrying the complete specification exactly once | 0/3 | 3/3 |

The [test](../../band/test_closing_report.py) checks the recipient and failure detail too. A separate case returns a revised assignment to Checker without retrieving room history. These are adapter replays. They do not measure a model's ability to fix the defect.

## A second live rehearsal

In practice room `360c7aa8`, Checker saw the same revision Builder reported, `bcb36f8`, and got HTTP 200 on startup. Checker ran the integration suite early and [3 of 8 checks passed](second-room-first-check.json). At 03:33:56 UTC Builder tried to check an edit before committing. The wrapper blocked the call. After commit `386cf05`, [7 of 8 passed](second-room-retry.json) and the wrapper still returned 1. The [selected events](events.txt) distinguish each seat's actions. They are an extract, separate from the full export required for judging.

Checker's 03:33:29 post contained a roster and a quote from its own instructions. The parser found a pass in the example and routed the text to Builder without a complete handoff. After that turn I replayed the post locally. The adapter now requires a leading pass on staged reviews. A pass buried in commentary goes to Planner as inconclusive for a bounded retry. The [regression](../../band/test_closing_report.py) uses the roster and quoted sentence. This last change was tested by replay only.

The room reached its 420-second limit without a closing report. My [independent rerun](final.json) after stopping the seats measured 7/8 again on `386cf05`. The [final output](final.txt) shows HTTP 501 on a read during the increment test. Both runs failed integration. The next practice run needs a clear reviewer decision and a completed correction cycle.

## Verification

I compared the [Builder](builder.json) and [Checker](checker.json) policies against the configuration returned by their live OpenCode 1.18.30 servers in room `360c7aa8`. Both matched. For staged work the adapter handles room delivery, and the seats keep their local tools subject to their respective permissions.

[Selected failures before the fixes](failing-tests.txt) come from separate targeted runs. The [complete run](regressions.txt) passed 47 tests. From the factory root I used

~~~sh
uv run --project band python -m unittest discover -s band -v
uv run --project band python band/route.py
python3 band/scope.py test
python3 gate/check_mandate.py mandates/*.md
~~~

For a fresh practice job, see [the setup](../../FACTORY.md#rehearse-on-a-fresh-practice-repository). No score or completed stage for Exposure is claimed here.
