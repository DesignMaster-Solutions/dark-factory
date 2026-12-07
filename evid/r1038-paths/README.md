# R1038: Builder writes relative paths, Checker stays in its room (07/12/2026)

Before (r1037, room 5a61c34f): Builder wrote `/app/app.py` (the container WORKDIR), OpenCode rejected the external path twice,
and the Checker ran `find /private/var/folders -name app.py`, listing other rooms' products.

Fix (mandates only): builder.md says `/app` and any WORKDIR are container paths, `app.py` is `./app.py`;
checker.md says look only in the current directory, a file from another directory is not evidence.

After (room f661176a): every write used `./Dockerfile` / `./server.py`, 0 rejected permissions, 0 `find /`,
"Job closed" at room.txt line 75, trusted gate PASSED (200, body ok), no tamper.txt.

One room only; no pass rate claimed. Note: this run's Dockerfile had no HEALTHCHECK (gate waited 30s and passed on "running").
