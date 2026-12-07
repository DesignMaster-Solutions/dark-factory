# R1030 run 2: Checker seat cannot edit

Room 909e9a1e-51fe-42e0-b0ee-fbcb7564d8d4. Gate: **BLOCKED** ("no Dockerfile in .").
The seat fix was never exercised: the Planner read offline.sh, tried a `shell` tool it does not have, wrote a private
todo list and ended its turn without posting, so Builder and Checker were never called (22 lines, all Planner).
That is the R1029 room-1 failure again, in a different form: of 4 service-job rooms (eb9c459a, f01eb4c6, 5f027082,
909e9a1e), 2 stalled at the Planner before any handoff. The mandate text alone does not hold it.
Next: route.py should give the Planner's silent turn (no text, no handoff yet) one retry with a fixed nudge to post the
list and the `@Builder` line, and the Checker-edit fix needs a room that reaches the Checker.
