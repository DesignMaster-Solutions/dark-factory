"""One Dark Factory seat as its own BAND participant: OpenCode (open-weight model) behind OpencodeAdapter.
usage: uv run python seat.py <planner|builder|checker> <opencode port> <workspace> <agent_config.yaml>
The config file holds the agent id and key (from the Clauditor vault) and must live OUTSIDE the workspace,
or OpenCode could read the key and post it to the room (BAND docs, OpenCode page, warning)."""
import asyncio
import sys
from pathlib import Path

from band import Agent, configure_logging
from band.adapters import OpencodeAdapterConfig

from route import SEATS, RoutingOpencodeAdapter

seat, port, workspace, cfg = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
assert seat in ("planner", "builder", "checker"), seat
assert not Path(cfg).resolve().is_relative_to(Path(workspace).resolve()), "agent config inside workspace"
mandate = (Path(__file__).resolve().parent.parent / "mandates" / f"{seat}.md").read_text()
# BAND glue, not part of the generic mandate: measured 5 Dec, Laguna XS answered in plain text, which BAND posts
# as a fallback with no mention, so the next seat never got the turn.
ROOM = """

How this room delivers: a message reaches a seat only when you send it with the band_send_message tool
and put that seat in mentions. Plain text you print is not delivered to anyone. Handles: Planner @info8/df-planner,
Builder @info8/df-builder, Checker @info8/df-checker, the person @info8. Send exactly one message per turn, then stop."""
mandate += ROOM


async def main() -> None:
    configure_logging()
    import re
    ids = {s: re.search(rf"df_{s}:\s*\n\s*agent_id: \"([^\"]+)\"", Path(cfg).read_text()).group(1) for s in SEATS}
    adapter = RoutingOpencodeAdapter(seat=seat, seat_ids=ids, config=OpencodeAdapterConfig(
        base_url=f"http://127.0.0.1:{port}",
        directory=workspace,
        provider_id="nim",
        model_id="poolside/laguna-xs-2.1",
        custom_section=mandate,
        approval_mode="auto_decline",  # OpenCode only asks to leave the workspace; measured 5 Dec a seat asking 4x, never grant it
        question_mode="auto_reject",
        include_base_instructions=True,  # BAND tool instructions: without them replies post as fallback text and @mentions never route
    ))
    await Agent.from_config(f"df_{seat}", adapter=adapter, config_path=cfg).run()


asyncio.run(main())
