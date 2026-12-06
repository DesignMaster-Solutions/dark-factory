# R1024 live rooms, 6 Dec 2026 16:17-16:27 BRT: the job is posted by the person

The job now comes from Alan's own BAND identity (personal REST key, vault `band:df-poster`), which creates the room
and adds the three seats (`band/new_room.py`, `band/live.py kickoff`). Until R1022 the Checker's key posted the job.

- this folder (room c907e8f0): the Planner asked the person a question ("are these expected test cases...?") 39 s
  in and stopped. Nobody answered, nothing was built in 7 min, `pytest`: no tests ran. In R1022 the Checker had
  answered in the person's place, which hid this stall. The event rules say the factory runs "with no human
  steering along the way", so a Planner that waits for the person fails the run.
- fix: `mandates/planner.md` step 0 and the last paragraph. The Planner never asks or waits; a command in the job is
  the check, and a second reading or a missing decision becomes an `Assumed:` line.
- `../r1024-band-person2/` (room e1ed1f4c, same job, new mandate): no question, plan with one `Assumed:` line,
  Builder -> Checker BLOCKED -> Builder -> Checker PASSED -> Planner "Job closed" to the person, 76 s, `2 passed`.
  Still open: after the BLOCKED the Builder did items 2 and 3 in one turn.
