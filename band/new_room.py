"""Open a fresh BAND room with the three seats, no browser needed.

The Planner's agent key creates the room (agent chat API) and adds Builder and Checker, so a test room no longer
waits for a device logged into app.band.ai. Prints the room id; the kickoff message is still posted by the human
in the event room, as the rules ask.
usage: uv run python new_room.py
"""
import asyncio
import subprocess

from band.config.settings import DEFAULT_REST_URL
from band.platform.link import AsyncRestClient
from band.runtime.tools.agent import AgentTools


def vault(name, field=None):
    cmd = ["cld", "vault", "get", name] + (["--field", field] if field else [])
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()


async def main():
    rest = AsyncRestClient(api_key=vault("band:df-planner"), base_url=DEFAULT_REST_URL)
    room = await AgentTools("", rest).create_chatroom()
    tools = AgentTools(room, rest)
    for seat in ("builder", "checker"):
        added = await tools.add_participant(vault(f"band:df-{seat}", "username"))
        print(seat, added.get("status") or added)
    people = await tools.get_participants()
    assert len(people) >= 3, f"room {room} has {len(people)} participants, expected the 3 seats"
    print("room", room)


if __name__ == "__main__":
    asyncio.run(main())
