#!/bin/sh
# self-test: a stdlib service passes, a build that downloads a dependency is blocked
cd "$(dirname "$0")/.." || exit 2
./offline.sh test/ok 30 || { echo "self-test FAIL: ok was blocked"; exit 1; }
./offline.sh test/net 30 && { echo "self-test FAIL: net passed"; exit 1; }
out=$(./offline.sh test/hcorder 5); echo "$out" | grep -q "options must come before CMD" || { echo "self-test FAIL: hcorder not explained"; echo "$out"; exit 1; }
P=http://127.0.0.1:8000/health
./offline.sh test/ok 30 $P ok | grep -q "body ok" || { echo "self-test FAIL: ok probe not passed"; exit 1; }
out=$(./offline.sh test/json 30 $P ok); echo "$out" | grep -q "BLOCKED: GET $P" || { echo "self-test FAIL: json body passed"; echo "$out"; exit 1; }
./offline.sh test/ok 8 --ready 8000 /health || { echo "self-test FAIL: readiness"; exit 1; }
for probe in '8000 /missing' '8080 /health'; do
  if ./offline.sh test/ok 3 --ready $probe; then echo "self-test FAIL: accepted $probe"; exit 1; fi
done
echo "gate self-test ok"
