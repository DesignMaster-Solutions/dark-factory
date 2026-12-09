# R1071: each rehearsal gets its own Docker daemon

**Gap (R1058, room 1):** the Checker inspected and stopped `df-offline-154`, an unrelated container on the
shared Docker Desktop daemon of the rehearsal machine. That daemon also holds other projects' containers
(121 at the time of this test). A fresh workspace and `--network none` did not isolate it.

**Change:** `band/rehearse.sh` now starts a `docker:dind` container per run (`df-dind-<pid>`, port bound to
127.0.0.1 only), exports `DOCKER_HOST` to it before the seats start, so the three seats and both trusted gates
build and run on that daemon, and removes it (`docker rm -fv` on the host daemon) on every exit. If the daemon
never answers, the run fails before any BAND room is created.

**Tests:** two new cases in `band/test_rehearse.py` (seats and gates see only the dedicated `DOCKER_HOST`, the
daemon is removed last; a dead daemon fails before `new_room.py`). Without the change: 2 failures
([red.txt](red.txt)). With it: 8/8 pass ([green.txt](green.txt)).

**Real run without BAND ([real.txt](real.txt)):** `docker:dind` 29.10.1 on Docker Desktop 29.9.2.
The dedicated daemon listed 0 containers while the host had 121 (none of the host's names visible). The trusted
gate built room 2's product from R1058 (`evid/r1058-live/2/product`) inside it: `/add?a=2&b=3` = 200 body `5`,
`/health` = 200 body `ok`. Afterwards no `df-dind-*` container remained on the host (the last line of
real.txt that says "Cannot connect" is the test script querying the already-removed daemon).

**Limits:** no BAND room was run in this round. An agent that names the host socket by its path still reaches
the host daemon: this removes the default path, not a sandbox. A VM per run would.
