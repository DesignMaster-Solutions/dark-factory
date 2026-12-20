"""Verify the files a reviewer gets against BAND's recorded display names and live prompts."""
import ast
import json
import re
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from band import Agent

ROOT = Path(__file__).resolve().parents[1]


def participants():
    names = {}
    for line in (ROOT / "evid/official-s1/leave.txt").read_text().splitlines():
        role, record = line.split(" ", 1)
        names[role] = ast.literal_eval(record)
    return names


class MandateTests(unittest.TestCase):
    def test_filenames_match_recorded_band_participants(self):
        def slug(name):
            return re.sub("[^a-z0-9]", "", name.lower())

        expected = sorted(slug(row["name"]) for row in participants().values())
        self.assertEqual(len(expected), 3)
        self.assertEqual(sorted(slug(p.stem) for p in (ROOT / "mandates").glob("*.md")), expected)

    def test_seat_loads_published_instructions_with_only_workspace_expansion(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp).resolve() / "job"
            workspace.mkdir()
            cfg = workspace.parent / "fixture.yaml"
            cfg.write_text("".join(f'df_{role}:\n  agent_id: "{row["id"]}"\n'
                                   for role, row in participants().items()))
            for role, row in participants().items():
                with self.subTest(role=role), patch.object(Agent, "from_config") as start, \
                        patch("new_room.vault", return_value="fixture-checker"), patch("band.configure_logging"), \
                        patch.object(sys, "argv", [
                            "seat.py", role, "4096", str(workspace), str(cfg)]):
                    start.return_value.run = AsyncMock()
                    runpy.run_path(str(ROOT / "band/seat.py"))
                    actual = start.call_args.kwargs["adapter"].config.custom_section
                    file = ROOT / "mandates" / (row["name"].lower().replace(" ", "-") + ".md")
                    self.assertTrue(file.is_file(), file.name)
                    self.assertEqual(actual, file.read_text().replace("{{workspace}}", str(workspace)))
                    self.assertIn("How this room delivers", actual)
                    # The published Model: line is what runs: edit it and the seat follows.
                    self.assertIn(f"\nModel: {start.call_args.kwargs['adapter'].config.model_id}\n", actual)
                    if role != "planner":
                        self.assertIn(str(workspace), actual)


    def test_seat_runs_the_model_its_mandate_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "band").symlink_to(ROOT / "band")
            (root / "mandates").mkdir()
            for file in (ROOT / "mandates").glob("*.md"):
                text = re.sub("^Model: .*$", "Model: vendor/other", file.read_text(), flags=re.M)
                (root / "mandates" / file.name).write_text(text)
            out = subprocess.run([sys.executable, str(ROOT / "band/models_config.py"), str(root / "mandates")],
                                 capture_output=True, text=True, timeout=10)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(list(json.loads(out.stdout)["provider"]["nim"]["models"]), ["vendor/other"])


if __name__ == "__main__":
    unittest.main()
