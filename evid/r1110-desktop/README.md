# R1110: Band Desktop installed, three seats saved as one team

Pre-kickoff setup the event page asks for before the task is revealed
(https://starfieldlabs.ai/ai-hackathons/dark-factory-hackathon, "Set up your factory before kick-off", read 11 Dec 2026).
Not the submitted run. The room export and the video still wait for kick-off
(14 Dec 2026, 17:00 UTC).

## What was installed and signed in

- Band Desktop 0.6.3, signed by team 3655RFKSMW, copied from `jam-aarch64.dmg`
  (sha256 `7f586acdeeb711e8631d18a1ffd8592b49558bd17df159cfbc060fc7c51567f0`) to `/Applications/Band.app`.
- CLI on the login PATH: `~/.local/bin/band` and `jamd`, both symlinks into that bundle.
- Account saved with the existing user key (`band init --auth api-key`). `band whoami` printed
  `Alan De Bortolo @info8 <info@designmastersolutions.com>`. The key did not go into this repo.

## What `band doctor` and `band preflight` printed

`band doctor`: daemon reachable v0.6.3, 1 account, deployment app.band.ai. `no peers`.

`band preflight`:

- `[ok]` Band 0.6.3, daemon running, account, terminal CLI `/Users/alandebortolo/.local/bin/band` (v0.6.3)
- `[FAIL]` Claude Code integration not installed
- `[FAIL]` Copilot CLI extension, shared skill, VS Code hooks, Copilot extensions disabled
- Copilot CLI itself is `[ok]`

Those FAIL rows are Claude Code and Copilot. The seats run OpenCode, so those plugins were not installed.

## OpenCode and the team

`band provider executable select opencode /opt/homebrew/bin/opencode`.
`band provider list` then shows `opencode  OpenCode  Installed` with that path.
`opencode --version` is 1.18.30, the same binary `band/seats.sh` already starts.

`band team create "Dark Factory"` with the three agent ids `band/seats.sh` already uses
(planner, builder, checker). It does not create agents and does not open a room.
`band team list` afterwards:

```text
8e9717f5-1b31-41b6-99f2-456b2426caac  Dark Factory  (3 members)
```

`band team add` is the step that puts this team in a room. It stays for kick-off, after the task is published.
