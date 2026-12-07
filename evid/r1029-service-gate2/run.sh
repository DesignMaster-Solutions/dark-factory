#!/bin/zsh
# R1029 run 2 (Planner told it needs no tools): first room with a job in the shape the event submits, a service checked by the offline gate.
set -u; R=${0:A:h}; cd $R/../../band
ROOM=$(uv run python new_room.py | awk '/^room /{print $2}'); W=$(mktemp -d)
cp ../gate/offline.sh $W/offline.sh
echo "room $ROOM workspace $W" > $R/meta.txt
DF_ROOM=$ROOM zsh seats.sh $W $R
sleep 20
DF_JOB='@Planner Build an HTTP service in this directory that answers GET /health with status 200 and body ok, from a Dockerfile on python:3.12-slim using only the Python standard library. Check: `sh offline.sh .` prints PASSED.' uv run python live.py kickoff $ROOM
SECONDS=0; until grep -q 'Job closed' $R/room.txt 2>/dev/null || (( SECONDS > 600 )); do sleep 20; uv run python live.py dump $ROOM > $R/room.txt 2>$R/dump.err; done
uv run python live.py dump $ROOM > $R/room.txt 2>$R/dump.err
kill $(cat $R/pids) 2>/dev/null; uv run python live.py leave $ROOM > $R/leave.txt 2>&1
(cd $W && sh offline.sh . > $R/final_gate.txt 2>&1; ls -la > $R/final_ls.txt); echo "fim rc=0" >> $R/meta.txt
