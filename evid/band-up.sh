#!/bin/sh
# 0 when BAND answers an authenticated read (the poster's profile) within 20 s, 1 otherwise.
# 19 Dec: app.band.ai served 200 on its pages while room creation and the kickoff got 502s and hangs.
cd "$(dirname "$0")/../band" || exit 2
timeout 20 uv run python -c 'import asyncio, new_room; asyncio.run(new_room.person().get_my_profile())' >/dev/null 2>&1
