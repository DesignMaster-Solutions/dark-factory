#!/bin/sh
# Rule 05 of the event: the service must build and run from a clean container with no outbound network.
# usage: gate/offline.sh <dir with a Dockerfile> [seconds to wait, default 30] [url inside the container] [exact body]
# Prints PASSED or BLOCKED plus the evidence, for Checker to paste in the room. Exit 0 = PASSED.
set -u
dir=$1; wait=${2:-30}; url=${3:-}; body=${4:-}; tag=df-offline-$$; log=$(mktemp)
cleanup() { docker rm -f "$tag" >/dev/null 2>&1; docker rmi -f "$tag" >/dev/null 2>&1; rm -f "$log"; }
trap cleanup EXIT
# R1032: Builder wrote HEALTHCHECK CMD --interval=2s ..., so the test was "--interval=2s" and the gate said only "starting"
hc() {
  test=$(docker inspect -f "{{json .Config.Healthcheck.Test}}" "$tag")
  echo "healthcheck: $test"
  case $test in *\"--*) echo "fix: HEALTHCHECK options must come before CMD (HEALTHCHECK --interval=2s CMD ...)";; esac
  case $test in *curl*|*wget*) echo "fix: python:*-slim has no curl or wget; probe with python -c urllib.request";; esac
}
# R1033: room 668dcdea served JSON on port 5000 and still PASSED: "running" proves nothing about the job
pass() {
  [ -z "$url" ] && { echo "$1"; exit 0; }
  got=$(docker exec "$tag" python3 -c "import sys,urllib.request as u;r=u.urlopen(sys.argv[1],timeout=5);print(r.status);sys.stdout.write(r.read().decode())" "$url" 2>&1)
  [ "$got" = "200
$body" ] && { echo "$1; GET $url = 200, body $body"; exit 0; }
  echo "BLOCKED: GET $url wanted 200 and body $body, got:"; echo "$got" | tail -5; exit 1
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
    "running healthy") pass "PASSED: built and healthy with --network none after ${t}s" ;;
    *unhealthy) echo "BLOCKED: healthcheck failed with no network"; docker logs --tail 15 "$tag" 2>&1; hc; exit 1 ;;
    exited*|dead*) echo "BLOCKED: service exited ($(docker inspect -f '{{.State.ExitCode}}' "$tag"))"; docker logs --tail 15 "$tag" 2>&1; exit 1 ;;
  esac
  sleep 1; t=$((t+1))
done
case $st in
  "running none") pass "PASSED: built and still running with --network none after ${wait}s (no HEALTHCHECK declared)" ;;
  *) echo "BLOCKED: not healthy after ${wait}s ($st)"; docker logs --tail 15 "$tag" 2>&1; hc; exit 1 ;;
esac
