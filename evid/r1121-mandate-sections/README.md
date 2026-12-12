# R1121 (12 Dec 2026): mandates in the four sections the organisers' tutorial checks

Rule: the event page disqualifies "a mandate that names task-specific detail". The organisers' mandate tutorial
(starfieldlabs.ai/ai-tutorials/write-agent-mandate-ai-hackathon-team) describes `check_mandate.py`: endpoint paths,
HTTP status codes, field names in code, superlatives, and the four exact headings. Its source is not published, so
`gate/check_mandate.py` rebuilds it from that description (self-test: `python3 gate/check_mandate.py --self-test`).

- Before (`check-before.txt`, mandates `*-before.md`): 19 findings, exit 1. No section headings in any mandate;
  the Builder still named `mathx.py`, `app.py` and `/app` from a rehearsal job; Planner and Builder named the gate
  script; Planner said "plainest".
- After (`check-after.txt`): `checked 3 files, 0 findings`, exit 0. Same rules, moved into Owns / Picks up work /
  Passes work on / Says no when; rehearsal names replaced by "a bare file name", "the gate script the job ships".
- Behaviour after the change (`room.txt`, `meta.txt`, `models/loop_probe.sh`, Laguna XS 2.1 on the free NVIDIA API):
  the loop closed in 9 turns. Planner split 2 items, Checker posted BLOCKED once (no `is_odd` case), Builder added it,
  PASSED, Planner marked both items done. Not fixed here: the closing message names @Planner instead of the person.
- `band` unit tests: 17 passed. One probe run, not a rate.
