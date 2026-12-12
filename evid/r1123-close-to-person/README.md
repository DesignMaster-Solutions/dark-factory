# R1123: the close goes to the person who has to accept the work

The person who posts the job has to accept what comes back. Mandate step 5 says that, after the last PASSED, the Planner names that person. In the 12 Dec probe the closing line named the Planner instead, so the person never got it.

Rule: https://starfieldlabs.ai/ai-hackathons/dark-factory-hackathon — "A mandate is a seat's standing instruction" and the Planner mandate, step 5: "When Checker posts PASSED for the last item, @mention the person with the list and the verdicts."

Before, last line of `evid/r1121-mandate-sections/room.txt`:

> Both work items completed and verified. All test cases (0, 1, -2, 7) pass for both is_even and is_odd. @Planner

After, the same sentence through `planner_post` (what `models/loop_probe.sh` now writes, and what `band/route.py` posts when the report starts with "Job closed"):

> Both work items completed and verified. All test cases (0, 1, -2, 7) pass for both is_even and is_odd.

A restatement before any Checker PASSED is left unchanged, so a Planner that only repeats the job does not look like a finished close. A handoff that names Builder is left unchanged.

Checked: `python3 band/scope.py test` prints `scope ok` (system Python, no BAND SDK). `band/.venv/bin/python band/route.py` prints `route ok`. The same check was run first with the strip missing and failed on this sentence. `python3 gate/check_mandate.py mandates/*.md` still prints `checked 3 files, 0 findings`.

Limit: the Laguna probe was not run again, and no new BAND Desktop room was exported. The router that records the room is what changed. Kick-off is still 14 Dec 2026, 17:00 UTC; the task was still secret when this was written.
