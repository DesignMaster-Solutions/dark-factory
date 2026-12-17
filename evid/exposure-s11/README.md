# Exposure run 11, 16 Dec 2026

Room `08cbee04` ([timeline](room.txt), UTC, tool events removed). First run with whole quarters in the check. It opened at 17:26 local time (UTC-3) and ended at 21:29 without a pass: the room used its full four hours. Our own rerun of the check agreed: [all 8 sample tests passed, all three quarters broke a rule](final_gate.txt).

Usage, from the `Token usage` events in the room: Planner 16,074 in / 528 out (3 events), Builder 1,403,215 / 260,896 (9), Checker 561,667 / 46,925 (9).

## What the gate did right

The run 10 service passed the same sample and was accepted. This one was refused, and the refusal was correct. A deployment that moves from one affected version to another affected version keeps its exposure and the day it opened. The service restarted that day on every version change.

## What the factory did wrong

- **The refusal showed two dates and no events.** The Builder moved the day back by one, then forward by one, for more than two hours and 20 commits. Nothing in the message said that the deployment had been exposed before its last scan.
- **OpenCode ended 11 of the 21 checks at 120 seconds.** That is its default when the model leaves the timeout out. The mandate asked for a longer one and the Builder forgot it half of the time. A correct service would not have seen its own pass, because a whole quarter takes longer than that. The killed checks also left 104 service containers running on the host.
- **Quarters ran one after the other.** One full quarter of this service takes minutes, and three in a row would have gone past ten.
- **A refused request was shown without the request.** The Builder guessed the body of one call four times.

## The changes

- A broken quarter now comes with the requests that named the failing row, in order, with any restart. A refused caller comes with the requests that named its token ([quarters.py](../../gate/quarters.py)).
- An OpenCode plugin sets the shell timeout on every call ([bash_timeout.js](../../band/bash_timeout.js)), so the Builder no longer has to remember it.
- Quarters play side by side, and a check that is stopped removes its containers. Each one restarts the service on its own day (1, 20 and 35), so a service that keeps nothing on disk shows it in its first check. This one kept nothing, and its quarters never got far enough to say so.
- The check relays the statement that sent the refused request ([check.sh](../../gate/check.sh)).
- The Builder mandate asks for the state after each request before an edit, and treats a value that was tried and taken back as a sign that the stored state is wrong.

## What I checked before the next run

On the service this room left behind, the new check refuses the three quarters in 40 seconds (1 min 55 s before) with the missing events: a scan on day 0, the advisory on day 2, a new version on day 4. In the real OpenCode, with the same model, a 130 second command finishes.

No real service had ever passed the quarters, so I did not know whether the check could say yes. I repaired a throwaway copy of this service by hand, outside the repository, to find out. It was never shown to the room and is not part of any submission. With the rules repaired and the original plans, every quarter held and the check still refused it: the plans lost 384% of what the starting policy loses. With plans ordered by risk it passed at 50%, in 1 min 54 s.

Regressions, each seen failing first: `test_broken_rule_comes_with_what_the_service_was_told_about_that_row`, `test_refused_caller_comes_with_its_token_and_the_restart`, `test_quarters_play_side_by_side_and_a_killed_check_leaves_no_container` ([test_quarters.py](../../band/test_quarters.py)) and `test_stage_gate_relays_the_full_assertion_message`.
