"""Build the OpenCode reviewer or builder policy before a seat starts."""
import json
import os
import re
import sys

builder = sys.argv[1:] == ["builder"]
if sys.argv[1:] not in ([], ["builder"], ["checker"]):
    raise SystemExit("Expected builder or checker")

job = os.environ.get("DF_JOB", "")
rules = {"edit": "deny", "task": "deny"}
if "Startup check:" in job:
    probe = re.search(r"^Startup check: *`(sh offline\.sh (?:\.|[\w-]+) \d+ --ready \d+ /[\w/-]+)` *$", job, re.M)
    check = re.search(r"^Check: *`(sh check\.sh \d+)`", job, re.M)
    if not probe or not check:
        raise SystemExit("Staged dispatch requires an explicit readiness probe and final check")
    # Start with a general deny (last match wins). Only Builder can edit and commit.
    rules["bash"] = {"*": "deny", "git rev-parse HEAD": "allow", "git status --short": "allow",
                     probe.group(1): "allow", check.group(1): "allow"}
    rules["external_directory"] = "deny"
    if builder:
        del rules["edit"]
        rules["bash"].update({"git add -A": "allow", "git commit -m *": "allow"})
        start = re.search(r"^Start from: *`(cp -R stage-\d+ stage-\d+)` *$", job, re.M)
        if start:
            # An earlier folder changed by accident goes back to the commit that opened this stage.
            rules["bash"].update({start.group(1): "allow", "git checkout * -- stage-*": "allow"})
    # Exposure bench, 16 Dec: the model that passed 6 of 8 had started its container and sent it requests.
    # Checker tries rules the named check never shows (run 10 claimed a stage with a broken one).
    # Docker is the run's own daemon (rehearse.sh), which publishes only the trial port 18080.
    rules["bash"].update(dict.fromkeys([
        "docker build *", "docker run -d *", "docker rm *", "docker logs *", "docker restart *",
        "curl *localhost:18080*", "curl *127.0.0.1:18080*", "sleep ?", "python3 -m json.tool"], "allow"))
    rules["bash"].update(dict.fromkeys(["curl *file:*", "curl *https:*", "docker *--host*"], "deny"))
elif builder:
    rules = {}
print(json.dumps({"permission": rules} if rules else {}))
