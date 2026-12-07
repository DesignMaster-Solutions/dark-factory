# R1040: a URL query string is not a question (07/12/2026)

Before (r1039-add2): the Checker's PASSED text contained `/add?a=X&b=Y`; `closes()` treated any `?` as a question,
so `next_seat` sent the PASSED back to the Builder, and Builder and Checker bounced "Task completed" for 5 minutes
(1280 room lines, no close). route.py test written from that text failed first (AssertionError line 228).

Fix: `closes()` counts `?` as a question only when followed by whitespace or end of text. route/scope/gate tests green.

After (room in meta.txt, same /add job): Job closed in ~4 min, 105 room lines, 0 declined calls, 0 other-room paths,
trusted gate PASSED on /add (body 5) and /health (body ok), no tamper.txt. One room only; no pass rate claimed.
