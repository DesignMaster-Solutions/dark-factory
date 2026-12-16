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

from models_config import model
from route import SEATS, ItemHistory, FreshRoomHistory, RoutingOpencodeAdapter

seat, port, workspace, cfg = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
assert seat in ("planner", "builder", "checker"), seat
assert not Path(cfg).resolve().is_relative_to(Path(workspace).resolve()), "agent config inside workspace"
# Keep all standing instructions in the published file for this BAND display name.
mandate_file = Path(__file__).resolve().parent.parent / "mandates" / f"df-{seat}.md"
mandate = mandate_file.read_text().replace("{{workspace}}", str(Path(workspace).resolve()))


async def main() -> None:
    configure_logging(extra_loggers={"df.route": "INFO"})  # root stays WARNING; the nudge lines are INFO
    import re
    ids = {s: re.search(rf"df_{s}:\s*\n\s*agent_id: \"([^\"]+)\"", Path(cfg).read_text()).group(1) for s in SEATS}
    peer_rest = None
    if seat == "planner":  # route._whole_room: the Planner's own context misses the Checker's BLOCKED to Builder
        from band.config.settings import DEFAULT_REST_URL
        from band.platform.link import AsyncRestClient
        from new_room import vault
        peer_rest = AsyncRestClient(api_key=vault("band:df-checker"), base_url=DEFAULT_REST_URL)
    adapter = RoutingOpencodeAdapter(
        seat=seat, seat_ids=ids, only_room=os.environ.get("DF_ROOM"), peer_rest=peer_rest, history_converter=ItemHistory() if seat != "planner" else FreshRoomHistory(), config=OpencodeAdapterConfig(
        base_url=f"http://127.0.0.1:{port}",
        directory=workspace,
        provider_id="nim",
        model_id=model(mandate),
        custom_section=mandate,
        approval_mode="auto_decline",  # OpenCode only asks to leave the workspace; measured 5 Dec a seat asking 4x, never grant it
        question_mode="auto_reject",
        turn_timeout_s=float(os.environ.get(f"DF_TIMEOUT_{seat.upper()}", "300")),  # R1044: short only in a live test of the timeout path
        include_base_instructions=False,  # library default. 3 live runs (with it, without it, and with a tool note) never called band_send_message; route.py delivers the text. The run that wrote the product had this on and resumed ses_dbb4f981.
    ))
    await Agent.from_config(f"df_{seat}", adapter=adapter, config_path=cfg).run()


asyncio.run(main())
