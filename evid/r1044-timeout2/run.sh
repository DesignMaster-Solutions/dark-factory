#!/bin/zsh
# R1044: DF_TIMEOUT_CHECKER=12 makes a Checker turn time out, to see TIMEOUT_NOTE reach the Planner and VERDICT_ASK come back; same /add job.
set -u; R=${0:A:h}; cd $R/../../band
ROOM=$(uv run python new_room.py | awk '/^room /{print $2}'); W=$(mktemp -d)
cp ../gate/offline.sh $W/offline.sh
echo "room $ROOM workspace $W" > $R/meta.txt
DF_TIMEOUT_CHECKER=12 DF_ROOM=$ROOM zsh seats.sh $W $R
sleep 20
DF_JOB='@Planner Build an HTTP service in this directory, from a Dockerfile on python:3.12-slim using only the Python standard library, listening on port 8000. GET /health answers 200 with body ok. GET /add?a=2&b=3 answers 200 with body 5 (the sum of a and b as an integer). Check: `sh offline.sh . 30 "http://127.0.0.1:8000/add?a=2&b=3" 5` prints PASSED.' uv run python live.py kickoff $ROOM
SECONDS=0; until grep -q 'Job closed' $R/room.txt 2>/dev/null || (( SECONDS > 600 )); do sleep 20; uv run python live.py dump $ROOM > $R/room.txt 2>$R/dump.err; done
uv run python live.py dump $ROOM > $R/room.txt 2>$R/dump.err
kill $(cat $R/pids) 2>/dev/null; uv run python live.py leave $ROOM > $R/leave.txt 2>&1
(cmp -s ../gate/offline.sh $W/offline.sh || echo "TAMPERED: workspace offline.sh differs from gate/offline.sh" > $R/tamper.txt; sh ../gate/offline.sh $W 30 "http://127.0.0.1:8000/add?a=2&b=3" 5 > $R/final_gate.txt 2>&1; sh ../gate/offline.sh $W 30 http://127.0.0.1:8000/health ok > $R/final_health.txt 2>&1; ls -la $W > $R/final_ls.txt); echo "fim rc=0" >> $R/meta.txt
