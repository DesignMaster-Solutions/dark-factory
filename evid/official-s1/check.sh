#!/bin/sh
# usage: sh check.sh <stage>  - the event's own harness, isolated mode (as judged), one run at a time
s=${1:?stage}; out=/Users/alandebortolo/Dev/DesignMaster-USA/Hackathons/_ext/band-work/checks/s$s-$(date +%Y%m%d%H%M%S)
cd /Users/alandebortolo/Dev/DesignMaster-USA/Hackathons/_ext/starfield-buildathon-2026 && env -u DOCKER_HOST .venv/bin/python -m harness run --track exposure --repo /Users/alandebortolo/Dev/DesignMaster-USA/Hackathons/_ext/band-work/result --stage $s --mode isolated --out $out 2>&1 | tail -25
