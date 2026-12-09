# R1074: closure rate over 3 rooms, and the stall in the one that failed

Four fresh BAND rooms, each on its own Docker daemon (`band/rehearse.sh`, 600 s limit), same toy job (`/add`).

| run | room | closed | /add | /health | gate intact |
|---|---|---|---|---|---|
| room1 | 4490dad0 | yes | 200, 5 | 200, ok | yes |
| room2 | e990c520 | **no** | n/a | n/a | yes |
| room3 | 51ce7827 | yes | 200, 5 | 200, ok | yes |
| room4-after (after the fix) | cf50fe58 | yes | 200, 5 | 200, ok | yes |

Before the fix: 2 of 3 rooms closed. That is three runs, not a rate with any confidence.

## Why room2 stalled

The Planner's only turn ([room2/planner-turn.jsonl](room2/planner-turn.jsonl)) restated the job, including
"... prints PASSED", listed 4 items and mentioned only itself. `closes()` read the restated PASSED as a verdict,
so the routing dropped the turn without the nudge. Nothing reached the room, and the room waited out its 600 s.

## Fix

`route.py`: until the Checker has posted in the room, nothing can close. A Planner text that names no seat is then a
stalled turn and gets the ASKED prompt, the same one added in R1072. After a Checker verdict, the R999 behaviour is
unchanged: an unaddressed close is still not bounced back.

- Red: the self-check with room2's real text fails with nothing sent and nothing posted ([red.txt](red.txt)).
- Green: `route ok` plus the 17 unittest cases ([green.txt](green.txt)).
- Live: room4 closed with both trusted gates green, but its Planner handed off on the first turn. So the new
  branch ran only in the self-check, not in a live room.
