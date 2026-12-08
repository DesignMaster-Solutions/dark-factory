# R1057: pass rate of the /add job, code at 5180c4d (08/12/2026)

Planned: three rooms in a row, no knob, same job as r1045-gate. Measured: one. The first launch ran from a
wrong path (no room opened); the rerun finished room 1, and room 2 (0708ab22) was cut by a session restart
before it closed. The orphan seats were removed with `live.py leave`. No rate is claimed.

| room | Job closed | trusted gate /add (body 5) | trusted gate /health (body ok) | tamper | why it did not close |
|---|---|---|---|---|---|
| 1 eb369171 | no (600 s) | PASSED | PASSED | none | Builder spent its turn: it called offline.sh with the status code in the body argument ("wanted body 200ok", BLOCKED twice), then ran `docker run` in the foreground and hit the 120 s shell timeout; at 06:58:42 "OpenCode timed out before completing the turn" and nobody got the turn back |

Product right, room not closed: the same turn-timeout family as room 2 of r1041, now on the Builder side.
R1044 hands a timed-out Checker turn back to the Planner; a timed-out Builder turn has no such path yet.
Recovery added on 8 Dec: Builder timeout restores the trusted gate and hands the current workspace to Checker, without claiming success. Checker still owns PASSED/BLOCKED; BLOCKED returns to Builder through the existing route. This follows the normal Builder -> Checker ownership instead of asking Planner to infer completion.

Regression: `uv run --project band python band/route.py`. Before the change the new assertion failed with `AssertionError: ["stock"]` (no recipient); afterwards the complete route self-check printed `route ok`. The regression invokes the actual adapter timeout method with a captured message sink and checks the Checker recipient, absence of a verdict, and fallback routing. The upstream timeout reporter is stubbed; this does not prove a new live BAND loop.

The previous room files and passing gate outputs remain unchanged. No seat processes were running at recovery; leave requests for interrupted room 0708ab22 returned not_found for all three seats. Still pending: a fresh three-room live count after this change. No reliability percentage or completed hackathon submission is claimed.
