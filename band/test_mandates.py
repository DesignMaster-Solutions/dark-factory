"""Verify the files a reviewer gets against BAND's recorded display names and live prompts."""
import ast
import re
import runpy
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
                        patch("band.configure_logging"), patch.object(sys, "argv", [
                            "seat.py", role, "4096", str(workspace), str(cfg)]):
                    start.return_value.run = AsyncMock()
                    runpy.run_path(str(ROOT / "band/seat.py"))
                    actual = start.call_args.kwargs["adapter"].config.custom_section
                    file = ROOT / "mandates" / (row["name"].lower().replace(" ", "-") + ".md")
                    self.assertTrue(file.is_file(), file.name)
                    self.assertEqual(actual, file.read_text().replace("{{workspace}}", str(workspace)))
                    self.assertIn("How this room delivers", actual)
                    if role != "planner":
                        self.assertIn(str(workspace), actual)


if __name__ == "__main__":
    unittest.main()
