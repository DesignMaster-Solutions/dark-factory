#!/bin/sh
# The room message for one stage, from the event kit's own files. It carries that specification and the earlier
# ones it extends, never a later one.   usage: DF_KIT=<kit> DF_TRACK=<track> dispatch.sh <stage>
set -eu
n=${1:?stage}
spec=${DF_KIT:?set DF_KIT}/challenges/${DF_TRACK:?set DF_TRACK}/spec
if [ "$n" = 1 ]; then
  printf '%s\n\n' '@Planner Build the service described below in stage-1/ of this repository. It contains the event scaffold. Commit each change to git. Include the full revision in each handoff. Use the specification, not the tests.'
else
  p=$((n - 1))
  printf '%s\n' "@Planner Extend the finished service of stage-$p/ to the stage $n specification, in stage-$n/ of this repository. stage-$n/ starts as a copy and then grows. Leave every earlier stage folder as it is. Commit each change to git. Include the full revision in each handoff. Use the specification, not the tests. The earlier specifications still apply and follow first, the new one is last."
  printf 'Start from: `cp -R stage-%s stage-%s`\n\n' "$p" "$n"
fi
i=1
while [ "$i" -le "$n" ]; do cat "$spec/stage-$i.md"; echo; i=$((i + 1)); done
if [ -f "${DF_KIT}/challenges/$DF_TRACK/test/world_$n.py" ]; then
  printf '%s\n' "The final check also plays simulated quarters against the service, with a restart in the middle. Every rule must hold on every day, and the plans must lose at most ${DF_MAX_LOSS:-75}% of what the starting policy loses."
fi
printf '\n%s\n%s\n' "Startup check: \`sh offline.sh stage-$n 60 --ready 8080 /health\`" "Check: \`sh check.sh $n\` prints \`claimed stage: $n\`."
