# R1035: the verdict ask, live

Live room 82935b4b (same job as R1034): the Checker posted twice with no verdict word at the start; route.py sent
VERDICT_ASK twice (room.txt lines 95 and 103), so the R1034 fix fired live. Both answers carried the real gate line
("PASSED: built and healthy ... GET http://127.0.0.1:8000/health = 200, body ok") under a preamble, which `verdict()`
did not read because it only looked at the first line. After two asks the room stopped without "Job closed".
Repo gate on the product: PASSED with the probe; offline.sh untouched (no tamper.txt).

Change: `verdict()` takes the first line that starts with PASSED or BLOCKED. Test with the room's text, seen red,
then "route ok"; the R1028 echo ("Tests passed: 2 passed", lowercase) still is not a verdict.
