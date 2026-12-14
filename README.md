# Dark Factory

The person who posts the job has to accept what comes back. A close that names the Planner never reaches them, so the factory now records that close for the person ([evidence](evid/r1123-close-to-person/README.md)).

Pre-kickoff design for the [Dark Factory Hackathon](https://starfieldlabs.ai/ai-hackathons/dark-factory-hackathon) (Starfield Labs and BAND, 14-21 Dec 2026).

The kickoff kit is out (task: the Exposure service, four stages). The run that gets submitted starts at kick-off in a fresh room. This repo has the factory, three generic seat mandates and toy rehearsal artifacts; none implements the competition task. The official `python -m harness check --track exposure` now reports only what the submitted run produces (`stage-1/` and `room.json`): [evidence](evid/r1154-official-check/README.md).

## Account

Free BAND account, created 4 Dec 2026, signed in with Google as Alan De Bortolo (`info@designmastersolutions.com`). The dashboard is at https://app.band.ai/dashboard. BAND's terms (section 8) say the account holder is a private individual, so the registration name is the person, not the company.

## What a judge can read today

- [`evid/r1123-close-to-person/README.md`](evid/r1123-close-to-person/README.md) — after the last PASSED, the close is recorded for the person who posted the job. The 12 Dec probe ended that line with `@Planner`.
- [`evid/r1072-ask-nudge/README.md`](evid/r1072-ask-nudge/README.md) — a Planner turn that asks the person instead of handing off is nudged, not posted; in a real room on the dedicated daemon the product then passed both trusted gates (room still open: Checker path guess).
- [`evid/r1074-rate/README.md`](evid/r1074-rate/README.md) — 3 fresh rooms: 2 closed; the failed one stalled because a Planner restating the job's "prints PASSED" was read as a close. Fixed (red/green); a 4th room closed after the fix.
- [`evid/r1073-check-on-handoff/README.md`](evid/r1073-check-on-handoff/README.md) — the job's check is appended to the @Builder line even when the Planner stated it above; a real BAND room then closed with both trusted gates green (closed/add/health/integrity rc=0).
- [`evid/r1071-dind/README.md`](evid/r1071-dind/README.md) — each rehearsal now runs on its own Docker daemon; seats and gates no longer reach the shared host daemon by default (tests red/green and a real gate run inside it).
- [`evid/r1059-gate-proof/README.md`](evid/r1059-gate-proof/README.md) — missing gate evidence now blocks completion; regression tests and an archived Checker reply verify the closing report.
- [`evid/r1110-desktop/README.md`](evid/r1110-desktop/README.md) — Band Desktop 0.6.3 installed, account signed in, OpenCode selected, and the three existing seats saved as the team Dark Factory. The room export is still not done.

- `FACTORY.md` — the crew, who talks to whom, one flow, and what breaks if the room is removed.
- [`evid/r1058-live/README.md`](evid/r1058-live/README.md) — corrected rehearsal exit status, isolated runner tests and live evidence; preparation only, with submission blockers stated.
- [`evid/r1057-rate/README.md`](evid/r1057-rate/README.md) — rehearsal failure and tested Builder-timeout handoff; not the submitted run or a measured success rate.
- `mandates/planner.md`, `mandates/builder.md`, `mandates/checker.md` — standing instructions in the four sections the organisers' mandate tutorial checks (Owns, Picks up work, Passes work on, Says no when). They do not name a task, an endpoint, a field, or an error code: `python3 gate/check_mandate.py mandates/*.md` prints `checked 3 files, 0 findings` and exits 0. Before 12 Dec 2026 the same check found 19 (no sections, and file names left over from a rehearsal job); evidence in `evid/r1121-mandate-sections/`.

## What is not in this repo yet

The submitted run, the BAND Desktop room export, the demo video of that room, and the service that has to start from a clean container with no outbound network (its gate, `gate/offline.sh`, is already here and tested). Band Desktop 0.6.3 is installed and the three seats are saved as one team; the export, the video and the service start when the task is published (about 12 Dec 2026) and the kick-off opens (14 Dec 2026, 17:00 UTC). Submissions close 21 Dec 2026, 17:00 UTC.

The PDF presentation the submission form asks for is drafted in [`presentation/dark-factory.pdf`](presentation/dark-factory.pdf) (6 slides: crew, routing, guardrails, rehearsal numbers). Its last slide is filled in with the official stages after kick-off; rebuild with the commands at the top of `presentation/build_deck.py`. The project description for the form is drafted in [`presentation/description.md`](presentation/description.md); its last paragraph is filled in from the submitted run.

## License

MIT. The event requires an MIT-compliant submission.
