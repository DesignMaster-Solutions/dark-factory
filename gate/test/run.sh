#!/bin/sh
# self-test: a stdlib service passes, a build that downloads a dependency is blocked
cd "$(dirname "$0")/.." || exit 2
./offline.sh test/ok 30 || { echo "self-test FAIL: ok was blocked"; exit 1; }
./offline.sh test/net 30 && { echo "self-test FAIL: net passed"; exit 1; }
echo "gate self-test ok"
