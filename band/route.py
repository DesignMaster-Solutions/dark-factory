"""Route a seat's plain-text reply by the last seat it names, when the model never called band_send_message.
Measured 5 Dec 2026: Laguna XS in OpenCode always answers in text; the stock adapter then mentions only the
sender, so the next seat never gets the turn. This keeps the mention-scoped handoff in BAND itself."""
import re

from band.adapters import OpencodeAdapter
from band.converters.opencode import OpencodeHistoryConverter

from scope import MENTION, item_scope

SEATS = ("planner", "builder", "checker")


def last_seat(text: str, me: str) -> str | None:
    """Seat named by the last mention in text, ignoring the speaker itself."""
    hits = [m.group(1).lower() for m in MENTION.finditer(text or "")]
    hits = [h for h in hits if h != me]
    return hits[-1] if hits else None


# Builder's mandate allows one next hop. Measured R1005 (6 Dec): Builder wrote and tested, then named no seat.
DEFAULT_NEXT = {"builder": "checker"}


def next_seat(text: str, me: str) -> str | None:
    if me == "builder":  # mandate step 3: Builder never hands to Planner (R1011: item 1 went to Planner, unchecked)
        return "checker"
    named = last_seat(text, me)
    if named or me != "checker":
        return named or DEFAULT_NEXT.get(me)
    # Checker mandate: PASSED goes to Planner, BLOCKED back to Builder (R1010: an unaddressed PASSED ended the loop)
    return "planner" if closes(text) else "builder"


CLOSING = re.compile(r"\b(passed|complete|completed|done)\b", re.I)


def closes(text: str) -> bool:
    """A verdict or 'job complete' with nothing new asked: no FAILED, no question."""
    return bool(CLOSING.search(text or "")) and not re.search(r"\b(fail|blocked)", text, re.I) and "?" not in text


class RoutingOpencodeAdapter(OpencodeAdapter):
    def __init__(self, *a, seat: str, seat_ids: dict[str, str], **k):
        super().__init__(*a, **k)
        self._seat, self._ids = seat, seat_ids

    async def _deliver_fallback_text(self, room_id, turn):
        text = "\n".join(p for p in turn.text_parts.values() if p.strip())
        nxt = next_seat(text, self._seat)
        if nxt:  # no seat named = the reply goes back to whoever spoke (the stock behaviour)
            turn.pending_mentions = [{"id": self._ids[nxt]}]
        elif closes(text):  # R999: an unaddressed "complete/PASSED" bounced back to the sender ~200 times
            turn.pending_mentions = []
            return
        await super()._deliver_fallback_text(room_id, turn)


class FreshRoomHistory(OpencodeHistoryConverter):
    """A restarted seat opens a new OpenCode session. The room text stays.

    Measured 5 Dec 2026, room 569651b6, session ses_dbb4f981dffetxJH9p11lrhv0V:
    the turn timed out after Planner wrote the product (seats.log 02:32 to 02:37).
    The restarted process resumed that session at 02:45 and posted 81 characters,
    so there was no handoff left to route.
    """

    def convert(self, raw):
        state = super().convert(raw)
        state.session_id = None
        return state


class ItemHistory(FreshRoomHistory):
    """Builder and Checker replay from the current item on (scope.py). R1012: with the whole job, Builder built item 2 too."""

    def convert(self, raw):
        state = super().convert(raw)
        state.replay_messages = item_scope(state.replay_messages)
        return state


if __name__ == "__main__":  # self-check with the replies seen in the room on 5 Dec
    assert last_seat("list...\n@Alan De Bortoloinfo8/df-builder Add is_even", "planner") == "builder"
    assert last_seat("PASSED. pytest output. @Planner", "checker") == "planner"
    assert last_seat("@Checker changed mathx.py; 4 passed", "builder") == "checker"
    assert last_seat("@Planner asked; @Builder do item 2", "planner") == "builder"
    assert last_seat("The job is complete: both PASSED", "planner") is None
    assert last_seat("I am @Planner and this is mine", "planner") is None
    assert next_seat("Built is_even in mathx.py:7. Tests pass for 0, 1, -2, 7.", "builder") == "checker"  # R1005
    assert next_seat("Built it. @Checker please run pytest", "builder") == "checker"
    assert next_seat("is_even done, 1 passed. @Planner ready for item 2", "builder") == "checker"  # R1011
    assert next_seat("The job is complete: both PASSED", "planner") is None
    assert next_seat("PASSED\n1 passed in 0.00s", "checker") == "planner"  # R1010
    assert next_seat("1 passed\n**BLOCKED** - no test file", "checker") == "builder"
    assert closes("The job is complete: both PASSED")  # R999 room: this went back to the Checker ~200 times
    assert closes("PASSED. 4 passed in 0.02s")
    assert not closes("FAILED: test_even. @Builder fix is_even")
    assert not closes("complete? no, item 2 is open")
    assert not closes("1 passed in 0.00s\n**BLOCKED** - is_odd does not exist in mathx.py")  # R1010: ended the loop
    raw = [
        {"message_type": "text", "content": "@Builder add is_even", "sender_name": "Planner"},
        {"message_type": "task", "metadata": {"opencode_session_id": "ses_dbb4f981dffetxJH9p11lrhv0V"}},
    ]
    parent = OpencodeHistoryConverter().convert(raw)
    fresh = FreshRoomHistory().convert(raw)
    assert parent.session_id == "ses_dbb4f981dffetxJH9p11lrhv0V"
    assert fresh.session_id is None
    assert fresh.replay_messages == ["[Planner]: @Builder add is_even"]
    raw[:0] = [{"message_type": "text", "content": "@Planner is_even, then is_odd", "sender_name": "Person"}]
    assert ItemHistory().convert(raw).replay_messages == ["[Planner]: @Builder add is_even"]
    print("route ok")
