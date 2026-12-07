# R1042b: a bare Checker PASSED goes back for the gate line (07/12/2026)

Before (r1042-literals): the Checker posted a bare `PASSED` without running offline.sh; the room closed while the trusted
gate said "not healthy after 30s". route.py test from that room failed first (NameError: GATE_ASK), fix in ebcf7b8.

After (room in meta.txt, same /add job, code with R1041 + R1042 fixes): Job closed in 113 room lines; the Checker ran
offline.sh itself and pasted the gate lines (/health ok, /add 5, plus extra sums), so the new ask was not needed in this room
and is proven only by the unit test. Trusted final gate: PASSED on /add (body 5) and /health (body ok), no tamper.

One room only; no pass rate claimed. The 3-room baseline (r1041-rate) was 0/3 closed, 1/3 gate PASSED.
