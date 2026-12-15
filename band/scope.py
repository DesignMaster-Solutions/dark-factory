"""What Builder and Checker see: the room from Planner's last @Builder line onward, so a later item is never "missing".
R1010 (6 Dec): told by its mandate to judge only the current item, the Checker still blocked is_even over the
missing is_odd in 2 of 3 runs. BAND replays the room only when a seat's session is created
(adapters/opencode/adapter.py, replay_messages ... if created), so cutting that replay scopes it.
No band import: loop_probe.sh runs this with the system python.  usage: python3 scope.py < room.txt"""
import re
import sys

# "@Builder", "@DF Builder", "@info8/df-builder", and the run-together "@Alan De Bortoloinfo8/df-builder" seen live
MENTION = re.compile(r"(?:info8/df-|@\s*DF\s*|@\[\[[0-9a-f-]+\]\]|@)(planner|builder|checker)(?:\1)?\b", re.I)
# R1021: live rooms name the seat "DF Planner"; with "[Planner]" only, no live replay was ever cut
HEAD = re.compile(r"^\[(?:DF )?(Planner)\]:? ?")


def item_scope(msgs: list[str]) -> list[str]:
    """Drop everything before the line in which Planner last handed Builder an item."""
    for i in range(len(msgs) - 1, -1, -1):
        head = HEAD.match(msgs[i])
        lines = msgs[i][head.end():].split("\n") if head else []
        hits = [n for n, line in enumerate(lines) if any(m.group(1).lower() == "builder" for m in MENTION.finditer(line))]
        if hits:
            return [head.group(0) + "\n".join(lines[hits[-1]:])] + msgs[i + 1:]
    return msgs


def close_to_person(text: str) -> str:
    """Drop a trailing @Planner. Mandate step 5 addresses the person who posted the job."""
    return re.sub(r"(?:[ \t]*@Planner\b\.?)+[ \t]*$", "", text or "", flags=re.I).rstrip()


def planner_post(text: str, room: str) -> str:
    """Room line for a Planner reply. After a Checker PASSED, a close that names only this seat
    is for the person (R1121: the line ended '@Planner'). Before any Checker PASSED, a restatement
    that mentions only itself stays as written (R1074). No band import: loop_probe.sh uses this."""
    closing = bool(re.search(r"\b(?:passed|complete|completed|done)\b", text or "", re.I))
    closing = closing and not re.search(r"\b(?:fail|blocked)\b|\?(?:\s|$)", text or "", re.I)
    named = [m.group(1).lower() for m in MENTION.finditer(text or "") if m.group(1).lower() != "planner"]
    if not closing or named:
        return text
    if not re.search(r"\[Checker\][\s\S]*\bPASSED\b", room or ""):
        return text
    return close_to_person(text)


if __name__ == "__main__":
    if sys.argv[1:] == ["test"]:  # the R1010 room, item 1 under check
        room = ["[Person]: @Planner Add is_even(n), then is_odd(n). Check: pytest -q with 0, 1, -2, 7.",
                "[Planner]: 1. is_even\n2. is_odd built on it\n@Builder item 1: is_even(n). Check: pytest -q",
                "[Builder]: wrote mathx.py, 1 passed. @Checker"]
        got = item_scope(room)
        assert got == ["[Planner]: @Builder item 1: is_even(n). Check: pytest -q", room[2]], got
        assert "is_odd" not in "".join(got)
        assert item_scope(room[:1]) == room[:1]  # no handoff yet: unchanged
        # R1121: the person who posted the job has to accept the result; the close named @Planner.
        r1121 = ("Both work items completed and verified. All test cases (0, 1, -2, 7) pass "
                 "for both is_even and is_odd. @Planner")
        posted = planner_post(r1121, "[Checker] \nPASSED, +1 passed in 0.00s\n")
        assert "@Planner" not in posted and posted.endswith("is_odd."), posted
        assert planner_post(r1121, "[Person] @Planner build it\n") == r1121
        assert planner_post("1. item\n@Builder do it", "[Checker] \nPASSED\n").endswith("@Builder do it")
        print("scope ok")
    else:
        room = re.split(r"\n+(?=\[(?:Person|Planner|Builder|Checker)\] )", sys.stdin.read())
        print("\n\n".join(item_scope(room)))
