# Can I trust the approval on this commit?

A maintainer needs to see the command that ran on the revision under review. I tested whether the reviewer could send an approval by merely repeating the expected result. The [previous adapter](https://github.com/DesignMaster-Solutions/dark-factory/blob/6a611986f8bc1726a0afa2338578f44423215480/band/route.py) forwarded it. The [regression](../../band/test_closing_report.py) now expects a request for evidence. The [original failure](baseline.txt) came from an isolated copy with the new test added.

## A real rejection

I ran the unscored toy track on 15 December 2026 with three OpenCode seats on BAND. In room `1bb29924`, Builder posted `2373cb0`. Checker independently read the full revision and confirmed HTTP 200 at 04:54:12 UTC. At 04:54:42 it rejected the shortened identifier and sent the entire assignment back. Two seconds later Builder read the full revision. The [message extract](return.txt) and [event timeline](first-room.txt) show those steps. The timeline counts exact copies of the practice specification and full revision IDs in the messages.

Both seats also ran integration during startup. Checker's [early run](early-check.json) passed 4 of 8 checks. Builder changed the reset behavior and [passed 7 of 8](repair-attempt.json) on `4981d73`. Builder attempted to read logs outside the job directory. Those reads were denied. I stopped the room during development. The service still lacked the requested run instructions and there was no final approval.

## Repeating the measurement

I cloned the local practice repository at `4981d73` and copied the new check wrappers into the root. I left the stage files unchanged. The [output](replay.txt) covers three calls in order.

1. Readiness blocked on the missing run instructions.
2. With the seat limited to startup, the integration command stopped before creating a harness output directory.
3. With final scope, the isolated harness [reproduced 7 of 8](replay.json) on the same full revision and suite digest. The read in the increment case returned 501. The partial stage claim came with exit 1.

The final call was my measurement. I changed scope in the disposable copy to exercise both paths. That check did not originate from a reviewer in a room. The product commits belong to local practice repositories. The [participant guide](https://github.com/band-ai/starfield-buildathon-2026/blob/main/docs/participant-guide.md#agent-teamwork-evidence) requires the full history and room for the actual entry.

## Separating startup from integration

I started room `82f5fbbb` with the scope check and run-instruction requirement. Builder committed a nonempty `RUN.md`. At 04:58:35 UTC Checker read the full revision `66be9d6`, got HTTP 200 and [reported the measured result](startup-verdict.txt). The [timeline](second-room.txt) places the final assignment seven seconds after that verdict. The first integration check followed three seconds later. It [passed 7 of 8](integration.json). Builder looked for the test file outside its repository and access was denied. I stopped the rehearsal. Neither a successful handoff nor a working readiness endpoint proves the service meets its specification.

### Which request failed?

The failure summary said the service returned 501 for a read. I changed the wrapper to include the HTTP reason from the current suite and omit the test file location. On an [isolated replay](diagnosis.json) of the very same revision, the [reason](diagnosis.txt) was `Unsupported method ('{}GET')`.

I checked that observation separately using the [published practice requirements](https://github.com/band-ai/starfield-buildathon-2026/blob/main/challenges/toy/spec/stage-1.md). They allow an empty increment body and an empty JSON object. I built the archived service with Docker networking disabled during the build and used a client container on an internal network. I sent an increment followed by a read, either opening a new connection or keeping the same one. I compared every successful read to the number returned by the increment.

| Increment body | Read on new connection | Read on same connection |
| --- | --- | --- |
| Empty | 200 | 200 |
| `{}` | 200 | 501 |

All four increments returned 200. The [client output](http-control.txt) shows that only one of the four reads failed. I found the increment handler left the request body unread. The extra bytes reached the next request on that connection. This is a practice diagnosis. I did not edit the product, encode that case in a mandate or send the diagnosis to a seat. The wrapper passes through HTTP response details across jobs.

## The scope check in a live room

At 05:02:34 UTC in room `8a0643ca`, Checker tried to run integration while assigned startup. The [wrapper stopped it](third-room.txt). The two subsequent reviews ran the readiness command again but neither retrieved the revision in that turn. At 05:03:02 Planner reported the job blocked. The [independent final call](third-check.txt) reproduced the HTTP reason on [another practice revision](third-check.json). Its 7 of 8 came from the runner after the agents stopped.

I updated the adapter to replay Builder's latest handoff to Checker on a retry, with a reminder to retrieve HEAD again. In the [regression](../../band/test_closing_report.py), the original retry asked for the check alone. The revised prompt carries the original assignment once and requests a fresh revision. The two-request limit stays in effect.

## Reproduction and limits

I used the [event kit](https://github.com/band-ai/starfield-buildathon-2026/tree/4c874963df9ac43f06327dd9367e254a2c697dd1) and the [fresh practice setup](../../FACTORY.md#rehearse-on-a-fresh-practice-repository). I set `DF_TIMEOUT_CHECKER=140` seconds. These development rooms used the OpenCode seats and the free hosted model named in the mandates. Where the timelines include token counts, they cover only the captured events. The first two runs ended by operator intervention. The second Checker also had a redundant copy of its review instructions, removed before the next room.

From the factory repository I ran

~~~sh
uv run --project band python -m unittest discover -s band -v
uv run --project band python band/route.py
python3 band/scope.py test
python3 gate/check_mandate.py mandates/*.md
sh gate/test/run.sh
~~~

All [55 tests](regressions.txt) passed. The route and scope self-checks passed, the mandate checker reported zero findings on three files, and the container checks passed. The [official Exposure check](official-check.txt) still exits 1 on this development repository. A fresh scored run must supply the stage and the original room export. These excerpts and practice results cannot satisfy those requirements.
