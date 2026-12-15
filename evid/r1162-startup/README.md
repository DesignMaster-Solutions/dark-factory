# Catch the first failed request before integration

A maintainer watching the [first Exposure run](../official-s1/README.md) saw a 60-second readiness timeout with no container logs. I rebuilt the [unchanged product](../official-s1/product/) and sent the public readiness request from another container. **It answered HTTP 401.** The [handler](../official-s1/product/app.py#L142-L162) rejects a missing token before reaching the public route. The [runtime contract](../official-s1/job-stage-1.txt#L83-L86) requires 200 and the [caller rules](../official-s1/job-stage-1.txt#L109-L113) exempt this request from authentication.

## Reproduce the diagnosis

From the factory root with Docker and the [pinned event kit](https://github.com/band-ai/starfield-buildathon-2026/tree/4c874963df9ac43f06327dd9367e254a2c697dd1) at `DF_KIT`, run the two commands separately.

~~~sh
sh gate/offline.sh evid/official-s1/product 60 --ready 8080 /health
sh gate/offline.sh "$DF_KIT/scaffold" 60 --ready 8080 /health
~~~

[Observed output](readiness.txt) shows exit 1 for the archived service and exit 0 for the event scaffold. The scaffold is a control. The Exposure code still fails and must be produced by the seats in a fresh room. I left the archive unchanged.

## What changed in the factory

The [original handoff](../official-s1/room.txt#L398) assigned every endpoint together. The new [staged dispatch](../../FACTORY.md#start-a-service-before-integrating-its-features) gives startup its own check. Builder and Checker both receive the full specification. A quoted final command in that specification cannot close a smaller item. A blocked or silent check never counts as a pass.

The original [wrapper](../official-s1/check.sh) checked a fixed directory. It returned exit 0 through its output pipeline when that directory was missing. [The replacement](../../gate/check.sh) checks the repository containing the script, preserves the harness exit code and also requires the requested stage on the result line. In these rehearsals its final check was stricter than the event's partial stage threshold.

## Unscored practice, 14 December 2026

Each room started with a new git repository containing the event scaffold. The [dispatch script](dispatch.sh) reconstructs the practice job from the kit. These are development runs of different factory revisions. [The event guide](https://github.com/band-ai/starfield-buildathon-2026/blob/main/docs/participant-guide.md#build-and-check-each-stage) calls for an independent review and a fresh room for judging.

- **Baseline.** The [scaffold](scaffold.json) passed 2 of 8 stage-one checks in isolated mode.
- **Room 36075a6d.** The first assignment specified startup and carried the complete request. Builder implemented the whole counter anyway. Checker attempted to edit the product through the shell. I stopped the room and excluded the uncommitted change. A separate run against a git archive of Builder's `28a8f65ddeb49191041c9a25dcc56ee3affc4a73` [passed 7 of 8](first-builder.json). Increment failed. The harness reported a stage claim with a share of 0.875 and exit 1. This was my check of the archived commit. Checker did not attest to it.
- **Room 98b50644.** The staged reviewer had [restricted commands](checker-permission.json). Planner exhausted both retries without a handoff. [The untouched scaffold](second.json) still passed 2 of 8. I added a fallback that can dispatch the explicitly requested startup step once when the initial request is the only message. It cannot issue a verdict.
- **Room bbc1457b.** [Selected room events](review.txt) show the complete dispatch in each handoff. Builder posted the full revision. Checker found the same revision and a clean worktree, independently got 200 from the readiness probe and ran [the isolated suite](third-checker.json) on that revision. It passed 7 of 8. Builder again wrote the counter during startup. The new assignment separates the checks but does not enforce the size of the change. The live reviewer configuration matched the published permissions. The room rejected extra shell commands, including attempts to probe a different service on localhost. The final review did not close within the 325-second room budget.

## After the third dispatch

The room expanded a handle to `info8/df-builderBuilder`, so a review included the plan as well as the active item. I added that spelling to the [scope matcher](../../band/scope.py). The [regression tests](../../band/test_closing_report.py) cover the expanded handle and reject a final stage claim without a clean check exit. The wrapper now prints the current stage's failure summary because Checker could not open a sibling log folder. [A replay of the first Builder revision](failure-output.txt) returned the failed increment request and exit 1. I tested these last changes outside the live room.

The [final independent rerun](third-final.json) on the same revision again recorded 7 of 8. The room timed out with `closed_rc=1`, the external suite returned 1, and the startup script was unchanged. The [review extract](review.txt) is a selection of events, not a session export for judging. No Exposure stage has been claimed.

## Verification

From the factory root, I ran the following checks with the pinned SDK, OpenCode 1.18.30 and Docker.

~~~sh
uv run --project band python -m unittest discover -s band
uv run --project band python band/route.py
python3 band/scope.py test
python3 gate/check_mandate.py mandates/*.md
sh gate/test/run.sh
~~~

All 39 local tests passed. The routing, scope and container checks passed, and the mandate check found zero issues in three files. These checks exercise the factory. The official submission audit still requires a completed first stage and a full session export, followed by a presentation and recording of the submitted run.
