# Exposure run 30

Opened 2026-12-21 12:00 (SP) after the deadline moved to 22 Dec 17:00 UTC, to try stage 3. Same factory and models as
run 28. Ended 2026-12-22 01:22 in stage 2. Times are SP; `stage-2/checker-replies.txt` is in UTC (SP + 3 h).

## Stage 1: passed the final gate, the room never closed

The final gate accepted `c2d9264`: every rule kept, loss 55.5%, 50.5% and 54.8%, 53.6% on average
(`stage-1/final_gate.txt`). The Checker measured the same pass at 13:14, but its turn then failed on a BAND error at
13:17 (`Internal error while processing message`) and the verdict never reached the room. Nobody spoke again until
the 8 h cap at 20:01, so about 6 h 45 min were lost.

Room `96bb30aa-495e-45c4-b634-5c7d2e0957e5`. Tokens (input / output): Planner 40,680 / 315 · Builder 588,025 / 103,547 ·
Checker 94,110 / 3,558.

## Stage 2: not passed

The last commit is `e35d641` (21:43). The service passes the shipped checks for stage 2, but in all three quarters
and in the stage 1 import its plans put a deployment outside its windows (`stage-2/final_gate.txt`). The gate caught it.

From about 21:53 the check could not reach Docker (`Cannot connect to the Docker daemon`, exit 3). Checker and Builder
repeated the same BLOCKED and the same commit to each other until 22:40. When Docker answered again (23:46) the check
measured the window failure, exit 1, three times, and the Builder answered each with the unchanged commit. The Planner
closed the job at 01:18 after two replies without a verdict. What stopped Docker was not established.

Room `c5c44250-f914-4a4e-8599-4425e133e29c`. Tokens (input / output): Planner 78,724 / 482 · Builder 2,071,936 / 240,170 ·
Checker 1,939,025 / 92,207.

Not changed in the factory. The submission stays at stages 1 and 2 from run 28. Stages passed: 1.
