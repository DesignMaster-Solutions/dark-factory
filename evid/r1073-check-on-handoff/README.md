# R1073: the job's check rides on the @Builder line even when the Planner states it above

**Before ([R1072 room 2](../r1072-dind-room2/room.txt), room f73a58b6):** the Planner wrote `Check: \`sh offline.sh ...\`` in
its preface and handed item 1 on an `@Builder` line without it. `with_job_check` looked for the command in the whole
text, found it there and appended nothing; Builder and Checker see only the handoff line (`handoff_only`). The Checker
invented `cd /tmp/tmp.i6plU3DBSq && docker build ...`, OpenCode declined the path, it reported BLOCKED and the room
looped until the time limit (`closed_rc=1`).

**Change (`band/route.py`):** `with_job_check` compares against `handoff_only(text)`, so the check and the job's literal
values are appended unless the handoff line itself already carries them.

**Tests:** new case in the `route.py` self-check fails without the change ([red.txt](red.txt)) and passes with it;
`route ok` plus the 17 unittest cases ([green.txt](green.txt)).

**Real room after the change, [r1073-room](../r1073-room/room.txt), room 2b33b163, dedicated Docker daemon:** the handoff
carried the job's exact check, the Checker ran it and posted PASSED twice, the Planner wrote `Job closed`, and the
trusted gates passed: `closed_rc=0 add_rc=0 health_rc=0 integrity_rc=0` ([result](../r1073-room/result.txt)).
No `df-dind-*` container left on the host. One room; no rate measured.
