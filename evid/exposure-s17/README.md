# Exposure run 17 — stage 1 stopped after 6 h 38 min

Opened 2026-12-17 23:16 (SP), stopped by hand at 05:53 on 2026-12-18, 1 h 23 min before the 8 h cap.

- From 01:00 (UTC 04:00) every check failed the same way: `POST /_test/reset` never answered and
  the room saw only `httpx.ReadTimeout: timed out`, with no route.
- The Builder read it as slow serialization and spent 4 h on caches, heaps and async writes
  (65 commits); 14 of its turns hit the 25 min OpenCode limit.
- The call was in the check log (`world_1.py:365` and `plugin.py:179: in _reset`), but the gate
  relayed only lines of the test frame. Fix: `207b764` relays the helper or harness call a
  failing check was waiting on (`Request:` / `In:` lines). Run 18 started at 05:54 with it.

Tokens (input / output): Planner 16,311 / 564 · Builder 5,875,604 / 634,098 · Checker 466,905 / 3,206.

Files: `room.txt.gz` (room, tool calls stripped), `last-check.log` (the check of `b48e015`),
`meta.txt`, `kickoff.txt`, `leave.txt`.
