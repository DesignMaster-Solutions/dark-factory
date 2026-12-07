"""Drive a live test room: post the job, then export the room as text.

usage: uv run python live.py kickoff|dump|leave <room>   (dump > room.txt; leave after every test room)
The job is posted by the person (vault band:df-poster, R1024), not by a seat key; route.py closes() still keeps the
seats from bouncing a bare PASSED (the R999 loop).
The context endpoint returns only what a key sent or was mentioned in, so dump merges all three seats' views.
"""
import asyncio
import os
import sys

from band.config.settings import DEFAULT_REST_URL
from band.platform.link import AsyncRestClient
from band.runtime.tools.agent import AgentTools
from band_rest import ChatMessageRequest, ChatMessageRequestMentionsItem
from new_room import person, vault

JOB = ("@Planner Add is_even(n) to mathx.py, then is_odd(n) built on it. "
       "Check for both: `python3 -m pytest -q` passes with cases for 0, 1, -2 and 7.")
JOB = os.environ.get("DF_JOB", JOB)  # R1029: rehearse other job shapes (the service behind gate/offline.sh)


def tools(seat, room):
    return AgentTools(room, AsyncRestClient(api_key=vault(f"band:df-{seat}"), base_url=DEFAULT_REST_URL))


async def kickoff(room):
    planner = vault("band:df-planner", "username")
    msg = ChatMessageRequest(content=JOB, mentions=[ChatMessageRequestMentionsItem(id=planner, name="DF Planner")])
    print(await person().rest.human_api_messages.send_my_chat_message(chat_id=room, message=msg))


async def dump(room):
    seen = {}
    for seat in ("planner", "builder", "checker"):
        t = tools(seat, room)
        async for page in t._iter_message_pages(lambda c: t._list_message_page(room, t.rest, c)):
            for m in page.data:
                seen[m.id] = m
    for m in sorted(seen.values(), key=lambda m: str(m.inserted_at)):
        print(f"{str(m.inserted_at)[11:19]} [{m.sender_name}] {m.content}")


async def leave(room):
    """Each seat leaves the room. R1015: on start the seats answered the backlog of 5 old test rooms (95 posts in
    about 5 min), which ran the free NIM quota into 429 before the new room closed. Run after every test room."""
    for seat in ("builder", "checker", "planner"):
        try:
            print(seat, await tools(seat, room).remove_participant(vault(f"band:df-{seat}", "username")))
        except Exception as e:  # already gone, or the room no longer lets this key act: report and go on
            print(seat, "not removed:", e)


if __name__ == "__main__":
    verb, room = sys.argv[1:3]
    asyncio.run({"kickoff": kickoff, "dump": dump, "leave": leave}[verb](room))
