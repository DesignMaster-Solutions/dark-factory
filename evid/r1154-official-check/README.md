# Official `harness check` on the mandates (14 Dec 2026)

The kickoff kit (band-ai/starfield-buildathon-2026, commit 4c87496) ships `python -m harness check`, which runs gate 1 and the mandate half of gate 4 offline. Gate 1 wants every mandate to start with the harness and the model the seat runs.

Before (`python -m harness check --track exposure <this repo>`, rc 1, 8 problems):

```
stage-1/ is missing; every entry needs one complete stage 1
gate 1: mandates/builder.md has no `Harness:` line; say which harness this seat runs
gate 1: mandates/builder.md has no `Model:` line; say which model this seat runs
gate 1: mandates/checker.md has no `Harness:` line; ...
gate 1: mandates/checker.md has no `Model:` line; ...
gate 1: mandates/planner.md has no `Harness:` line; ...
gate 1: mandates/planner.md has no `Model:` line; ...
room.json is missing; ...
8 problem(s)
```

After (each mandate starts with `Harness: OpenCode`, `Model: poolside/laguna-xs-2.1`, `Provider: NVIDIA API Catalog`, the seat config in `band/seats.sh`), rc 1, 2 problems:

```
stage-1/ is missing; every entry needs one complete stage 1
room.json is missing; ...
2 problem(s)
```

Both remaining items are produced by the submitted run itself (the service the band builds, and the room downloaded from Band). `python3 gate/check_mandate.py mandates/*.md` still prints `checked 3 files, 0 findings`.
