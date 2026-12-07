# R1030: the handoff carries the job's literal values; the Checker looks for each in the files

Change since ../r1029-service-gate2 (where the product used python:3.11-slim and a JSON body):
- mandates/planner.md: the `@Builder` line copies every literal value of the job the item touches (base image, path,
  status code, body), because Builder and Checker see only that line (scope.py).
- mandates/checker.md step 3a: find each literal value in the files Builder wrote; a value written differently is BLOCKED.

Room 5f027082-e1d4-4271-a8ee-e4990610e8e5. Gate: **PASSED** ("built and healthy with --network none after 5s").
Product (product/): `FROM python:3.12-slim` and body `b'ok'`, both now as the job says.

New failures seen, not hidden:
- The Checker edited app.py twice (port 80 to 8888 and back) while judging it. Its mandate says it never writes the
  product, but its seat had edit permission. Fixed in band/seats.sh: the Checker seat denies edit and task.
- The room never posted "Job closed": the Planner ended three turns without replying, and run.sh hit its 600 s limit.
- The Builder posted a PASSED of its own; only the Checker's verdict counts (route.py verdict()).
Run 2 with the seat fix: ../r1030-literal-values2. One room per version, no rate claimed.
