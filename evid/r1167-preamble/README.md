# Why did a green review count as no verdict?

In [room c94806e7](../r1166-denials/README.md#an-eighth-room-green-evidence-no-decision) Checker read the handed-off commit and the readiness probe passed on it. Both replies still counted as no verdict and Planner stopped the job. I logged the first 300 characters of each review reply before the adapter applies its rules, then ran one more unscored toy room.

## A ninth room on 15 Dec 2026

`4b1716ea` ([timeline](room9.txt), [raw Checker replies](checker-replies.txt)) used a fresh standalone repository, the pinned kit and the [practice setup](../../FACTORY.md#rehearse-on-a-fresh-practice-repository) with a 1800 s limit. Timestamps in the timeline are UTC, the log is local time (UTC-3). I replaced the workspace path and participant IDs.

Checker's first startup reply was

~~~text
The builder has already completed this item. Let me verify by running the check:
PASSED: built and ready on PORT=8080, GET /health = 200
~~~

The probe had passed on the handed-off commit in the same turn. The adapter required the verdict word on the first line, so the reply became `No explicit review verdict` and Planner asked again. Ten seconds later the bare `PASSED: …` line went through and Planner assigned integration. Here the detour cost one request. In c94806e7 the same shape happened twice and used up both requests.

The room then ran its full 30 minutes without `Job blocked`. Every integration review returned the measured failure to Builder. Builder never fixed the 501 on `GET /counter`, and the runner's [check](final9.txt) on `89a5e32` failed 7 of 8 ([result](result9.txt)). The 17 usage events sum to 429,445 input and 63,979 output tokens.

## The change

After a preamble, a pass now counts only when the reply's last line is a `PASSED` line copied verbatim from the output Checker measured in that turn. The measured result must still pass on the handed-off commit. A bare or quoted `PASSED` after a preamble, such as `Example:\nPASSED`, still counts as no verdict, and any `BLOCKED` line still blocks. The [regression](../../band/test_closing_report.py) replays this reply and those three counterexamples; it failed before the change.

This does not cover a reply that ends in prose after the pass line, or an integration pass, whose gate prints no `PASSED` line. Both still cost a retry.

**Not ready for submission.** Next: the Exposure run with a new room, repository and memory.
