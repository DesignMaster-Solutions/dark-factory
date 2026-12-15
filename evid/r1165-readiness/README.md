# Can a teammate start the committed service?

A maintainer can see HTTP 200 on the build machine and still receive a checkout with no run instructions. I reproduced that failure with the [previous readiness check](https://github.com/DesignMaster-Solutions/dark-factory/blob/40bb8401174e786e224fc48bd6d031fb00fc52c7/gate/offline.sh). The dispatcher required a RUN.md. I put it in the stage directory and left it out of Git.

## One change at a time

Run `sh evid/r1165-readiness/replay.sh` from a full clone with Docker. The [script](replay.sh) uses the small [HTTP fixture](../../gate/test/ok/app.py). It creates a temporary repository, builds without network access and probes the running service on an internal network. The [captured run](replay.txt) shows four decisions.

| Caller and check | Run instructions | Outcome |
| --- | --- | --- |
| Checker, previous script | Only on disk | HTTP 200 accepted |
| Checker, revised script | Only on disk, same HEAD | Blocked before build |
| Builder, revised script | Only on disk, same HEAD | Local probe returned HTTP 200 |
| Checker, revised script | Committed, same service source | Revision printed and HTTP 200 accepted |

The two checks of the working tree can catch a commit or edit made during the probe. They miss edits undone between checks. File presence and a health response cannot establish that the instructions work. The reviewer still has to inspect them.

## Why one review stopped

On 15 December 2026 I ran the unscored toy service in BAND room `6734f4ef` with the previous factory. The [selected events](first.txt) show Builder posted only seven characters of its revision. Checker used a change to the current directory before its commands and joined the status and revision reads. My adapter discarded both the successful probe and the full revision. Each retry read only the revision. Planner stopped after two requests.

The [participant guide](https://github.com/band-ai/starfield-buildathon-2026/blob/main/docs/participant-guide.md#build-and-check-each-stage) requires the full committed revision and independent checks. The adapter now recognizes that literal directory prefix on simple absolute paths, and the exact pair of Git commands if their combined output is a single revision. A shortened handoff goes back to Builder when Checker supplies the required evidence. In the [adapter regression](../../band/test_closing_report.py) I used the command forms from this room with the revised probe output. Changing directory elsewhere, inserting another command or returning dirty status alongside the revision cannot establish a pass.

The runner's [separate check](first-check.txt) on [e839406](first-check.json) passed 7 of 8 toy tests. A read returned HTTP 501. No seat approved integration. The timestamps in these extracts are UTC. I replaced the workspace path, omitted participant IDs and kept selected commands, tool results, handoffs and usage events. A command in the timeline records an attempt. Only an accompanying result establishes its outcome.

## What changed in a second room?

In fresh practice room `2a11cfc2`, Builder handed off all 40 characters of `9b65f90`. The [first probe](second.txt) at 06:25:52 UTC returned HTTP 200 and a revision, but Checker had skipped its independent Git read. The adapter withheld the approval. Planner requested another verdict. Checker read HEAD at 06:25:57, reran the probe and approved the identical revision at 06:26:01. Planner assigned integration four seconds later.

The [first integration run](second-start.json) and [Builder's second revision](second-retry.json) each passed 7 of 8 toy tests with the same suite digest. Both checks returned exit 1. The 501 response persisted. Builder repeatedly tried to run Git in the parent directory. In the captured events, all 37 attempts at that parent-directory status command were denied. I kept the policy in place. After the time limit the runner independently [retested the last revision](second-final.json) and [reproduced the failure](second-final.txt).

## Which instructions did the seats receive?

The [submission layout](https://github.com/band-ai/starfield-buildathon-2026/blob/main/docs/participant-guide.md#the-repository-you-submit) ties each mandate filename to its BAND display name. The [kit](https://github.com/band-ai/starfield-buildathon-2026/blob/4c874963df9ac43f06327dd9367e254a2c697dd1/harness/check.py#L408-L425) ignores punctuation and case. It keeps the letters DF. I had dropped those letters from every filename. The full offline check skipped this comparison because the development repository has no official room download.

I ran [the comparison](compare.py) with the three names from our [recorded departures](../official-s1/leave.txt) in place of the room loader. It reported [three missing names](names-before.txt) on the previous tree and [none](names-after.txt) with the renamed files. To repeat this isolated test from the factory root with the pinned kit set as DF_KIT, run

~~~sh
PYTHONPATH="$DF_KIT" "$DF_KIT/.venv/bin/python" evid/r1165-readiness/compare.py
~~~

I also moved the launcher's standing instructions for message delivery and directory scope into the three files. The [launcher test](../../band/test_mandates.py) intercepts agent startup before it connects to BAND. It compares each configured prompt to its published file with just the directory filled in. The [previous filenames failed](mandate-red.txt). The two practice rooms here predate this rename. They tested the review process. The actual scored room still needs its own unchanged download and a full check.

## Reproduction and limits

I used the [practice setup](../../FACTORY.md#rehearse-on-a-fresh-practice-repository) with separate repositories, the pinned event kit and a 140-second Checker turn limit. I set the room limits to 420 and 315 seconds respectively. The [first room](first.txt) closed as blocked. The second room reached its limit without an integration verdict. Both were development runs. Neither is a submission.

I ran these commands in the development repository. The [failure excerpts](red.txt) show the missing revision checks and routing failures. The [final results](checks.txt) include the 59-test suite and the container checks.

~~~sh
uv run --project band python -m unittest discover -s band -v
uv run --project band python band/route.py
python3 band/scope.py test
python3 gate/check_mandate.py mandates/*.md
sh gate/test/run.sh
~~~

**Not ready for submission.** The [full offline check](official-check.txt) still reports a missing stage 1 and room download. I need a fresh autonomous Exposure run, the original room export, the usage report, the completed presentation and a video showing the handoff and result.
