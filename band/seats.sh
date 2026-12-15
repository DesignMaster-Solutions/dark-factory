#!/bin/zsh
# Start the three seats: one `opencode serve` per seat on a shared workspace, one BAND agent each.
# usage: [DF_ROOM=<room>] seats.sh <workspace> <logdir> [seats-only]   (DF_ROOM: answer only that room) keys: Clauditor vault band:df-<seat>, env:NVIDIA_API_KEY (free API Catalog)
# stop: kill $(cat <logdir>/pids)   (only the processes this script started)
set -eu
W=${1:A}; L=${2:A}; ONLY=${3:-}; D=${0:A:h}; mkdir -p $W $L
H=$(mktemp -d)  # clean HOME: the machine-wide OpenCode AGENTS.md must not leak into the seats (measured 5 Dec)
export NVIDIA_API_KEY=${NVIDIA_API_KEY:-$(cld vault get env:NVIDIA_API_KEY)} OPENCODE_DISABLE_CLAUDE_CODE=1
C=$(mktemp -d)/agent_config.yaml; : > $C; chmod 600 $C
for s in planner builder checker; do
  printf 'df_%s:\n  agent_id: "%s"\n  api_key: "%s"\n' $s "$(cld vault get band:df-$s --field username)" "$(cld vault get band:df-$s)" >> $C
done
[[ -f $W/opencode.json ]] || cat > $W/opencode.json <<'J'
{"$schema":"https://opencode.ai/config.json","provider":{"nim":{"npm":"@ai-sdk/openai-compatible","name":"NVIDIA NIM","options":{"baseURL":"https://integrate.api.nvidia.com/v1","apiKey":"{env:NVIDIA_API_KEY}"},"models":{"poolside/laguna-xs-2.1":{"name":"Laguna XS 2.1"}}}}}
J
p=4096
for s in planner builder checker; do
  # R999: the Planner wrote the product itself, fresh session or not. Its server gets no edit and no shell
  # (checked 5 Dec on 1.18.30: GET /config shows permission edit/bash deny with OPENCODE_CONFIG, None without).
  # R1027: room 7dfad0d8, the Planner handed the whole job to a "general" subagent via task, which has its own
  # permissions, then asked the person to run pytest. No subagent either.
  # R1030: room 5f027082, the Checker edited app.py twice (port 80 to 8888) while judging it: it runs checks, never edits
  # Separate files outside the result tree. Both the seat and its shell inherit this path.
  if [[ ${DF_JOB:-} == *"Startup check:"* && $s != planner ]]; then
    export DF_SEAT="$s" DF_CHECK_SCOPE="$H/$s.scope"
  fi
  O=$H/opencode-$s.json
  case $s in planner) echo '{"permission":{"edit":"deny","bash":"deny","task":"deny"}}' ;; checker|builder) python3 "$D/checker_config.py" "$s" ;; esac > $O
  if [[ -z $ONLY ]]; then cd $W; HOME=$H OPENCODE_CONFIG=$O nohup opencode serve --hostname=127.0.0.1 --port=$p > $L/opencode-$s.log 2>&1 & echo $! >> $L/pids; fi
  until curl -s -m 2 -o /dev/null http://127.0.0.1:$p/ || (( SECONDS > 60 )); do sleep 1; done  # seat needs its server up
  cd $D; nohup uv run python seat.py $s $p $W $C > $L/seat-$s.log 2>&1 & echo $! >> $L/pids
  p=$((p+1))
done
echo "seats up; logs and pids in $L"
