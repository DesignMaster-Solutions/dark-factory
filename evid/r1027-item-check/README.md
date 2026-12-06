# R1027 live rooms, 6 Dec 2026 20:49-21:00 BRT: Planner cuts items so a check can pass, and gets no subagent

Open from R1024: after a BLOCKED the Builder did items 2 and 3 in one turn. Cause, read in `../r1024-band-person2/room.txt`:
item 1 was "create test_mathx.py" alone, carrying the job's whole check (`pytest` passes). That check cannot pass until
items 2 and 3 exist, so the Checker blocked it and the Builder had to build everything to clear it.

- fix 1: `mandates/planner.md` step 2: each check must be able to pass when its own item is done; a test goes in the
  item with the code it tests, an item whose check needs a later item is merged into it.
- this folder (room 7dfad0d8, fix 1 only): the Planner never handed off. It called `task` with a "general" subagent to
  implement the whole job (a subagent has its own permissions, not the Planner's edit/bash deny), then asked the
  person to run pytest. `pytest`: no tests ran.
- fix 2: `band/seats.sh` gives the Planner server `"task":"deny"` too.
- `../r1027-item-check2/` (room e46688d8, both fixes): no subagent call, no question, one item per Builder turn,
  three PASSED, "Job closed" to the person in 66 s, final `pytest -q`: 2 passed.
  Still open: the Planner put the test file last as its own item (not merged as fix 1 says), its relays after a PASSED
  were addressed to itself, so the Checker handed items 2 and 3 to the Builder; the Checker ran its own snippets on
  items 1-2, not the job's pytest. One run each, so no rate is claimed.
  Also a miss: the job asked for cases 0, 1, -2 and 7; the Builder's test_mathx.py has no 7 and the Checker passed it.
  The Checker mandate has to compare the job's cases against the test file, not just see pytest green.
