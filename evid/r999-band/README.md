# R999 live room, 5 Dec 2026 21:27-21:35 BRT (room 1feb9705, opened by band/new_room.py)

Kickoff posted with the Checker's agent key standing in for the person (a one-off script, not kept in band/).

Measured (room.txt, seat-*.log):
- Fresh room and fresh OpenCode session (ses_db73ff6e...): the Planner still wrote mathx.py and test_mathx.py
  itself in its first turn and never @mentioned the Builder (the Builder's room context is empty). So the
  reused session of R983 was not the cause; the Planner seat on poolside/laguna-xs-2.1 ignores "You do not write
  the product".
- Because the "person" was a seat, Planner and Checker answered each other ("All work items complete" /
  "PASSED ...") about once per second until the seats were stopped (~200 text messages in 6 min). A test kickoff
  needs an identity that is not a seat, and a seat must not reply to a bare PASSED/complete acknowledgement.
