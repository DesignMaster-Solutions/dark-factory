#!/bin/sh
# Rule 05 of the event: the service must build and run from a clean container with no outbound network.
# usage: gate/offline.sh <dir with a Dockerfile> [seconds to wait, default 30]
# Prints PASSED or BLOCKED plus the evidence, for Checker to paste in the room. Exit 0 = PASSED.
set -u
dir=$1; wait=${2:-30}; tag=df-offline-$$; log=$(mktemp)
cleanup() { docker rm -f "$tag" >/dev/null 2>&1; docker rmi -f "$tag" >/dev/null 2>&1; rm -f "$log"; }
trap cleanup EXIT
# R1032: Builder wrote HEALTHCHECK CMD --interval=2s ..., so the test was "--interval=2s" and the gate said only "starting"
hc() {
  test=$(docker inspect -f "{{json .Config.Healthcheck.Test}}" "$tag")
  echo "healthcheck: $test"
  case $test in *\"--*) echo "fix: HEALTHCHECK options must come before CMD (HEALTHCHECK --interval=2s CMD ...)";; esac
  case $test in *curl*|*wget*) echo "fix: python:*-slim has no curl or wget; probe with python -c urllib.request";; esac
}
[ -f "$dir/Dockerfile" ] || { echo "BLOCKED: no Dockerfile in $dir"; exit 1; }
# RUN steps get no network, so every dependency has to be in the build context
if ! docker build --network none --no-cache -t "$tag" "$dir" >"$log" 2>&1; then
  echo "BLOCKED: build failed with no network"; tail -15 "$log"; exit 1
fi
docker run -d --network none --name "$tag" "$tag" >/dev/null 2>"$log" || { echo "BLOCKED: container did not start"; cat "$log"; exit 1; }
t=0
while [ $t -lt "$wait" ]; do
  st=$(docker inspect -f '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' "$tag")
  case $st in
    "running healthy") echo "PASSED: built and healthy with --network none after ${t}s"; exit 0 ;;
    *unhealthy) echo "BLOCKED: healthcheck failed with no network"; docker logs --tail 15 "$tag" 2>&1; hc; exit 1 ;;
    exited*|dead*) echo "BLOCKED: service exited ($(docker inspect -f '{{.State.ExitCode}}' "$tag"))"; docker logs --tail 15 "$tag" 2>&1; exit 1 ;;
  esac
  sleep 1; t=$((t+1))
done
case $st in
  "running none") echo "PASSED: built and still running with --network none after ${wait}s (no HEALTHCHECK declared)"; exit 0 ;;
  *) echo "BLOCKED: not healthy after ${wait}s ($st)"; docker logs --tail 15 "$tag" 2>&1; hc; exit 1 ;;
esac
