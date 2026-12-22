# Dark Factory

A maintainer who hands off a build should be able to leave the room. In the first Exposure rehearsal the Planner asked for write access instead of reporting a stalled check. I [replayed that request](evid/official-s1/README.md#planner-autonomy-test) and tested how the team handles it without an answer.

DesignMaster Solutions, Exposure track, [Dark Factory Hackathon](https://starfieldlabs.ai/ai-hackathons/dark-factory-hackathon) (Starfield Labs and BAND, 14-21 Dec 2026).

Stages 1 and 2 passed the gate in run 28 on 20 Dec 2026, one BAND room per stage ([evid/exposure-s28](evid/exposure-s28/README.md)). `stage-1/` and `stage-2/` are the blobs of `3739d8c`, the revision the stage 2 gate accepted, and `git log -- stage-2` is DF Builder. `room-1.json` and `room-2.json` are the unchanged full downloads of rooms `7633d04b` (stage 1) and `5bf40887` (stage 2), taken 20 Dec 2026 from the Band console. The room video is [https://youtu.be/SOt6Dv6fY_w](https://youtu.be/SOt6Dv6fY_w): both rooms in the Band console, the Planner to Builder and Builder to Checker handoffs, two BLOCKED verdicts with the measured failure, the PASSED at 63.6% and the close. `usage.json` is the official `harness usage` output with an empty `--home`, so it has 0 sessions: the seats ran OpenCode, and their tokens are in [FACTORY.md](FACTORY.md). The form was submitted on 18 Dec 2026 with stage 1 and updated on 20 Dec 2026 at https://starfieldlabs.ai/ai-hackathons/dark-factory-hackathon/project.

## Account

Free BAND account, created 4 Dec 2026, signed in with Google as Alan De Bortolo (`info@designmastersolutions.com`). The dashboard is at https://app.band.ai/dashboard. BAND's terms (section 8) say the account holder is a private individual, so the registration name is the person, not the company.

## What a judge can read today

- [The check was green and the service was wrong.](evid/exposure-s10/README.md) The first run to claim stage 1 broke a rule in every simulated quarter. The check now plays whole quarters, and Checker tries rules of its own.
- [The check was right and nobody could act on it.](evid/exposure-s11/README.md) Two dates without the events behind them kept the Builder guessing until the room ran out of time. A broken rule now comes with the requests that led to it.
- [The service was finally right and the room never found out.](evid/exposure-s12/README.md) The check died on a slow service without saying so, after two hours of a server error with no cause shown. Both now come with the reason.
- [Stage 1 passed after five refusals.](evid/exposure-s13/README.md) A wrong exposure, three slow services and one slow answer, each fixed by the Builder from the reason the check gave, at 61.1% of the starting policy's loss.
- [Could someone else start this commit?](evid/r1165-readiness/README.md) A missing file in Git passed the local readiness probe. I reproduced the failure in Docker and [changed how Checker verifies the handoff](FACTORY.md#can-another-maintainer-start-this-revision).
- [What did Checker run?](evid/r1164-review/README.md) I traced a rejected handoff to a shortened commit ID and reproduced an approval that had no command behind it. [Review policy and costs](FACTORY.md#what-counts-as-an-independent-check).
- [Which revision did the reviewer test?](evid/r1163-review/README.md) The same commit appeared beside both 2/8 and 7/8 in practice. I separated the two runs, added a check for uncommitted changes and replayed three failed reviews with the full assignment attached. [How the team handles a rejection](FACTORY.md#when-a-review-fails).
- [Startup and independent review](evid/r1162-startup/README.md) shows why the archived service failed its public readiness check, what the new first assignment tests, and the difference between a working practice build and a verified handoff. [Reproduction steps](FACTORY.md#start-a-service-before-integrating-its-features).
- [`evid/r1123-close-to-person/README.md`](evid/r1123-close-to-person/README.md) — after the last PASSED, the close is recorded for the person who posted the job. The 12 Dec probe ended that line with `@Planner`.
- [`evid/r1072-ask-nudge/README.md`](evid/r1072-ask-nudge/README.md) — a Planner turn that asks the person instead of handing off is nudged, not posted; in a real room on the dedicated daemon the product then passed both trusted gates (room still open: Checker path guess).
- [`evid/r1074-rate/README.md`](evid/r1074-rate/README.md) — 3 fresh rooms: 2 closed; the failed one stalled because a Planner restating the job's "prints PASSED" was read as a close. Fixed (red/green); a 4th room closed after the fix.
- [`evid/r1073-check-on-handoff/README.md`](evid/r1073-check-on-handoff/README.md) — the job's check is appended to the @Builder line even when the Planner stated it above; a real BAND room then closed with both trusted gates green (closed/add/health/integrity rc=0).
- [`evid/r1071-dind/README.md`](evid/r1071-dind/README.md) — each rehearsal now runs on its own Docker daemon; seats and gates no longer reach the shared host daemon by default (tests red/green and a real gate run inside it).
- [`evid/r1059-gate-proof/README.md`](evid/r1059-gate-proof/README.md) — missing gate evidence now blocks completion; regression tests and an archived Checker reply verify the closing report.
- [`evid/r1110-desktop/README.md`](evid/r1110-desktop/README.md) — Band Desktop 0.6.3 installed, account signed in, OpenCode selected, and the three existing seats saved as the team Dark Factory. The room exports of the passing run are now `room-1.json` and `room-2.json`.

- `FACTORY.md` — the crew, who talks to whom, one flow, and what breaks if the room is removed.
- [`evid/r1058-live/README.md`](evid/r1058-live/README.md) — corrected rehearsal exit status, isolated runner tests and live evidence; preparation only, with submission blockers stated.
- [`evid/r1057-rate/README.md`](evid/r1057-rate/README.md) — rehearsal failure and tested Builder-timeout handoff; not the submitted run or a measured success rate.
- [DF Planner](mandates/df-planner.md), [DF Builder](mandates/df-builder.md), [DF Checker](mandates/df-checker.md) — standing instructions in the four sections the organisers' mandate tutorial checks (Owns, Picks up work, Passes work on, Says no when). They do not name a task, an endpoint, a field, or an error code: `python3 gate/check_mandate.py mandates/*.md` prints `checked 3 files, 0 findings` and exits 0. Before 12 Dec 2026 the same check found 19 (no sections, and file names left over from a rehearsal job); evidence in `evid/r1121-mandate-sections/`.

## What a judge still needs from the form

Stage 2 passed our gate on 20 Dec 2026 (run 28, commit 3739d8c, loss 63.6% of the starting policy, ceiling 75%; [evid/exposure-s28/stage-2/final_gate.txt](evid/exposure-s28/stage-2/final_gate.txt)), on top of stage 1 at c5eb374 (56.2%). The official `harness run --all --mode isolated` on this tree reports highest contiguous stage 2. Those trees are `stage-1/` and `stage-2/` here, with the band's commits, not a copy made afterwards. `room-1.json` (229 messages) and `room-2.json` (552 messages) are the unchanged full downloads of the two rooms; delivery time across them is 2 h 44 min. Stage 3 did not pass, so there is no `stage-3/`. The room video is [https://youtu.be/SOt6Dv6fY_w](https://youtu.be/SOt6Dv6fY_w). Submissions close 22 Dec 2026, 17:00 UTC (extended by 24 h). The form was submitted on 18 Dec 2026 and updated on 20 Dec 2026.

The PDF the form asks for is [`presentation/dark-factory.pdf`](presentation/dark-factory.pdf). The last slide has the 20 Dec stages, the bad result from run 10, and the token cost of the two passing rooms. Rebuild with the commands at the top of `presentation/build_deck.py`. The form text is [`presentation/description.md`](presentation/description.md), with the same numbers.

## License

MIT. The event requires an MIT-compliant submission.
