#!/bin/sh
# self-test: a stdlib service passes, a build that downloads a dependency is blocked
cd "$(dirname "$0")/.." || exit 2
./offline.sh test/ok 30 || { echo "self-test FAIL: ok was blocked"; exit 1; }
./offline.sh test/net 30 && { echo "self-test FAIL: net passed"; exit 1; }
out=$(./offline.sh test/hcorder 5); echo "$out" | grep -q "options must come before CMD" || { echo "self-test FAIL: hcorder not explained"; echo "$out"; exit 1; }
echo "gate self-test ok"
