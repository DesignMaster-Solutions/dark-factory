"""Remove Docker leftovers of checks that were killed mid-run, before the next check starts.

The kit's harness removes its network and containers only when it exits normally. A seat's
command limit kills it instead, and Docker's address pools are shared with the rest of the
machine: in Exposure run 15 they ran out and every later check failed before it began.
Only our names are touched, and only after an hour, longer than any check takes.
"""
import datetime as dt
import json
import os
import subprocess

AGE = dt.timedelta(hours=1)


def docker(*args):
    return subprocess.run(["docker", *args], capture_output=True, text=True, timeout=60).stdout


def created(item):
    return dt.datetime.strptime(item["Created"][:19], "%Y-%m-%dT%H:%M:%S")


def main():
    now = dt.datetime.fromisoformat(os.environ.get("DF_SWEEP_NOW") or
                                    dt.datetime.now(dt.timezone.utc).replace(tzinfo=None).isoformat())
    for cid in docker("ps", "-aq", "--filter", "name=df-svc-", "--filter", "name=df-runner-").split():
        item = json.loads(docker("inspect", cid) or "[{}]")[0]
        if item.get("Name", "").lstrip("/").startswith(("df-svc-", "df-runner-")) and now - created(item) > AGE:
            docker("rm", "-f", cid)
    for net in docker("network", "ls", "-q", "--filter", "name=df-run-").split():
        item = json.loads(docker("network", "inspect", net) or "[{}]")[0]
        if item.get("Name", "").startswith("df-run-") and not item.get("Containers") and now - created(item) > AGE:
            docker("network", "rm", net)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        pass  # A sweep that fails must not stop the check; the harness reports Docker errors itself.
