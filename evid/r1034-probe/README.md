# R1034: the gate probes the job's endpoint and body

Change 1 (commit 976bc0b): `gate/offline.sh <dir> [wait] [url] [body]` runs a stdlib probe inside the container and
PASSES only on 200 with the exact body. `gate/test/json` (R1033's JSON answer) is BLOCKED; seen red, then green.

Live room 3df5dd43, job check `sh offline.sh . 30 http://127.0.0.1:8000/health ok`: the product in product/ passes the
repo gate (final_gate.txt: `PASSED ... GET http://127.0.0.1:8000/health = 200, body ok`); offline.sh untouched
(no tamper.txt). The room still did not close: the Checker's last post was "Let me verify the current state of the
Dockerfile:" with no verdict, the Planner's "done" text was dropped by the R999 guard, and nothing moved.

Change 2: `closing_report` asks the Checker for the verdict (VERDICT_ASK, at most twice per room) when its last post has
none, instead of returning nothing. `route.py test`: seen red (NameError, then AssertionError), then "route ok".
Not yet exercised live. One room; no pass rate claimed.
