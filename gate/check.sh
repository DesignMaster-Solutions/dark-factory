#!/bin/sh
# Copy to the result repository root. The official isolated runner bind-mounts the
# kit and output folder from the host. Leave seat builds on their own daemon.
set -eu
stage=${1:?stage}
repo=$(CDPATH='' cd "$(dirname "$0")" && pwd -P)

# The harness labels working-tree results with HEAD, even with pending edits.
# Restrict the check to committed product folders. Runner files live at the root.
blocked() {
  echo "BLOCKED: $1"
  echo "Check exit: 1"
  exit 1
}
# Both readiness and integration use these revision checks.
check_revision() {
  current=$(git -C "$repo" rev-parse --verify HEAD) || blocked "commit the product before checking"
  [ "$current" = "$revision" ] || blocked "revision changed during review, rerun on the new commit"
  pending=$(git -C "$repo" status --porcelain --untracked-files=all --ignored -- 'stage-*') ||
    blocked "cannot inspect the product folders"
  if [ -n "$pending" ]; then
    blocked "commit product changes and keep generated files outside the stage folders
$(printf '%s\n' "$pending" | head -10)"
  fi
}
[ "$(git -C "$repo" rev-parse --show-toplevel)" = "$repo" ] || blocked "expected the result repository root"
# The readiness reviewer reuses the same boundaries without starting integration.
if [ "$stage" = --verify ]; then
  revision=${2:?expected revision}
  check_revision
  exit 0
fi
if [ -n "${DF_CHECK_SCOPE:-}" ]; then
  [ -f "$DF_CHECK_SCOPE" ] && [ "$(cat "$DF_CHECK_SCOPE")" = final ] ||
    blocked "integration is available only for the final item. Report the active item's check now."
fi
kit=${DF_KIT:?set DF_KIT to the absolute path of the event kit}
track=${DF_TRACK:?set DF_TRACK to the track for this room}
revision=$(git -C "$repo" rev-parse --verify HEAD) || blocked "commit the product before checking"

check_revision
# An earlier stage is final once the next specification is open. The runner names the commit that opened this one.
if [ -n "${DF_BASE:-}" ]; then
  i=1
  while [ "$i" -lt "$stage" ]; do
    git -C "$repo" diff --quiet "$DF_BASE" HEAD -- "stage-$i" ||
      blocked "stage-$i/ changed after this stage opened. Restore it with: git checkout $DF_BASE -- stage-$i"
    i=$((i + 1))
  done
fi
echo "Checking revision: $revision"
mkdir -p "$repo/../checks"
run=$(mktemp -d "$repo/../checks/s$stage-XXXXXX")
cd "$kit"
rc=0
# Leftovers of killed checks can exhaust the Docker networks this machine shares (run 15).
sweep="$(dirname "${DF_QUARTERS:-.}")/sweep.py"
[ ! -f "$sweep" ] || env -u DOCKER_HOST python3 -I "$sweep" || :
env -u DOCKER_HOST .venv/bin/python -m harness run --track "$track" --repo "$repo" \
  --stage "$stage" --mode isolated --out "$run/out" >"$run/check.log" 2>&1 || rc=$?
check_revision
# Keep paths and later probe results out of the room. The full log stays with the operator.
grep -E "^(highest contiguous stage:|claimed stage:)" "$run/check.log" || :
if [ "$rc" -ne 0 ]; then
  # The seat cannot read sibling folders. Relay failures for the current stage
  # without disclosing the next stage's probe or asking the seat to leave its repo.
  if [ -f "$run/out/stage-$stage.log" ]; then
    # The HTTP reason can distinguish a bad method from an absent endpoint.
    # Retain the failure detail without advertising the kit as a workspace path.
    awk '
      BEGIN { q = sprintf("%c", 39); arg = "[a-z_][a-z_0-9]* = (" q "[^" q "]*" q "|-?[0-9.]+)"; own = 1 }
      # Only the arguments of the test itself, listed before its first source line; helpers below repeat theirs.
      /^_{3,} / { own = 1 }
      /^>/ { own = 0 }
      # A check repeated over several inputs names the failing one only here; run 13 fixed the wrong input for 8 h.
      own && /^[a-z_][a-z_0-9]* = / {
        s = $0; found = ""
        while (match(s, arg)) { found = found (found ? ", " : "") substr(s, RSTART, RLENGTH); s = substr(s, RSTART + RLENGTH) }
        if (found) print "Case: " substr(found, 1, 300)
      }
      # The statement under test shows the request that was refused; run 11 guessed at it four times.
      /^> .*"/ && !/resp\.status_code/ { sub(/^> +/, ""); print "Request: " substr($0, 1, 400) }
      # A call made below the test (a helper, the harness) is shown only in its own frame; run 17 tuned
      # serialization for 4 h while the reset hung and the room saw only the timeout.
      frame { frame = 0; s = $0; sub(/^ +/, "", s)
              if (s == "???") line = "In: " at; else if (s ~ /\("\//) line = "Request: " substr(s, 1, 400); else line = ""
              if (line != "" && !seen[line]++) print line }
      /^[^ >E].*\.py:[0-9]+: in [A-Za-z_]/ && !/site-packages|\/lib\/python/ { at = $0; sub(/^.*\//, "", at); frame = 1 }
      /^resp = <Response \[/ { print substr($0, 1, 250) }
      # The summary line cuts the message; the E line has the whole assertion (Exposure run 3).
      /^E +[A-Za-z_.0-9]*(Error|assert)/ { sub(/^E +/, ""); print substr($0, 1, 600) }
      /^(FAILED |ERROR )/ {
        sub(/^[A-Z]+ [^ ]+\.py[^ ]* - /, "FAILED ")
        print substr($0, 1, 250)
      }
      /^[0-9]+ failed/ { print substr($0, 1, 250) }
    ' "$run/out/stage-$stage.log" | tail -40
  elif grep -q "^harness could not complete:" "$run/check.log"; then
    grep -m1 "^harness could not complete:" "$run/check.log" | cut -c1-400
    echo "The check could not start the service, which is not a fault in the service. Run the check again; report the line above if it repeats."
  fi
  echo "Check exit: $rc"
  exit "$rc"
fi
if ! grep -Eq "^claimed stage: $stage([[:space:]]|$)" "$run/check.log"; then
  echo "Check exit: 1"
  exit 1
fi
# The shipped checks are a small sample. Whole quarters find what they never ask.
if [ -f "$kit/challenges/$track/test/world_$stage.py" ]; then
  env -u DOCKER_HOST .venv/bin/python "${DF_QUARTERS:?set DF_QUARTERS to gate/quarters.py}" "$kit" "$track" "$stage" "$repo" \
    2>>"$run/check.log" || rc=$?
  check_revision
fi
echo "Check exit: $rc"
exit "$rc"
