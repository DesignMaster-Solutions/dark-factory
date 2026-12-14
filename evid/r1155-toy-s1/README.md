# R1155: toy stage 1 rehearsal (official harness, unscored track)

Room 3d006d0b, fresh, 3 seats (OpenCode + poolside/laguna-xs-2.1), job = `challenges/toy/spec/stage-1.md` + scaffold.
Run: `DF_JOB=... DF_WS=<toy-result>/stage-1 DF_FINAL=... zsh band/rehearse.sh evid/r1155-toy-s1 900`.

| | official `harness run --track toy --stage 1` |
|---|---|
| before (scaffold only) | 2 passed, 6 failed (official-before.log) |
| after the band | 3 passed, 5 failed (official-after.log) |

Findings:
1. Factory defect, fixed: the Checker wrote `**PASSED**: built ...`; route.py looked for the literal
   `PASSED: built`, asked twice and blocked a job whose gate had passed. route.py now strips `*`
   (self-check case from this room, seen red, then green).
2. Job defect: the room's single check was `GET /counter = {"value": 0}`, which the band met while
   `_test/reset` reads `fixture["counter"]` instead of `value` (band-app.py:93). One GET does not
   cover the spec. Next: the job check given to the band is the official suite itself, run by the Checker.
