"""Checks killed mid-run leave Docker resources behind; the next check removes only ours, and only old ones."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SWEEP = Path(__file__).resolve().parents[1] / "gate/sweep.py"
DOCKER = r'''#!/bin/sh
# Fake docker: two containers, three networks, created at the times below; removals are logged.
case "$1 $2" in
  "ps -aq") printf 'old\nnew\n' ;;
  "network ls") printf 'oldnet\nbusy\nnewnet\n' ;;
  "inspect old") echo '[{"Name": "/df-svc-old", "Created": "2026-12-17T10:00:00.1Z"}]' ;;
  "inspect new") echo '[{"Name": "/df-runner-new", "Created": "2026-12-17T11:50:00.1Z"}]' ;;
  "network inspect")
    case "$3" in
      oldnet) echo '[{"Name": "df-run-a", "Created": "2026-12-17T09:00:00.1Z", "Containers": {}}]' ;;
      busy) echo '[{"Name": "df-run-b", "Created": "2026-12-17T09:00:00.1Z", "Containers": {"x": {}}}]' ;;
      newnet) echo '[{"Name": "df-run-c", "Created": "2026-12-17T11:55:00.1Z", "Containers": {}}]' ;;
    esac ;;
  *) echo "$@" >> "$LOG" ;;
esac
'''


class SweepTests(unittest.TestCase):
    def test_removes_our_old_leftovers_and_spares_what_a_running_check_uses(self):
        # Exposure run 15, stage 2: killed checks left networks until Docker had no address pool left.
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir, log = Path(tmp, "bin"), Path(tmp, "log")
            bin_dir.mkdir()
            (bin_dir / "docker").write_text(DOCKER)
            (bin_dir / "docker").chmod(0o755)
            env = dict(os.environ, PATH=f"{bin_dir}:{os.environ['PATH']}", LOG=str(log),
                       DF_SWEEP_NOW="2026-12-17T12:00:00")
            subprocess.run([sys.executable, str(SWEEP)], env=env, check=True, timeout=10)
            self.assertEqual(log.read_text().splitlines(), ["rm -f old", "network rm oldnet"])


if __name__ == "__main__":
    unittest.main()
