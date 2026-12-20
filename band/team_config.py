"""BAND identities for the room driver and seat launcher. See SETUP.md."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

SEATS = ("planner", "builder", "checker")


def private_team():
    path = Path(os.environ["DF_BAND_CONFIG"])
    if not path.is_absolute() or not path.is_file():
        raise ValueError("DF_BAND_CONFIG must be an absolute path to a private file")
    roots = [Path(__file__).resolve().parents[1]]
    if os.environ.get("DF_WS"):
        roots.append(Path(os.environ["DF_WS"]).resolve())
    if any(path.resolve().is_relative_to(root) for root in roots):
        raise ValueError("Keep DF_BAND_CONFIG outside the repository and job workspace")
    with path.open() as stream:
        if os.fstat(stream.fileno()).st_mode & 0o077:
            raise ValueError("Set DF_BAND_CONFIG file permissions to 0600")
        team = json.load(stream)
    for role in (*SEATS, "poster"):
        entry = team.get(role) if isinstance(team, dict) else None
        key = entry.get("api_key") if isinstance(entry, dict) else None
        if not isinstance(key, str) or not key.strip():
            raise ValueError(f"Missing {role}.api_key")
        if role in SEATS:
            ident = entry.get("agent_id")
            if not isinstance(ident, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+", ident):
                raise ValueError(f"Invalid {role}.agent_id")
    ids = {team[s]["agent_id"] for s in SEATS}
    keys = {team[s]["api_key"] for s in (*SEATS, "poster")}
    if len(ids) != len(SEATS) or len(keys) != len(SEATS) + 1:
        raise ValueError("Use distinct seat IDs and four distinct BAND keys")
    return team


def vault(name, field=None):
    if "DF_BAND_CONFIG" in os.environ:
        return private_team()[name.removeprefix("band:df-")]["agent_id" if field else "api_key"]
    cmd = ["cld", "vault", "get", name] + (["--field", field] if field else [])
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()


def seat_yaml():
    # Keep the human key out of the SDK config. seat.py reads the quoted ID line too.
    lines = []
    for seat in SEATS:
        name = f"band:df-{seat}"
        lines.extend([f"df_{seat}:", "  agent_id: " + json.dumps(vault(name, "username")),
                      "  api_key: " + json.dumps(vault(name))])
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    try:
        if not os.environ.get("NVIDIA_API_KEY", "").strip():
            raise ValueError("Set NVIDIA_API_KEY for OpenCode")
        if sys.argv[1:] == ["--check"]:
            if "DF_BAND_CONFIG" not in os.environ:
                raise ValueError("Set DF_BAND_CONFIG for the offline check (band/SETUP.md)")
            seat_yaml()
            print("Offline configuration OK: poster and 3 seats. No credentials authenticated.")
        else:
            data = seat_yaml()
            with os.fdopen(os.open(sys.argv[1], os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as out:
                out.write(data)
    except (ValueError, OSError) as error:
        sys.exit(str(error))
