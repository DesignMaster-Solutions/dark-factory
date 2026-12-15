"""Build the OpenCode reviewer policy before any seat starts."""
import json
import os
import re

job = os.environ.get("DF_JOB", "")
rules = {"edit": "deny", "task": "deny"}
if "Startup check:" in job:
    probe = re.search(r"^Startup check: *`(sh offline\.sh (?:\.|[\w-]+) \d+ --ready \d+ /[\w/-]+)` *$", job, re.M)
    check = re.search(r"^Check: *`(sh check\.sh \d+)`", job, re.M)
    if not probe or not check:
        raise SystemExit("Staged dispatch requires an explicit readiness probe and final check")
    # No free-form shell or editor. The reviewer reads the sources and runs the
    # named checks from the root. Put the general deny first (last match wins).
    rules["bash"] = {"*": "deny", "git rev-parse HEAD": "allow", "git status --short": "allow",
                     probe.group(1): "allow", check.group(1): "allow"}
    rules["external_directory"] = "deny"
print(json.dumps({"permission": rules}))
