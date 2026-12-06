# R1022 live rooms, 6 Dec 2026 13:11-13:21 BRT (after 4312664)

- evid/r1022-band-before-trigger-cut (room 9657d3ea): replay cut worked, but the Planner handoff that starts the
  Builder's turn carried the whole list; the Builder built items 1-4 in one turn. Fix: route.py handoff_only cuts the
  triggering Planner message from its last @Builder line (self-check `route ok`).
- this folder (room 1ad7e71f): loop closed, 2 passed, closing report reached the poster. Not a proof of the cut: the
  Planner asked the job poster a question, and the poster is the Checker key (live.py shortcut), so the Checker
  answered and sent the whole plan straight to the Builder. Next: post the job from a non-seat BAND identity.
