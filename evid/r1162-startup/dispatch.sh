#!/bin/sh
# Rebuild the exact practice dispatch from the pinned event kit.
set -eu
printf '%s\n\n' '@Planner Build the service described below in stage-1/ of this repository. It contains the event scaffold. Commit each change to git. Include the full revision in each handoff. Use the specification, not the tests.'
cat "${DF_KIT:?set DF_KIT}/challenges/${DF_TRACK:-toy}/spec/stage-1.md"
printf '\n%s\n%s\n' 'Startup check: `sh offline.sh stage-1 60 --ready 8080 /health`' 'Check: `sh check.sh 1` prints `claimed stage: 1`.'
