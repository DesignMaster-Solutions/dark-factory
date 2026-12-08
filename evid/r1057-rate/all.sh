#!/bin/zsh
R=${0:A:h}
rc=0
for i in 1 2 3; do
    if [[ ! -f "$R/$i/run.sh" ]]; then
        print -u2 -- "Missing rehearsal script: $R/$i/run.sh"
        (( rc == 0 )) && rc=2
        continue
    fi
    zsh "$R/$i/run.sh" > "$R/$i/run.out" 2>&1
    room_rc=$?
    if (( room_rc != 0 && rc == 0 )); then
        rc=$room_rc
    fi
done
print -r -- ": fim rc=$rc" > "$R/done.txt"
exit "$rc"
