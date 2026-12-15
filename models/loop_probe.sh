#!/bin/zsh
# Full Planner -> Builder -> Checker loop without BAND: one shared workspace, a plain-text room,
# and each message routed to the seat named by its last @mention (what BAND's mention-scoped delivery does).
# usage: loop_probe.sh <outdir> [max_turns]   (NVIDIA_API_KEY in env; nothing is paid)
# shortcut: room is a text file, not BAND; replace with the BAND room export once the desktop seats are live.
set -u; setopt pipefail
O=$1; MAX=${2:-12}; mkdir -p $O; R=$O/room.txt; : > $R
export NVIDIA_API_KEY=${NVIDIA_API_KEY:?set NVIDIA_API_KEY} OPENCODE_DISABLE_CLAUDE_CODE=1
D=${0:A:h:h}
W=$(mktemp -d); H=$(mktemp -d); echo "workspace $W" > $O/meta.txt
cat > $W/opencode.json <<'J'
{"$schema":"https://opencode.ai/config.json","provider":{"nim":{"npm":"@ai-sdk/openai-compatible","name":"NVIDIA NIM","options":{"baseURL":"https://integrate.api.nvidia.com/v1","apiKey":"{env:NVIDIA_API_KEY}"},"models":{"poolside/laguna-xs-2.1":{"name":"Laguna XS 2.1"}}}}}
J
JOB='@Planner Add is_even(n) to mathx.py, then is_odd(n) built on it. Check for both: `python3 -m pytest -q` passes with cases for 0, 1, -2 and 7.'
print -r -- "[Person] $JOB" >> $R
seat=Planner; t=0
while (( t < MAX )); do
  t=$((t+1)); s0=$SECONDS
  m=${(L)seat}
  instructions=$(cat "$D/mandates/df-$m.md") || exit 1
  P="${instructions//\{\{workspace\}\}/$W}

You are the $seat seat. Below is the shared room, oldest first. Reply with your next room message only.

$(if [[ $seat != Planner ]]; then python3 $D/band/scope.py < $R; else cat $R; fi)"
  # same Planner restriction as band/seats.sh (R999: the Planner wrote the product itself)
  [[ $seat == Planner ]] && C=$H/planner.json || C=$H/other.json
  [[ -f $C ]] || { [[ $seat == Planner ]] && echo '{"permission":{"edit":"deny","bash":"deny"}}' > $C || echo '{}' > $C; }
  out=$( cd $W && HOME=$H OPENCODE_CONFIG=$C timeout 240 opencode run -m nim/poolside/laguna-xs-2.1 "$P" < /dev/null 2>&1 | sed $'s/\x1b\\[[0-9;]*m//g' | tail -c 3000 )
  rc=$?
  # R1121: after Checker PASSED, a close that names only this seat is recorded for the person.
  if [[ $seat == Planner ]]; then
    out=$(python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); from scope import planner_post; sys.stdout.write(planner_post(sys.stdin.read(), open(sys.argv[2]).read()))' "$D/band" "$R" <<< "$out")
  fi
  print -r -- "
[$seat] $out" >> $R
  # route by the LAST seat mention in the reply; none = addressed to the person -> loop ends
  next=$(print -r -- "$out" | grep -oE '@(Planner|Builder|Checker)' | tail -1 | tr -d @)
  [[ $seat == Builder ]] && next=Checker  # band/route.py next_seat: Builder always hands to Checker (R1005, R1011)
  # band/route.py next_seat (R1010): an unaddressed Checker verdict goes to Planner on PASSED, else back to Builder
  if [[ -z $next && $seat == Checker ]]; then print -r -- "$out" | grep -q "PASSED" && ! print -r -- "$out" | grep -qiE "fail|blocked|\\?" && next=Planner || next=Builder; fi
  # band/route.py: no seat named and not a closing verdict -> back to whoever spoke (stock BAND)
  if [[ -z $next && -n ${prev:-} ]] && ! { print -r -- "$out" | grep -qiE "\\b(passed|complete|completed|done)\\b" && ! print -r -- "$out" | grep -qiE "fail|blocked|\\?"; }; then next=$prev; fi
  print -r -- "turn $t $seat -> ${next:-Person} rc=$rc ${$((SECONDS-s0))}s" >> $O/meta.txt
  [[ -z $next || $next == $seat ]] && break
  prev=$seat; seat=$next
done
( cd $W && timeout 60 python3 -m pytest -q 2>&1 | tail -3 ) > $O/final_pytest.txt
ls $W >> $O/meta.txt
