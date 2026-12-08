"""Exercise the actual rehearsal aggregator without opening BAND rooms."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


RUNNER = Path(__file__).resolve().parents[1] / "evid/r1057-rate/all.sh"


class RehearsalRunnerTests(unittest.TestCase):
    def run_rooms(self, codes):
        with tempfile.TemporaryDirectory(prefix="dark-factory-runner-") as directory:
            root = Path(directory)
            shutil.copyfile(RUNNER, root / "all.sh")
            for number, code in enumerate(codes, 1):
                if code is None:
                    continue
                room = root / str(number)
                room.mkdir()
                (room / "run.sh").write_text(
                    f"#!/bin/zsh\necho room-{number}\nexit {code}\n"
                )
            result = subprocess.run(
                ["zsh", str(root / "all.sh")], capture_output=True, text=True,
                timeout=10,
            )
            marker = (root / "done.txt").read_text().strip()
            output = {number: (root / str(number) / "run.out").read_text()
                      for number, code in enumerate(codes, 1) if code is not None}
            return result, marker, output

    def test_all_rooms_pass(self):
        result, marker, output = self.run_rooms([0, 0, 0])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(marker, ": fim rc=0")
        self.assertIn("room-3", output[3])

    def test_later_success_does_not_hide_failed_room(self):
        result, marker, output = self.run_rooms([0, 7, 0])
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(marker, f": fim rc={result.returncode}")
        self.assertIn("room-2", output[2])
        self.assertIn("room-3", output[3])

    def test_missing_room_is_not_success(self):
        result, marker, _ = self.run_rooms([0, 0, None])
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(marker, f": fim rc={result.returncode}")
        self.assertIn("3/run.sh", result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
