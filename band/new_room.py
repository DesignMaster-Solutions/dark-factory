"""Open a fresh BAND room as the person, with the three seats, no browser needed.

R1024: the person's REST key (Clauditor vault band:df-poster, created in app.band.ai/settings) creates the room and
adds the seats, so the job comes from a non-seat identity, as in the event room. Before, the Planner's key created
the room and the Checker's key posted the job: when the Planner asked the poster a question, the Checker answered.
Prints the room id.
usage: uv run python new_room.py
"""
import asyncio
import subprocess

from band.config.settings import DEFAULT_REST_URL
from band.platform.link import AsyncRestClient
from band.runtime.tools.human import HumanTools

SEATS = ("planner", "builder", "checker")


def vault(name, field=None):
    cmd = ["cld", "vault", "get", name] + (["--field", field] if field else [])
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()


def person():
    return HumanTools(AsyncRestClient(api_key=vault("band:df-poster"), base_url=DEFAULT_REST_URL))


async def main():
    h = person()
    room = (await h.create_my_chat_room()).data.id
    for seat in SEATS:
        print(seat, await h.add_my_chat_participant(room, vault(f"band:df-{seat}", "username")))
    people = (await h.list_my_chat_participants(room)).data or []
    assert len(people) >= 4, f"room {room} has {len(people)} participants, expected the person and the 3 seats"
    print("room", room)


if __name__ == "__main__":
    asyncio.run(main())
