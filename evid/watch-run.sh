#!/bin/sh
# Reminder watch for one Exposure run directory: 0 = result.txt written, 2 = runner ended rc!=0 without it, 1 = still running.
run=${1:?run directory}
[ -s "$run/result.txt" ] && exit 0
if grep -q '^: fim rc=' "$run/meta.txt" 2>/dev/null; then
  grep '^: fim rc=' "$run/meta.txt" | tail -1
  exit 2
fi
exit 1
