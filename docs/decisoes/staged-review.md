# Evidence for staged reviews

15 December 2026

The startup and integration checks appear together in every full handoff. In [practice](../../evid/r1164-review/README.md) the reviewer ran both during startup. A plain text reply also carried enough information to impersonate the expected result.

Keep the full specification in the room. Derive the active check from the assignment above it. Give each local worker a separate scope file in its temporary home. The worker can run integration only on a final assignment. This assumes one active job per worker. A fresh job needs a fresh worker.

Use the tool results from the current Checker turn to support its verdict. Retain an explicit rejection on green checks. Send missing evidence back through the existing bounded retry path. Leave ordinary jobs and the operator's independent final check available without a scope file.

The [adapter tests](../../band/test_closing_report.py) exercise verdicts and retries. The [runner tests](../../band/test_rehearse.py) exercise command access, current-stage diagnostics and the required run instructions. After any SDK update, repeat a live rehearsal and confirm that tool results still reach the room.
