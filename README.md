# Dark Factory

Pre-kickoff design for the [Dark Factory Hackathon](https://starfieldlabs.ai/ai-hackathons/dark-factory-hackathon) (Starfield Labs and BAND, 14-21 Dec 2026).

The event page says to design the band before kick-off. The run that gets submitted starts at kick-off. The task is still secret, so this repo has the factory and three generic seat mandates, and nothing about a product.

## Account

Free BAND account, created 4 Dec 2026, signed in with Google as Alan De Bortolo (`info@designmastersolutions.com`). The dashboard is at https://app.band.ai/dashboard. BAND's terms (section 8) say the account holder is a private individual, so the registration name is the person, not the company.

## What a judge can read today

- `FACTORY.md` — the crew, who talks to whom, one flow, and what breaks if the room is removed.
- [`evid/r1057-rate/README.md`](evid/r1057-rate/README.md) — rehearsal failure and tested Builder-timeout handoff; not the submitted run or a measured success rate.
- `mandates/planner.md`, `mandates/builder.md`, `mandates/checker.md` — standing instructions. They do not name a task, an endpoint, a field, or an error code.

## What is not in this repo yet

The submitted run, the BAND Desktop room export, the demo video of that room, and the service that has to start from a clean container with no outbound network (its gate, `gate/offline.sh`, is already here and tested). Those start when the task is published (about 12 Dec 2026) and the kick-off opens (14 Dec 2026, 17:00 UTC). Submissions close 21 Dec 2026, 17:00 UTC.

## License

MIT. The event requires an MIT-compliant submission.
