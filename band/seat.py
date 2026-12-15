"""One Dark Factory seat as its own BAND participant: OpenCode (open-weight model) behind OpencodeAdapter.
usage: uv run python seat.py <planner|builder|checker> <opencode port> <workspace> <agent_config.yaml>
The config file holds the agent id and key (from the Clauditor vault) and must live OUTSIDE the workspace,
or OpenCode could read the key and post it to the room (BAND docs, OpenCode page, warning)."""
import asyncio
import os
import sys
from pathlib import Path

from band import Agent, configure_logging
from band.adapters import OpencodeAdapterConfig

from route import SEATS, ItemHistory, FreshRoomHistory, RoutingOpencodeAdapter

seat, port, workspace, cfg = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
assert seat in ("planner", "builder", "checker"), seat
assert not Path(cfg).resolve().is_relative_to(Path(workspace).resolve()), "agent config inside workspace"
mandate = (Path(__file__).resolve().parent.parent / "mandates" / f"{seat}.md").read_text()
# Route text by the last seat mention. The Planner receives the dispatch and room history only.
ROOM = """

How this room delivers: write one message and stop. Name the next seat with @Builder, @Checker or @Planner
(handles @info8/df-builder, @info8/df-checker, @info8/df-planner; the person is @info8).
That mention is what the room routes. Do not implement another seat's item."""
# R1039 room 1727569c: Builder guessed /workspace and /app (16 declined calls) and tried to cp another room's app.py.
mandate += ROOM
if seat == "builder":
    mandate += f"""
Your working directory is {Path(workspace).resolve()}. Every file you read, write or run is there; write `./name`.
A path outside it (/app, /workspace, another tmp directory) is declined and belongs to another room. This directory is its own git repository: run git here
(`git add -A` then `git commit -m "message"` as separate commands), never in a parent folder."""


if seat == "checker":
    mandate += f"""
Your working directory is {Path(workspace).resolve()}. Inspect this revision here.
Only Builder edits or commits files. Run the active check as written, then report its output."""


async def main() -> None:
    configure_logging(extra_loggers={"df.route": "INFO"})  # root stays WARNING; the nudge lines are INFO
    import re
    ids = {s: re.search(rf"df_{s}:\s*\n\s*agent_id: \"([^\"]+)\"", Path(cfg).read_text()).group(1) for s in SEATS}
    adapter = RoutingOpencodeAdapter(
        seat=seat, seat_ids=ids, only_room=os.environ.get("DF_ROOM"), history_converter=ItemHistory() if seat != "planner" else FreshRoomHistory(), config=OpencodeAdapterConfig(
        base_url=f"http://127.0.0.1:{port}",
        directory=workspace,
        provider_id="nim",
        model_id="poolside/laguna-xs-2.1",
        custom_section=mandate,
        approval_mode="auto_decline",  # OpenCode only asks to leave the workspace; measured 5 Dec a seat asking 4x, never grant it
        question_mode="auto_reject",
        turn_timeout_s=float(os.environ.get(f"DF_TIMEOUT_{seat.upper()}", "300")),  # R1044: short only in a live test of the timeout path
        include_base_instructions=False,  # library default. 3 live runs (with it, without it, and with a tool note) never called band_send_message; route.py delivers the text. The run that wrote the product had this on and resumed ses_dbb4f981.
    ))
    await Agent.from_config(f"df_{seat}", adapter=adapter, config_path=cfg).run()


asyncio.run(main())
