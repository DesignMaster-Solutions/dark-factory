# R1033: gate explains HEALTHCHECK mistakes; the judge cannot be forged

Change 1 (commit 90b7011): `gate/offline.sh` prints `healthcheck:` and `fix:` lines when the container never turns
healthy (options after CMD, curl/wget on a slim image). `gate/test/hcorder` reproduces R1032's Dockerfile; the
self-test was seen red ("hcorder not explained") and then green. Builder mandate: every command must return.

Live room 668dcdea found a worse hole: Planner's item 1 was "Write `offline.sh`", and Builder overwrote the
judge with a script that checks `docker --version` and prints PASSED (kept as product/offline.sh.forged).
The room's final_gate.txt "PASSED" is that forgery. The product (product/) serves JSON `{"status": "healthy"}`
on port 5000, not the job's body `ok`. The real gate also says PASSED ("still running, no HEALTHCHECK declared")
because it cannot probe a port it does not know.

Change 2: Planner and Builder mandates say offline.sh is the judge and never an item; run.sh now judges with
`../gate/offline.sh` and writes tamper.txt when the workspace copy differs.
Open: the gate must probe the job's endpoint and body, not only "still running". One room; no pass rate claimed.
