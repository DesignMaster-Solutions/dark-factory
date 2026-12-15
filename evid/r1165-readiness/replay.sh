#!/bin/sh
# Run from the factory repository. Keep the disposable checkout for inspection.
set -eu
root=$(git rev-parse --show-toplevel)
cd "$root"
work=$(mktemp -d)
git init -q "$work"
git -C "$work" config user.name Fixture
git -C "$work" config user.email fixture@example.test
cp -R gate/test/ok "$work/stage-1"
git -C "$work" add stage-1
git -C "$work" commit -qm 'test: service without run instructions'
git show 40bb8401174e786e224fc48bd6d031fb00fc52c7:gate/offline.sh > "$work/before.sh"
cp gate/check.sh gate/offline.sh "$work/"
cd "$work"
echo 'docker build -t practice . && docker run --rm -p 8000:8000 practice' > stage-1/RUN.md
export DF_JOB='Deliver RUN.md'
probe() {
  echo "$1 / $2"
  DF_SEAT="$1" sh "$2" stage-1 15 --ready 8000 /health
}
git rev-parse HEAD
git status --short -- stage-1
probe checker before.sh
rc=0
probe checker offline.sh || rc=$?
[ "$rc" = 1 ]
probe builder offline.sh
git add stage-1/RUN.md
git commit -qm 'test: include run instructions'
git rev-parse HEAD
git status --short -- stage-1
probe checker offline.sh
