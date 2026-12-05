#!/bin/zsh
# usage: run.sh <mandate.md> <A|B> <n> <outdir>
M=$1; J=$2; N=$3; O=$4; mkdir -p $O
export NVIDIA_API_KEY=${NVIDIA_API_KEY:?set NVIDIA_API_KEY} OPENCODE_DISABLE_CLAUDE_CODE=1
JA='@Planner Add is_even(n) to mathx.py, then is_odd(n) built on it. Check for both: `python3 -m pytest -q` passes with cases for 0, 1, -2 and 7.'
JB='@Planner Make the CSV export faster.'
[[ $J == A ]] && JOB=$JA || JOB=$JB
for i in $(seq 1 $N); do
  W=$(mktemp -d); H=$(mktemp -d)
  cat > $W/opencode.json <<'J'
{"$schema":"https://opencode.ai/config.json","provider":{"nim":{"npm":"@ai-sdk/openai-compatible","name":"NVIDIA NIM","options":{"baseURL":"https://integrate.api.nvidia.com/v1","apiKey":"{env:NVIDIA_API_KEY}"},"models":{"poolside/laguna-xs-2.1":{"name":"Laguna XS 2.1"}}}}}
J
  P="$(cat $M)

Room message from the person:
$JOB"
  ( cd $W && HOME=$H timeout 120 opencode run -m nim/poolside/laguna-xs-2.1 "$P" < /dev/null > $O/$J$i.txt 2>&1 ); echo "rc=$? files=$(ls $W | tr '\n' ' ')" >> $O/$J$i.txt
done
