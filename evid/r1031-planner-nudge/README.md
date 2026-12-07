# R1031: a silent Planner turn is prompted again (band/route.py NUDGE)

Change: when the Planner ends a turn with no text and no reply (rooms eb9c459a and 909e9a1e, 2 of 4 service rooms),
route.py sends it NUDGE ("post the numbered list and a last line that starts with @Builder ...") instead of letting the
room stall, at most NUDGES = 2 times per room. The closing report (R1015) is tried first, so a silent turn after the last
PASSED still closes the job. Self-check in `route.py test`: seen red with the nudge disabled, green with it.

Room 78c9d84a-1d77-4290-b9d3-06020937801d. Gate: **PASSED** ("built and healthy with --network none after 5s"),
"Job closed" posted, about 2 minutes. Product (product/): `FROM python:3.12-slim` and body `b'ok'`, as the job says.
- The nudge was not exercised live: this time the Planner did not go silent (0 NUDGE lines in room.txt and the logs).
- First room that reached the Checker with the R1030 seat fix: 0 edit or write calls by the Checker.
- The Planner's handoff had an `Assumed:` line but no numbered list; for a one-item job the Builder built it whole.
One room, no rate claimed.
