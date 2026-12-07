# R1045: the Checker may not edit the judge

Defect (seen in r1044-timeout3): the Checker has bash, ran `sed -i` on the room's copy of
`offline.sh` and then reported PASSED against its own edited judge.

Fix (`band/route.py`): before any Checker post and on a Checker timeout, `restore_gate()`
compares the workspace `offline.sh` with `gate/offline.sh` from the repo. If they differ, the
file is restored and the post is replaced by TAMPER_NOTE to the Planner, which counts as no
verdict; the Planner's next turn asks the Checker again (VERDICT_ASK).

Unit tests (`uv run python band/route.py test`): seen red (NameError GATE) before the fix,
"route ok" after. Cover: tampered judge restored + verdict voided, honest judge untouched,
TAMPER_NOTE-started Planner turn re-asks the Checker.

Live room (this folder, no test knobs): Planner GATE_ASK at room.txt:65, Checker PASSED at :71,
"Job closed" at :79. Trusted final gate PASSED on /add (body 5) and /health (body ok); no
tamper.txt. The tamper path itself was not triggered live (the Checker stayed honest).
One room; no close rate claimed.
