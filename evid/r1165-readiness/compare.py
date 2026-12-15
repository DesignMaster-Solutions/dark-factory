"""Run just the event kit's filename check against previously observed BAND names."""
import ast
from pathlib import Path
from unittest.mock import patch

from harness import check

root = Path.cwd()
names = {}
for line in (root / "evid/official-s1/leave.txt").read_text().splitlines():
    row = ast.literal_eval(line.split(" ", 1)[1])
    names[row["id"]] = row["name"]
print("Recorded participant names:", sorted(names.values()))
print("Files:", sorted(f.name for f in (root / "mandates").glob("*.md")))
with patch.object(check, "load_room", return_value=(names, [])):
    issues = check._seats_have_mandates(root)
print("Only the official seat-to-file check, substituting the recorded names for load_room:", issues)
raise SystemExit(bool(issues))
