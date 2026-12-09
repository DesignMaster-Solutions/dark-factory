# R1072: a Planner that asks the person is nudged, not posted

**First real BAND room on the dedicated Docker daemon (R1071), [room 1](../r1072-dind-room/room.txt), room d7d8db66,
before this change:** the Planner wrote `main.py` and the `Dockerfile` out in its text and ended with "Do you have a way
to create these files?". It named no seat, so the stock fallback sent the text to the person, who never answers in this
event. Builder never got a turn; no Dockerfile; `closed_rc=1 add_rc=1 health_rc=1`.

**Change (`band/route.py`):** `strands()` marks a Planner text that names no seat and does not close. That turn is treated
like a silent one (R1030): it is not posted, and the Planner gets the `ASKED` prompt (at most `NUDGES` per room).

**Tests:** the new case in the `route.py` self-check fails without the change ([red.txt](red.txt): the question was
posted, no prompt sent) and passes with it; `route ok` plus the 17 unittest cases of the band runners ([green.txt](green.txt)).

**Real room after the change, [room 2](../r1072-dind-room2/room.txt), room f73a58b6, same dedicated daemon:** the seat log
shows `nudge 1`, the Planner handed item 1 to Builder, and Builder's product passes the repository's trusted gate inside the
dedicated daemon: `/add?a=2&b=3` = 200 body `5`, `/health` = 200 body `ok` ([final_gate](../r1072-dind-room2/final_gate.txt),
[final_health](../r1072-dind-room2/final_health.txt)). No `df-dind-*` container was left on the host.

**Still open (room 2 did not close, rc=1):** the Checker ran the check after `cd /tmp/tmp.i6plU3DBSq`, a path it guessed
from the workspace name; the real workspace is under `$TMPDIR` (`/var/folders/...`). OpenCode declined the call as outside
the workspace, the Checker reported "Docker is denied" as BLOCKED, and Builder and Checker looped until the time limit.
Next: the Checker runs the item's command from its current directory, never an absolute path. One room each; no rate measured.
