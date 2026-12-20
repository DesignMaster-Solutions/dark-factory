# Factory

Three coding-agent seats. They share one BAND room. A person posts a job. The seats plan it, build it, and check it. The person sees the verdicts and does not steer the steps in between.

Each dispatch includes the full specification for the current stage. Planner reads only the dispatch and room history, so a file path by itself is insufficient. The mandates stay generic across stages.

## Crew

| Seat | Owns | Does not own |
| --- | --- | --- |
| Planner | Splitting the job into ordered work items and handing the next open item to Builder | Writing the product, declaring an item done |
| Builder | Implementing the one item Planner just sent | Planning the next item, declaring it done |
| Checker | PASSED or BLOCKED, from a check the job itself states | Implementing, replanning |

Each seat is its own participant. One process that switches persona does not count.

Checker, measured 4 Dec 2026: as a one-word reply the local Qwen2.5-Coder-1.5B separated a bug the 0.5B missed, but as an OpenCode seat it never ran pytest and wrote a made-up passing log for buggy code. Checker seat for kick-off: `poolside/laguna-xs-2.1` on the NVIDIA API Catalog, which ran pytest and answered BLOCKED on the bug (6 s) and PASSED on the fix (4 s). Builder, measured the same day: `openai/gpt-oss-20b` on the Groq free tier, about one second for a passing item where the local 3B needed minutes, as a direct API call. As a BAND seat it fails: BAND runs a coding agent (OpenCode here), and every OpenCode request was 8,007 to 9,332 tokens against the free tier limit of 8,000 tokens per minute, so Groq free is out for the seat. Builder seat, measured the same evening: `poolside/laguna-xs-2.1` (33B total, 3B active per token, OpenMDW-1.1) on the NVIDIA API Catalog free endpoint, run by OpenCode. The same item as files plus a pytest file: 3 agent steps, 3 tests passed, 47 s end to end. Whether 3B active counts as "small" for the small-model track is asked of the organizers and not answered yet; if it does not, the fallback is a smaller model behind the same seat config. Planner seat, measured the same night on the same config: with the mandate as it was, it dropped cases from the stated check and, on a job with no check, invented a plan and sent Builder to work in 1 of 2 runs. The 4 Dec mandate copied the check into every item and asked for a missing check before any plan (the current mandate instead records an assumption): 5 of 5 runs kept every case and 3 of 3 asked and stopped. The handoff to Builder was missing in 2 of 5 runs; with list and handoff merged into one message it went to 6 of 6. Full loop, measured 5 Dec 2026 with `models/loop_probe.sh` (the three seats on one workspace, each reply routed to the seat named by its last @mention, standing in for the BAND room): 7 turns, about 35 s, Planner -> Builder -> Checker PASSED -> Planner -> Builder -> Checker PASSED -> Planner to the person, no stall, no skipped Checker; `python3 -m pytest -q` run afterwards outside the agents on the files they wrote: 8 passed. Room and files in `evid/r976-loop/`. Detail and the commands are in `models/README.md`. No API key lives in this repo.

### Matching the room to the published files

I used the display names from [BAND's participant records](evid/official-s1/leave.txt) to run the event kit's file comparison in isolation. [All three names failed before the rename and all three matched afterwards](evid/r1165-readiness/README.md#which-instructions-did-the-seats-receive). The full check skips this comparison until a room download exists.

| BAND display name | File loaded by the launcher |
| --- | --- |
| DF Planner | [df-planner.md](mandates/df-planner.md) |
| DF Builder | [df-builder.md](mandates/df-builder.md) |
| DF Checker | [df-checker.md](mandates/df-checker.md) |

The [launcher](band/seat.py) reads the corresponding file as its custom instructions. For Builder and Checker it replaces `{{workspace}}` with the absolute result directory. The routing adapter handles retries and delivery. Keep the same display names when reproducing this setup. If they change, match the filenames and launcher to the new names before dispatch.

## Who talks to whom

- The human @mentions Planner with the job, once.
- Planner @mentions Builder with one open item.
- Builder @mentions Checker with the change and the check output. Builder does not @mention Planner.
- Checker @mentions Builder on BLOCKED, and Planner on PASSED. Checker does not @mention both.
- Planner reports the final verdicts or a terminal blocker to the dispatcher. If a check is missing, Planner records its assumption and proceeds.

Mention-scoped delivery is the point. Checker never sees a side channel. Planner never advances on Builder's word.

## Start a service before integrating its features

In [the first Exposure room](evid/official-s1/README.md), I waited for a full implementation before discovering the service could not serve its public readiness request. [Replaying the archived image](evid/r1162-startup/README.md) exposed the reason. It replied 401. The same probe got 200 from the event scaffold.

For a service dispatch, add two lines after the full current specification. For example, the unscored practice job ends with

~~~text
Startup check: `sh offline.sh stage-1 60 --ready 8080 /health`
Check: `sh check.sh 1` prints `claimed stage: 1`.
~~~

Planner first assigns startup and the documented run procedure. Its adapter keeps the numbered plan in the room and attaches the complete request to each assignment. Builder passes the current item and request on to Checker, including on a timeout. The active item appears again below the reference to keep the scope visible. This limits the assignment. It cannot guarantee that a model will limit its edits.

Checker reads the revision and runs the stated check independently. A separate client on an internal network tests readiness without relying on tools in the product image. An intermediate item names one behavior and how to verify it. A missing verdict or missing gate evidence gets two retries per item. A readiness pass can lead to integration, never directly to a closed job. Only the active final item with the requested result and a zero check exit can satisfy the final check. The rehearsal also requires a successful independent rerun of the official command. These checks add a container build and can stop a room that might otherwise make progress.

### When a review fails

The maintainer needs to know which revision ran. In an unscored rehearsal I got [two different results under the same revision](evid/r1163-review/README.md). The isolated harness measured a working tree and recorded its Git HEAD. The untouched scaffold passed 2 of 8 checks. Local edits passed 7 of 8 under that same ID. After Builder committed, my independent check of the new revision reproduced 7 of 8. I rejected the incomplete run.

For a staged job Builder commits before integration. The wrapper records HEAD and checks the stage folders before and after the harness runs. A different HEAD or pending stage files at either boundary blocks the result. This costs two Git inspections and requires generated files to stay outside those folders. It cannot detect changes reverted between inspections.

Checker returns the observed failure, current assignment and full requirements to Builder. Builder sends the revised work and that assignment back to Checker. This avoids depending on a prior session for instructions. If Checker quotes the example pass from its mandate instead of deciding, the adapter asks Planner to request a clear verdict. The adapter omits previous build logs when attaching the assignment. The extra prompt length buys a self-contained handoff. [Three replayed rejections](evid/r1163-review/README.md#the-return-trip) exercise this path.

With the startup check in the dispatch, the adapter delivers room messages for all three seats. Builder uses the workspace file tools, the two named checks and four Git commands. Checker has the checks and two read-only Git commands. The [Builder](evid/r1163-review/builder.json) and [Checker](evid/r1163-review/checker.json) configurations deny other shell commands by default. These are agent permissions. Use only trusted workloads on this host.

### What counts as an independent check

I want to know which check the reviewer actually ran before I accept a build. In [an unscored BAND room](evid/r1164-review/README.md), Builder gave a seven-character commit prefix. Checker asked for the full revision, returned the assignment and got Builder to look up HEAD. The same room also showed a gap in the process. Both seats ran integration during startup and the product lacked its requested run instructions.

For staged jobs, `band/seats.sh` gives each seat that can run checks a separate scope file outside the repository. The [adapter](band/route.py) updates it from the current assignment. The [integration wrapper](gate/check.sh) runs for a seat only on its final item. Its output omits later probe summaries and local log paths. Keep the raw logs for diagnosis outside the worker folder. When the dispatch requests `RUN.md`, the [readiness probe](gate/offline.sh) requires a nonempty file. A reviewer still needs to check what its command does.

A startup or final approval requires three things in one Checker turn. Checker must read the full revision Builder sent, run the assigned command and give an explicit verdict. Both gates read and verify HEAD inside that command and print it first, so their `Checking revision:` line counts as the read ([room e5b2e5ed](evid/r1166-denials/README.md)). The adapter appends the actual HEAD to each Builder handoff that lacks it, and three denied shell commands no longer pin a Builder turn: at five, the turn ends and goes to review. The adapter takes the output from Checker's own OpenCode tool results. A failed check can block the work even when the reply says it passed. Success cannot replace the reviewer's decision. After a preamble, only a closing line copied from the probe's own pass counts as that decision ([room 4b1716ea](evid/r1167-preamble/README.md)). A new turn has to repeat the commands. This adds work on a retry and depends on execution reporting in the pinned BAND SDK. Intermediate slices retain their own review process. The [implementation notes](docs/decisoes/staged-review.md) list the assumptions and regression tests.

### Can another maintainer start this revision?

I [reproduced an approval](evid/r1165-readiness/README.md) on a checkout whose run instructions existed only on my machine. With the same HEAD and the same files on disk, Checker now blocks that handoff. Builder can still probe its draft. Once I committed only the instructions, Checker printed the new revision and measured HTTP 200.

Start staged seats with [seats.sh](band/seats.sh) and put both check scripts in the result root. The launcher assigns each worker its role through `DF_SEAT`. Checker calls the same Git check before the readiness build and after a successful probe as it does for integration. This adds two inspections of the stage folders. The adapter compares the probe revision with Checker's own Git read and Builder's full handoff in the same review. A working-tree failure goes back to Builder with the assignment. A probe with no revision cannot supply a pass.

In the [second practice room](evid/r1165-readiness/README.md#what-changed-in-a-second-room), a green probe without Checker's own Git read triggered a retry. The second probe and the independent Git read matched the full commit in the handoff. Nine seconds elapsed between the first probe result and the approval. Integration still failed with 7 of 8 toy tests passing on each of two revisions.

### A green sample is not a stage

[Exposure run 10](evid/exposure-s10/README.md) closed in 17 minutes with two passes, and the service broke a rule in the first days of all three quarters I then played against it. The integration check now plays those quarters itself ([quarters.py](gate/quarters.py)): three per stage, a restart on a different day in each, the kit's audit, the move from the previous stage's export, and a ceiling on the loss relative to the specification's starting policy. A track without a simulator skips this step. The Checker can also start its own container on the final item and try rules the check does not show. The cost is a longer check and reviews that can reject work the sample accepts.

[Run 11](evid/exposure-s11/README.md) showed that a correct refusal is not enough. The Builder saw two dates that differed, not the events behind them, and moved one day back and forth until the room ran out of time. A broken quarter now comes with the requests that led to it. OpenCode's two-minute shell limit had also ended half of the checks, so a [plugin](band/bash_timeout.js) sets the limit instead of the mandate asking for it.

[Run 12](evid/exposure-s12/README.md) produced the first service that kept every rule in all three quarters, and the room never found out. A server error had cost it two hours because the check did not show the service's traceback, and the corrected service was so slow that the check ran out of time in silence. The check now relays the traceback and stops a slow quarter with a reason. That service's plans still lost as much as the starting policy, so it was not accepted.

[Run 13](evid/exposure-s13/README.md) passed stage 1 in 2 h 54 min at 61.1% of the starting policy's loss. On the way the check refused five commits: a wrong exposure, three services too slow to finish a quarter, and a scan answered after more than one second. The Builder fixed each one from the reason in the room. Its stage 2 then failed for eight hours on one check that runs once per ecosystem, because the summary dropped which ecosystem failed. The Builder worked on the wrong one. The check now names the failing input.

[Run 15](evid/exposure-s15/README.md) passed stage 1 in 3 h 31 min at 56.5% of the starting policy's loss, after the check refused a deployment reported differently from its scans and a service too slow to finish a quarter. Its stage 2 then lost two and a half hours because checks killed mid-run had left Docker networks behind on a machine that shares Docker with other projects. The check now removes its own old leftovers first and says when it could not start.

[Run 16](evid/exposure-s16/README.md) passed stage 1 in the room and was refused by the final gate on the same commit: a busier machine pushed its quarters past 450 seconds, a limit that exists only to fit a seat's command. The final gate now gives quarters 1,200 seconds.

[Runs 21 to 27](evid/exposure-s27/README.md) lost their later stages to the room, not to the service: a Checker that measured a failure but never posted it (run 21), BAND outages that cut or never opened a room (runs 22 to 25), a model API error read as "no verdict" (run 26), and a measured PASSED that did not count because the Git read and the check came in one call (run 27). Each is fixed with a test seen red first. From 19 Dec the Builder and Checker model, `nemotron-3-ultra`, answered HTTP 400 "DEGRADED" for 16 hours, so they moved to `nemotron-3.5-super-vl-120b-a12b`; run 27 passed stage 1 on it in 1 h 25 min.

[Run 28](evid/exposure-s28/README.md) passed stages 1 and 2. Stage 1 took 53 min (56.2% of the starting policy's loss). In stage 2 the Checker sent back three BLOCKED verdicts, two with the crash and the failing assertion it measured and one for files left outside the stage folders, then PASSED 3739d8c at 63.6% after 1 h 51 min. Stage 3 ran the full 8 h without a pass.

### Run all stages

~~~sh
DF_KIT=<event kit> DF_TRACK=exposure zsh band/new_run.sh <new-directory>
sh evid/watch-run.sh <new-directory>   # 0 = finished, 1 = running, 2 = ended without a stage
~~~

One fresh room per stage, the same result repository, no input in between. [dispatch.sh](band/dispatch.sh) builds each message from the kit: that stage's specification and the ones before it, never a later one. The next stage opens only after the runner's own check of the current one passes, and the check blocks any change to an earlier folder. `DF_STAGES`, `DF_MAX_LOSS` and `DF_SEEDS` change the stages, the accepted loss and the quarters played.

### Rehearse on a fresh practice repository

Use Docker, the [event kit](https://github.com/band-ai/starfield-buildathon-2026/tree/eaa253c6a54a2c5bb65bc094519f5508f76f1979) with its Python environment, and the three provisioned seats. Run from the factory root. Set `DF_WS` to a fresh, standalone git root with the toy scaffold committed under `stage-1/` and no sibling repositories. Keep the runtime configuration and gate scripts out of product commits. Set `DF_KIT` to the absolute kit path. Use an unused evidence directory.

~~~sh
export DF_TRACK=toy DF_KIT DF_WS
cp gate/check.sh "$DF_WS/check.sh"
export DF_JOB="$(sh evid/r1162-startup/dispatch.sh)"
export DF_FINAL='cmp ../gate/check.sh "$DF_WS/check.sh" && sh "$DF_WS/check.sh" 1'
zsh band/rehearse.sh /tmp/new-toy-run 600
~~~

The readiness probe uses the rehearsal daemon. The official isolated harness bind-mounts its kit and output directory on the host daemon, so the wrapper clears the daemon override for that command only. It resolves the repository from its own location and keeps separate reports in a sibling `checks/` folder. The host runs trusted practice artifacts here. This arrangement is not a sandbox for untrusted projects.

## What the first practice run cost

On 14 Dec, the three OpenCode seats used `poolside/laguna-xs-2.1` on the NVIDIA API Catalog free endpoint
(US$0 in model charges). The rehearsal reached the four-hour cutoff. The [room log](evid/official-s1/room.txt)
contains 20 token usage events. Summing the reported input and output fields separately gives the following
counts for that failed run. The eventual submission needs its own measurements.

| Seat | Usage events | Input tokens | Output tokens |
| --- | ---: | ---: | ---: |
| Planner | 7 | 852,581 | 31,730 |
| Builder | 4 | 140,037 | 33,282 |
| Checker | 9 | 229,295 | 52,132 |

Planner tried to investigate the service itself and used a direct message tool to request permission.
I removed its model-facing tools and kept delivery in the adapter. After two unanswered requests for a
verdict on one item, the adapter reports the missing verdict and stops the run. This bounds the retries
at the cost of potentially stopping before a slow check succeeds. The [local replay](evid/official-s1/README.md#planner-autonomy-test)
covers this failure. The effect on live token usage and stage completion remains unmeasured.

In two further unscored toy rehearsals on 15 Dec, I used the same free endpoint and model for the three OpenCode seats. The eight usage events in the [first capture](evid/r1165-readiness/first.txt) sum to 51,114 input and 3,740 output tokens. The eight in the [second capture](evid/r1165-readiness/second.txt) sum to 49,637 input and 3,043 output tokens. The second Builder turn was still open at cutoff. These are reported counts only. They cannot measure savings or estimate the cost of a scored run.

## One flow

```text
Human posts the job -> @Planner splits it and sends item 1
  -> @Builder implements that item and posts the check output
  -> @Checker PASSED or BLOCKED
  -> on BLOCKED, @Builder revises and @Checker looks again
  -> on PASSED, @Planner sends the next item
  -> after the last PASSED, @Planner posts the item list and the verdicts to the human
```

## What breaks without the room

If the room is removed, Checker cannot block a change it did not see, and Planner cannot tell a PASSED from Builder's own report. The product might still get written. The handoff and the veto would not.

## Live in BAND (5 Dec 2026)

The three seats run as their own BAND participants (`band/seats.sh`: one `opencode serve` per seat with a clean HOME, one `band-sdk` OpencodeAdapter agent each, keys from the vault, never in the repo). In a room with the three agents and the person, an @mention of Planner reaches Planner, which posts the plan and the Builder item in about 25 to 45 s. Open: Laguna XS 2.1 answers in plain text and never calls the `band_send_message` tool, so BAND posts it as a fallback with no mention and Builder never gets the turn (3 runs, with and without the base instructions and an explicit tool note). The same mandates close the loop when routing is by mention text (`models/loop_probe.sh`). Next: a seat model that calls tools in OpenCode, or route the fallback text by its last @handle. Done the same night: `band/route.py` routes a plain-text reply to the seat it names last (self-check in the file, cases taken from the live room). In the next live run Planner went past its mandate instead: it spent its 300 s turn writing mathx.py and the tests itself (8 passed) and reported the job complete, so no handoff text existed to route. It also asked four times to leave the workspace; approvals are now `auto_decline`. The same mandates held under `opencode run`; what differs in BAND is the adapter prompt and a reused session (evidence `evid/r978-band/`). The seat now keeps the library default (`include_base_instructions` off) and `FreshRoomHistory` drops a saved OpenCode session id, so a restart opens a new session and still replays the room text. The self-check in `band/route.py` shows the stock converter keeping `ses_dbb4f981dffetxJH9p11lrhv0V` and ours dropping it. Live run of 6 Dec (`evid/r1014-band-live/`, after the Planner deny, routing and item scope): the loop closed in the real room in 48 s, Planner to Builder to Checker PASSED twice, 2 passed, no Planner code and no PASSED ping-pong. Open: the Planner sends no closing report to the person after the last PASSED, and it made "explore the codebase" item 1. Evidence of the earlier live turns: `evid/r977-band/`.

## Not done yet

The video of the passing rooms is https://youtu.be/SOt6Dv6fY_w (Band console, 69 s: both rooms of run 28, the Planner to Builder and Builder to Checker handoffs, two BLOCKED verdicts, PASSED at 63.6%, the close). The room exports are `room-1.json` and `room-2.json`. The services are `stage-1/` and `stage-2/`. `harness usage` reads Claude Code and Codex logs only. The three seats ran OpenCode, so `usage.json`, run with an empty `--home`, has 0 sessions. Tokens of the two passing rooms, summed from the 32 Token usage lines in evid/exposure-s28: Planner 108,711 in / 1,556 out, Builder 1,218,591 / 276,208, Checker 317,342 / 15,969. Total 1,644,644 input and 293,733 output. Models: Planner `poolside/laguna-xs-2.1`, Builder and Checker `nvidia/nemotron-3.5-super-vl-120b-a12b`, NVIDIA API Catalog free endpoint, model charges US$0. Band Desktop 0.6.3 is installed (11 Dec 2026): `band doctor` shows the daemon and the account, OpenCode 1.18.30 is the selected provider, and `band team list` shows Dark Factory with the three seats that `band/seats.sh` already runs. `band preflight` still fails the Claude Code plugin and the Copilot extensions; those are not the seat runtime, so they were left uninstalled. The rehearsal used the SDK and the three saved seat identities. Evidence: `evid/r1110-desktop/README.md`. The gate for that service is ready: `gate/offline.sh <dir>` builds the Dockerfile with `--network none`, runs it with `--network none`, and prints PASSED only when the HEALTHCHECK goes healthy (or, with none declared, the container is still up after the wait). Checker can paste that output as the check. `gate/test/run.sh` is its self-test: a stdlib HTTP service passes, a build that pip-installs a package is blocked. The event disqualifies a video without the room recording, a mandate that names the task, and a service that does not start.
