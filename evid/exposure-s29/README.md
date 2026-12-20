# Exposure run 29

Opened 2026-12-20 18:10 (SP), after the stage 2 submission, to try stage 3. Ended "Job blocked" after 6 min in stage 1.

The startup item was built and committed. On its first turn the Checker ran the probe on HEAD and it passed
(`PASSED: built and ready on PORT=8080, GET /health = 200`), but the reply was a narration with no leading verdict
and no closing pass line (`stage-1/checker-replies.txt`, cut at 300 characters by the log). On the two re-asks it
ran only `git rev-parse HEAD` and answered `PASSED`, then `PASSES`, without the probe in that turn. All three
became "No explicit review verdict" and the Planner closed the job.

Not changed: a PASSED inside a narration, or a pass measured in an earlier turn, still does not count
(`test_measured_pass_closing_a_preamble_is_the_decision`, from rooms where that text was not a decision).
The log line keeps only 300 characters of the reply, so this run cannot show whether the reply held a decision.

No further run: the submission stays at stage 2 from run 28. Stages passed: none.
