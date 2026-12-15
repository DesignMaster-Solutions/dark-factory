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
elif builder:
    rules = {}
print(json.dumps({"permission": rules} if rules else {}))
