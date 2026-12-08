# R1057: pass rate of the /add job, code at 5180c4d (08/12/2026)

Planned: three rooms in a row, no knob, same job as r1045-gate. Measured: one. The first launch ran from a
wrong path (no room opened); the rerun finished room 1, and room 2 (0708ab22) was cut by a session restart
before it closed. The orphan seats were removed with `live.py leave`. No rate is claimed.

| room | Job closed | trusted gate /add (body 5) | trusted gate /health (body ok) | tamper | why it did not close |
|---|---|---|---|---|---|
| 1 eb369171 | no (600 s) | PASSED | PASSED | none | Builder spent its turn: it called offline.sh with the status code in the body argument ("wanted body 200ok", BLOCKED twice), then ran `docker run` in the foreground and hit the 120 s shell timeout; at 06:58:42 "OpenCode timed out before completing the turn" and nobody got the turn back |

Product right, room not closed: the same turn-timeout family as room 2 of r1041, now on the Builder side.
R1044 hands a timed-out Checker turn back to the Planner; a timed-out Builder turn has no such path yet.
Next: Builder timeout -> note to the Planner (same pattern as TIMEOUT_NOTE), then the 3-room count.
