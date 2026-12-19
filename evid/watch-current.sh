#!/bin/sh
# Reminder watch on the run named in /tmp/run23path; 1 while it still names a run already handled ($1, e.g. run26).
p=$(cat /tmp/run23path 2>/dev/null)
case "$p" in ""|*"$1"*) exit 1;; esac
exec sh "$(dirname "$0")/watch-run.sh" "$p"
