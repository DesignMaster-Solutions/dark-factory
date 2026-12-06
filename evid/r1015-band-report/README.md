# R1015 live rooms, 6 Dec 2026 05:29-05:47 BRT (7d4265b7, then a20b0b79 in ../r1015-band-report2)

Why the person got no closing report in R1014: the Planner did answer the last PASSED (13 output tokens), but
route.py's R999 guard drops any unaddressed text that reads as closing, and the Planner named no seat. The log shows
no "delivering fallback" for that turn, unlike every other turn. Fix (route.py, self-check `route ok`): a Planner reply
that names no seat after the last Checker PASSED goes to the job poster, with the Checker's verdicts appended
(closing_report). The live proof of the report is still open:
- 7d4265b7: closed with PASSED, but the seats ran on the old code (the fix was written after this run).
- a20b0b79 (r1015-band-report2): on start the seats answered the backlog of 5 old test rooms (95 posts in about
  5 min: 33 Planner, 15 Builder, 47 Checker), and the free NIM quota answered 429 before the new room closed.
  Fix: `live.py leave <room>` after every test room. Run on the 7 test rooms: Builder and Checker removed from all
  seven; the Planner left 3, and the API refused for the 4 it created (it owns them).
