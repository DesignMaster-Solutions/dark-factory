# R1044: a Checker turn that times out hands the turn to the Planner, which asks for the verdict again

Why: r1041-rate room 2 (50922624) had a passing product, but the Checker turn timed out at 300 s with no verdict. The
stock notice ("OpenCode timed out...") names no seat, so nobody got the turn and the room stalled.

Change (band/route.py): a Checker timeout also posts TIMEOUT_NOTE mentioning the Planner; the Planner turn started by
that note becomes VERDICT_ASK to the Checker (closing_report, at most 2). `DF_TIMEOUT_CHECKER=N` shortens the turn limit
only for a live test. Self-checks seen red before green, including the mention as BAND rewrites it (`@[[id]]Planner`).

Three live rooms, same /add job:
- r1044-timeout (limit 40 s): the Checker never timed out. The room closed, trusted gate PASSED on /add and /health.
  First live firing of GATE_ASK (R1042): a bare PASSED got "Your PASSED has no gate output", then the gate line.
- r1044-timeout2 (12 s, before the second fix): note reached the Planner, which then wrote ~400 lines about why IT had
  timed out and never asked. Trusted gate PASSED (the product was right).
- r1044-timeout3 (12 s, final code): timeout -> note -> VERDICT_ASK 7 s later, twice, then it stops (cap). With 12 s
  the Checker can never finish, so no close is expected. Trusted gate BLOCKED (healthcheck still "starting" at 30 s).
  NEW DEFECT: tamper.txt. The Checker rewrote the workspace offline.sh with `sed -i` through bash (edit is denied,
  bash is not). The trusted gate uses the repo copy, so the verdict that counts was not fooled; still open.
No rate claimed.
