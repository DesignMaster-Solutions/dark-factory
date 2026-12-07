# R1039: second job shape (query string, computed body) (07/12/2026)

Job: /health = ok and /add?a=2&b=3 = 5, check `sh offline.sh . 30 "http://127.0.0.1:8000/add?a=2&b=3" 5`.

- r1039-add (room 1727569c, before): Job closed, trusted gate PASSED on /add (body 5) and /health (body ok).
  But 17 declined tool calls: Builder guessed /workspace and /app, and tried `cat`/`cp` of app.py from the r1037
  room's tmp directory (declined by OpenCode, so no cross-room copy reached the product).
- r1039-add2 (room 6:19, after seat.py tells each seat its real working directory): 1 declined call, 0 paths to
  /workspace or another room. Product correct (gate PASSED on both URLs) but the room did NOT close: from 06:25
  the Checker posted PASSED on /health while mentioning the Builder, and Builder and Checker bounced
  "Task completed" for 5 minutes without the Planner. Next fix: a Checker PASSED goes to the Planner whatever it mentions,
  and the verdict must be on the item's own check.

One room each; no pass rate claimed.
