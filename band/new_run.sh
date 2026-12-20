#!/bin/zsh
# One scored-shape run: fresh repository with the event scaffold, then one fresh room per stage, detached and with no
# input in between. A stage opens only when our own check of the one before it passed. Prints the run directory.
# usage: DF_KIT=<event kit> DF_TRACK=<track> [DF_STAGES="1 2 3 4"] zsh band/new_run.sh <new-directory> [room-timeout-seconds]
# result: <dir>/run-<stage>/ per room, <dir>/meta.txt and <dir>/result.txt at the end (evid/watch-run.sh <dir>)
set -eu
D=${0:A:h}
# Other teams can bring their own identities without Clauditor. See band/SETUP.md.
if [[ ${1:-} == --help ]]; then cat "$D/SETUP.md"; exit 0; fi
if [[ ${1:-} == --check ]]; then exec python3 "$D/team_config.py" --check; fi
if (( ${+DF_BAND_CONFIG} )) && [[ ${DF_LOOP:-} != 1 ]]; then
  DF_WS="${1:A}/result" python3 "$D/team_config.py" --check >&2
fi
if [[ ${DF_LOOP:-} != 1 ]]; then
  X=${1:A}; MAX=${2:-28800}  # run 12 first kept every rule when its 4 h were over
  export DF_KIT=${DF_KIT:A} DF_TRACK DF_WS=$X/result DF_QUARTERS=${D:h}/gate/quarters.py DF_LOOP=1
  [[ -d $DF_KIT/challenges/$DF_TRACK/spec ]]
  mkdir "$X"; mkdir -p "$DF_WS/stage-1"
  cp "$DF_KIT"/scaffold/{Dockerfile,app.py,passwords.py} "$DF_WS/stage-1/"
  printf '%s\n' opencode.json offline.sh check.sh __pycache__/ > "$DF_WS/.gitignore"
  git -C "$DF_WS" init -q -b main
  # Builder is the only seat allowed to commit, so the history names it and not the machine's owner.
  git -C "$DF_WS" config user.name 'DF Builder'; git -C "$DF_WS" config user.email builder@example.test
  git -C "$DF_WS" add -A; git -C "$DF_WS" -c user.name='DF setup' commit -qm 'chore: start from the event scaffold'
  cp "$D/../gate/check.sh" "$DF_WS/check.sh"
  nohup zsh "$D/new_run.sh" "$X" "$MAX" --daemon > "$X/runner.log" 2>&1 < /dev/null &
  print -r -- "$X"
  exit 0
fi
X=$1; MAX=$2
trap 'print -r -- ": fim rc=$?" >> "$X/meta.txt"' EXIT
trap 'exit 143' TERM  # without it a TERM skips the EXIT trap and the watch waits forever (run 12)
# A build turn writes the service and tries it: 22 min in the 16 Dec bench. A review builds, plays quarters and tries rules.
export DF_TIMEOUT_BUILDER=${DF_TIMEOUT_BUILDER:-1500} DF_TIMEOUT_CHECKER=${DF_TIMEOUT_CHECKER:-1200}
done_stages=''
for n in ${=DF_STAGES:-1 2 3 4}; do
  export DF_BASE=$(git -C "$DF_WS" rev-parse HEAD) DF_JOB="$(sh "$D/dispatch.sh" $n)"
  export DF_FINAL="cmp '${D:h}/gate/check.sh' '$DF_WS/check.sh' && DF_QUARTER_SECONDS=1200 sh '$DF_WS/check.sh' $n"
  print -r -- "stage $n opened at $(date '+%F %T') on $DF_BASE" >> "$X/meta.txt"
  zsh "$D/rehearse.sh" "$X/run-$n" "$MAX" || true
  # A room that ran out of words can still leave a good folder: our own check decides, the room's end is recorded.
  grep -q 'add_rc=0.*integrity_rc=0' "$X/run-$n/result.txt" 2>/dev/null || break
  done_stages+="$n "
done
print -r -- "stages passed: ${done_stages:-none}" | tee "$X/result.txt"
[[ -n $done_stages ]]
