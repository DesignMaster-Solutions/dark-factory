#!/bin/zsh
# One scored-shape run: fresh repository with the event scaffold, fresh room, detached. Prints the run directory.
# usage: DF_KIT=<event kit> DF_TRACK=<track> zsh band/new_run.sh <new-directory> [room-timeout-seconds]
set -eu
D=${0:A:h}; X=${1:A}; MAX=${2:-14400}
export DF_KIT=${DF_KIT:A} DF_TRACK DF_WS=$X/result
mkdir "$X"; mkdir -p "$DF_WS/stage-1"
cp "$DF_KIT"/scaffold/{Dockerfile,app.py,passwords.py} "$DF_WS/stage-1/"
printf '%s\n' opencode.json offline.sh check.sh __pycache__/ > "$DF_WS/.gitignore"
git -C "$DF_WS" init -q -b main
# Builder is the only seat allowed to commit, so the history names it and not the machine's owner.
git -C "$DF_WS" config user.name 'DF Builder'; git -C "$DF_WS" config user.email builder@example.test
git -C "$DF_WS" add -A; git -C "$DF_WS" -c user.name='DF setup' commit -qm 'chore: start from the event scaffold'
cp "$D/../gate/check.sh" "$DF_WS/check.sh"
export DF_JOB="$(sh "$D/../evid/r1162-startup/dispatch.sh")"
export DF_FINAL="cmp '${D:h}/gate/check.sh' '$DF_WS/check.sh' && sh '$DF_WS/check.sh' 1"
# A build turn writes the service and tries it: 22 min in the 16 Dec bench.
export DF_TIMEOUT_BUILDER=${DF_TIMEOUT_BUILDER:-1500} DF_TIMEOUT_CHECKER=${DF_TIMEOUT_CHECKER:-600}
nohup zsh "$D/rehearse.sh" "$X/run" "$MAX" > "$X/runner.log" 2>&1 < /dev/null &
print -r -- "$X"
