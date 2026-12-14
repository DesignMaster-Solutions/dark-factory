# R1155: the official toy harness on stage-1, on Docker Desktop (not the room's dind); pass = claimed stage 1 at 100%
cd /Users/alandebortolo/Dev/DesignMaster-USA/Hackathons/_ext/starfield-buildathon-2026 || exit 2
out=$(env -u DOCKER_HOST .venv/bin/python -m harness run --track toy --repo /Users/alandebortolo/Dev/DesignMaster-USA/Hackathons/_ext/band-work/toy-result --stage 1 --out /Users/alandebortolo/Dev/DesignMaster-USA/Hackathons/_ext/band-work/checks/toy-s1-after 2>&1)
print -r -- "$out"; grep -E 'passed|failed' /Users/alandebortolo/Dev/DesignMaster-USA/Hackathons/_ext/band-work/checks/toy-s1-after/stage-1.log | tail -1
print -r -- "$out" | grep -q 'claimed stage: 1 (100%'
