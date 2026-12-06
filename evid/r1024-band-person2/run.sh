#!/bin/zsh
# R1024b: person posts the job, Planner mandate never waits for the person (band:df-poster), after 5c36931. Same job as R1016.
set -u; R=${0:A:h}; cd $R/../../band
ROOM=$(uv run python new_room.py | awk '/^room /{print $2}'); W=$(mktemp -d)
echo "room $ROOM workspace $W" > $R/meta.txt
DF_ROOM=$ROOM zsh seats.sh $W $R
sleep 20; uv run python live.py kickoff $ROOM
SECONDS=0; until grep -q 'Job closed' $R/room.txt 2>/dev/null || (( SECONDS > 420 )); do sleep 20; uv run python live.py dump $ROOM > $R/room.txt 2>$R/dump.err; done
uv run python live.py dump $ROOM > $R/room.txt 2>$R/dump.err
kill $(cat $R/pids) 2>/dev/null; uv run python live.py leave $ROOM > $R/leave.txt 2>&1
(cd $W && python3 -m pytest -q > $R/final_pytest.txt 2>&1); echo "fim rc=0" >> $R/meta.txt
