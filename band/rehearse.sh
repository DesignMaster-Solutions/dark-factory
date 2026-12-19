#!/bin/zsh
# One fresh BAND rehearsal. Exit 0 requires closure and both trusted HTTP gates.
# usage: [DF_JOB=<room message>] [DF_WS=<job folder>] [DF_FINAL=<final check cmd>] zsh band/rehearse.sh <new-output-directory> [room-timeout-seconds]
set -eu
D=${0:A:h}
R=${1:A}
MAX=${2:-600}
mkdir "$R"  # Refuse reuse: an old room.txt must never close a new room.
cp "$D/rehearse.sh" "$R/runner.sh"
cd "$D"
ROOM=''
# R1058: room 1's Checker stopped an unrelated container on the shared Docker Desktop daemon.
# Each rehearsal gets its own daemon (docker:dind); the seats and both gates reach Docker only through
# DOCKER_HOST. shortcut: an agent that names the host socket by path still reaches it; a VM per run would not.
DIND=df-dind-$$
cleanup() {
  local result=$?
  trap - EXIT INT TERM
  if [[ -f "$R/pids" ]]; then
    while read -r pid; do kill "$pid" 2>/dev/null || true; done < "$R/pids"
  fi
  if [[ -n "$ROOM" ]]; then
    timeout 45 uv run python live.py leave "$ROOM" > "$R/leave.txt" 2>&1 || result=1
    # live.py reports removal exceptions in stdout but may still exit zero.
    if grep -q 'not removed:' "$R/leave.txt"; then result=1; fi
  fi
  env -u DOCKER_HOST docker rm -fv "$DIND" > "$R/dind-rm.txt" 2>&1 || true
  print -r -- ": fim rc=$result" >> "$R/meta.txt"
  exit "$result"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
# R1160: in run 6e35370e the Builder left result/ for its parent and looped on git add there (40+ declined calls),
# drawn by the sibling repo toy-result/. The job folder must be its own repository with no other repository beside it.
if [[ -n ${DF_WS:-} ]]; then
  [[ $(git -C "$DF_WS" rev-parse --show-toplevel 2>/dev/null) == ${DF_WS:A} ]] || {
    print -r -- "job folder $DF_WS is not its own git repository" >> "$R/meta.txt"; exit 1; }
  for s in ${DF_WS:A:h}/*/.git(N); do
    [[ ${s:h} == ${DF_WS:A} ]] || { print -r -- "job folder $DF_WS sits beside another repository ${s:h}" >> "$R/meta.txt"; exit 1; }
  done
fi
docker run -d --privileged --name "$DIND" -p 127.0.0.1::2375 -p 127.0.0.1:18080:18080 -e DOCKER_TLS_CERTDIR= docker:dind > "$R/dind.txt" 2>&1
export DOCKER_HOST=tcp://$(docker port "$DIND" 2375/tcp | head -1)
up=1
for i in {1..90}; do docker info > /dev/null 2>&1 && { up=0; break; }; sleep 1; done
(( up == 0 )) || { print -r -- "dedicated Docker daemon $DIND never answered at $DOCKER_HOST" >> "$R/dind.txt"; exit 1; }
print -r -- "docker $DOCKER_HOST ($DIND)" >> "$R/dind.txt"
# Exposure runs 23 and 24 (19 Dec): app.band.ai answered 502 / hung on room creation and both runs ended in 4 min.
for try in 1 2 3; do
  timeout 60 uv run python new_room.py > "$R/create.txt" 2>&1 && break
  print -r -- "create try $try rc=$? at $(date +%T)" >> "$R/dind.txt"; sleep 60
done
ROOM=$(awk '/^room /{print $2}' "$R/create.txt")
[[ -n "$ROOM" ]]
W=${DF_WS:-$(mktemp -d)}  # DF_WS: an existing job folder (toy practice, R1155)
cp ../gate/offline.sh "$W/offline.sh"
print -r -- "room $ROOM workspace $W" > "$R/meta.txt"
DF_ROOM=$ROOM timeout 180 zsh seats.sh "$W" "$R"
sleep 20
DF_JOB=${DF_JOB:-'@Planner Build an HTTP service in this directory, from a Dockerfile on python:3.12-slim using only the Python standard library, listening on port 8000. GET /health answers 200 with body ok. GET /add?a=2&b=3 answers 200 with body 5 (the sum of a and b as an integer). Check: `sh offline.sh . 30 "http://127.0.0.1:8000/add?a=2&b=3" 5` prints PASSED.'} timeout 60 uv run python live.py kickoff "$ROOM" > "$R/kickoff.txt" 2>&1
SECONDS=0
closed=1
dump_fails=0
while (( SECONDS < MAX )); do
  # Exposure run 4 (c3674bac): one dump over 45 s ended the room through set -e. A failed read keeps the
  # last timeline and retries; 18 in a row (about 15 min) end the watch and go to the final checks.
  # Exposure run 22: a BAND API blip failed six reads in 3 min and cut the room 2 h 20 min before its cap.
  if timeout 45 uv run python live.py dump "$ROOM" > "$R/room.next" 2> "$R/dump.err"; then
    mv "$R/room.next" "$R/room.txt"; dump_fails=0
  else
    print -r -- "dump rc=$? at $(date +%T)" >> "$R/dump-fails.txt"
    (( ++dump_fails < 18 )) || break
    sleep 10; continue
  fi
  # A terminal blocker is a failed run. Keep the final checks and cleanup below.
  if grep -Eq '^[0-9:]+ \[DF Planner\] (@\[\[[^]]+\]\][^ ]* )?Job blocked\.' "$R/room.txt"; then break; fi
  if grep -Eq '(^|\[DF Planner\] )Job closed([.!]|$)' "$R/room.txt"; then closed=0; break; fi
  sleep 10
done
# Stop writes before inspecting the workspace. EXIT also cleans up on earlier failure.
while read -r pid; do kill "$pid" 2>/dev/null || true; done < "$R/pids"
integrity=0
cmp -s ../gate/offline.sh "$W/offline.sh" || { print 'TAMPERED: workspace gate differs' > "$R/tamper.txt"; integrity=1; }
add=0
health=0
if [[ -n ${DF_FINAL:-} ]]; then  # DF_FINAL: the job's own final check (e.g. the official harness on the toy), run by us, not by a seat
  timeout 1800 zsh -c "$DF_FINAL" > "$R/final_gate.txt" 2>&1 || add=$?
else
  timeout 120 sh ../gate/offline.sh "$W" 30 'http://127.0.0.1:8000/add?a=2&b=3' 5 > "$R/final_gate.txt" 2>&1 || add=$?
  timeout 120 sh ../gate/offline.sh "$W" 30 'http://127.0.0.1:8000/health' ok > "$R/final_health.txt" 2>&1 || health=$?
fi
print -r -- "closed_rc=$closed add_rc=$add health_rc=$health integrity_rc=$integrity" | tee "$R/result.txt"
(( closed == 0 && add == 0 && health == 0 && integrity == 0 ))
