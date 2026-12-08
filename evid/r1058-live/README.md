# R1058: rehearsal failures must stay failures

This is preparation for the [Dark Factory Hackathon](https://starfieldlabs.ai/ai-hackathons/dark-factory-hackathon), not the submitted run. Rules checked on 8 December 2026 permit designing the band before kick-off; the submitted run must start at kick-off (14 December, 17:00 UTC). Submission closes 21 December, 17:00 UTC.

## Gap and change

The R1057 three-room wrapper always wrote `: fim rc=0`, even if a child script failed or a room script was missing. The actual archive only has room scripts 1 and 2. Two regression cases reproduced that false success before the fix. The wrapper now retains a child failure and rejects a missing script. Historical room outputs have not been rerun or changed.

For new measurements, use `zsh band/rehearse.sh /absolute/new/output/directory 420`. It refuses an existing output directory, creates a fresh room and workspace, imposes time limits, stops its seats, leaves the room, and returns success only if the room closes, the workspace gate remains intact, and the repository's trusted gate independently verifies **both** `/add` (HTTP 200, exact body `5`) and `/health` (HTTP 200, exact body `ok`) without container network access. A good product with an unclosed room remains a failed rehearsal.

## Reproducible runner checks

```sh
python3 -m unittest discover -s band -p 'test_rehears*.py' -v
uv run --project band python band/route.py
```

Nine runner tests pass. Three execute the real batch wrapper with disposable child scripts; six execute the real single-room shell entry point with isolated BAND/Docker substitutes. These cover missing/failed rooms, successful closure, a failed endpoint even when the other endpoint passes, timeout despite passing gates, refusal to reuse old evidence, and a removal error printed by `live.py` despite its exit code being zero. Any reported removal error conservatively fails the run and remains in `leave.txt` for inspection. They do not prove an LLM or BAND succeeds. The routing self-check prints `route ok`.

## Live rehearsal records

Room 1 (`2d44ab79-cc40-484c-a9b4-56f8c1ebfe9a`) is **excluded from any completion count**: its shell source was edited while it was running, causing an `unmatched quote` error after the independent gates. Both endpoint gates passed, the room posted `Job closed` at 09:26:47 UTC, and all three participants were removed, but the runner correctly ended with `: fim rc=1`. This is an invalid measurement of the final runner, not a successful run. Its logs remain under `1/`, including the error in `runner-output.txt`.

Later rooms preserve their exact runner in `runner.sh`, and its source stays unchanged for their duration.

Room 2 (`48df6644-bb8f-4f4c-8dc4-65fbf9d9bec5`) completed with exit **0**. The person posted the job at 09:28:43 UTC and Planner closed it at 09:31:30 (167 seconds). `2/final_gate.txt` and `2/final_health.txt` independently confirm HTTP 200 and exact bodies `5` and `ok`. `2/result.txt` has all four status codes zero; `2/leave.txt` confirms removal of all three seats. The generated Dockerfile and service are preserved in `2/product/`. The final Planner summary is terse; this is evidence of closure and those two tested endpoints, not proof of a well-presented jury report.

Room 3 (`1a5ad630-4011-480e-a93a-b9518b422383`) ended with exit **1** after the configured 420-second polling window. Both independent HTTP gates passed and the workspace gate was intact, but the room did not close: `3/result.txt` records `closed_rc=1 add_rc=0 health_rc=0 integrity_rc=0`. Planner repeatedly read `app.py` and `Dockerfile` after Checker's passing output rather than issuing the final report. All three participants were removed (`3/leave.txt`), and the product is saved in `3/product/`.

**Observed count: one completed rehearsal out of two valid runs of the frozen runner; one earlier run excluded.** Both valid runs used the same unforced toy job and runner SHA-256 `0e40c04c418e7945acf892a2bc5f2155d578016da25ba2123e1c0e03685869bd`. This does not estimate future reliability or test the Builder-timeout recovery branch directly. Next engineering gap: Planner must stop rereading a completed item and deliver its closing report. The truthful nonzero result in room 3 is the live evidence that endpoint success alone no longer counts as rehearsal success.

## Submission readiness audit

**Not ready for final submission.** The official task and scoring weights are not released yet. The kick-off run, BAND Desktop export and room-recording video are still required. This rehearsal cannot substitute for those artifacts. Small-model prize eligibility is not confirmed; no improvement in judge score, success probability or revenue is claimed.

Claim/evidence boundary: the runner tests establish failure propagation and isolation. Live room exports and independent gate results establish only what happened in their named rehearsal. A small sample is not a reliability estimate. Payment history for this event has not been verified; the advertised prizes do not establish a payment or expected revenue.

Host isolation limitation: room 1's Checker also inspected and stopped the pre-existing local test container `df-offline-154`. A fresh workspace and `--network none` do not isolate the shared Docker daemon. That excluded run must not be presented as evidence of host-resource isolation; use a dedicated daemon for broader autonomous trials.
