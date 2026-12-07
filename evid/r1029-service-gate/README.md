# R1029: first live room with a service job (the event's submission shape)

Job (via `DF_JOB`, band/live.py): build an HTTP service answering GET /health with 200 "ok", from a Dockerfile on
python:3.12-slim, standard library only. Check: `sh offline.sh .` prints PASSED (gate/offline.sh copied into the workspace).

Room eb9c459a-b136-472c-aa92-e2eba96297e3. Result: **BLOCKED** (`final_gate.txt`: "BLOCKED: no Dockerfile in .").

What happened (room.txt): the Planner never handed off. It wrote "I don't have file write or bash execution tools
available in this environment", posted draft app.py and Dockerfile contents itself (HEALTHCHECK with curl, which
python:3.12-slim lacks, port 80), and asked the person to create the files. Builder and Checker were never called.
With the function-shaped jobs of R1012 to R1028 the Planner always posted the `@Builder` line; the service shape
pulled it into implementing.

Fix tried next: mandates/planner.md now says it needs no tool, Builder writes and runs everything, and it never posts
file contents or asks anyone to create a file. Measured in ../r1029-service-gate2. One room, no rate claimed.
