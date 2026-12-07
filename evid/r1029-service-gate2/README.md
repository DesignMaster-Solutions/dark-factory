# R1029 run 2: same service job, Planner told it needs no tools

Change since ../r1029-service-gate: mandates/planner.md says Builder writes and runs everything, and the Planner never
posts file contents, never says it lacks tools, never asks anyone to create a file.

Room f01eb4c6-af0d-4ad1-bb95-5c5f3cfe8fa2. Result: **PASSED** (`final_gate.txt`: "PASSED: built and healthy with
--network none after 5s"). Planner handed to Builder, Builder wrote main.py and Dockerfile (kept in product/), Checker
ran `./offline.sh . 30` itself and posted PASSED, Planner closed the job. About 6 minutes.

Honest gaps the gate did not catch (product/):
- Dockerfile is `FROM python:3.11-slim`; the job said python:3.12-slim.
- GET /health answers `{"status": "ok"}` as JSON; the job said body `ok`.
The Checker ran only the stated check, as its mandate says, and the gate only proves build + healthy offline. Next:
make the Checker hold the product to every literal value in the job (base image, body), not only the check command.
One room, no rate claimed.
