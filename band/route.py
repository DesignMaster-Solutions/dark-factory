"""Route a seat's plain-text reply by the last seat it names, when the model never called band_send_message.
Measured 5 Dec 2026: Laguna XS in OpenCode always answers in text; the stock adapter then mentions only the
sender, so the next seat never gets the turn. This keeps the mention-scoped handoff in BAND itself."""
import asyncio
import dataclasses
import logging
import os
import re
import subprocess
from pathlib import Path

from band.adapters import OpencodeAdapter
from band.runtime.tools.agent import AgentTools
from band.converters.opencode import OpencodeHistoryConverter
from band.core.exceptions import InputNotAccepted

from scope import MENTION, close_to_person, item_scope, planner_post

SEATS = ("planner", "builder", "checker")
log = logging.getLogger("df.route")


def handoff_only(content: str) -> str:
    """The Planner's handoff from its last @Builder line on. R1022 room 9657d3ea: the replay was cut, but the
    message that starts the Builder's turn still carried the whole list, and the Builder built items 1-4 at once."""
    return item_scope(["[Planner]: " + content])[0].removeprefix("[Planner]: ")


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
    return bool(CLOSING.search(text or "")) and not re.search(r"\b(fail|blocked)", text, re.I) and not re.search(r"\?(\s|$)", text)  # R1040: a URL query (?a=2) is not a question


TAG = re.compile(r"@\[\[[0-9a-f-]+\]\]\S*\s*")  # a BAND mention as it reaches the room text
VERDICT = re.compile(r"^\W*(?:FINAL\W+(?=BLOCKED))?(PASSED|BLOCKED)\b", re.M)  # R1035: or the first line that starts with it  # Checker mandate step 4: the reply starts with the verdict word


def verdict(content: str) -> str | None:
    m = VERDICT.search(TAG.sub("", content).strip())
    return m.group(1) if m else None


JOB_CHECK = re.compile(r"Check:\s*`([^`]+)`")


def job_check(job: str) -> str | None:
    m = JOB_CHECK.search(job or "")
    return m.group(1).strip() if m else None


# Opt in at dispatch. The complete requirements travel with every item, but a quoted
# command is never evidence that it was assigned or that Checker ran it.
STARTUP = re.compile(r"^Startup check: *`([^`\n]+)` *$", re.M)
REFERENCE = "\n\nComplete dispatch for reference (only the current item is due):\n"
REVIEW = "\n\nReview this item independently:\n"
REWORK = "\n\nCorrect the reported failure in this item only:\n"
FINAL = "Final item:"
COPY = re.compile(r"^Start from: *`(cp -R stage-\d+ stage-\d+)` *$", re.M)  # a later stage extends the folder before it
TRY = ("When it is green, try up to five rules of the reference that its output does not show, on a trial container. "
       "A response that contradicts the text is BLOCKED: quote the rule, the request and the response.")
START = "Startup only:"


def staged_item(text: str, job: str, probe: str, started: bool) -> str:
    body = text.split(REFERENCE)[0]
    active = handoff_only(body)
    plan = body.removesuffix(active)
    instruction = _item(active)
    if not started:
        copy = COPY.search(job)
        first = f"if the new folder does not exist yet, run `{copy.group(1)}` once, then " if copy else ""
        instruction = (f"{START} {first}build and start the service with its documented run instructions. "
                       f"Implement only the readiness behavior. Commit it. Check: `{probe}`")
    elif not (instruction.startswith("Slice:") and "Verify:" in instruction):
        instruction = instruction.removeprefix(FINAL).strip()
        instruction = (f"{FINAL} {instruction}\nComplete all remaining requirements. "
                       f"Check: `{job_check(job)}`. Paste the actual result and check exit lines.")
    return (f"{plan}@Builder {instruction}{REFERENCE}{_item(job)}"
            f"\n\nEnd of reference. Current item only: {instruction}")


def with_job_check(text: str, msgs: list[dict], ids: dict | None = None) -> str:
    """Planner mandate step 2: every item carries the job's check word for word. Builder sees only this line."""
    first = next((m["content"] for m in msgs if m.get("message_type") == "text" and m.get("content", "").strip()), "")
    cmd = job_check(first)
    startup = STARTUP.search(first)
    if startup and cmd:
        started = any(m.get("message_type") == "text" and m.get("sender_id") == ids["planner"]
                      and REFERENCE in m["content"] for m in msgs) if ids else False
        return staged_item(text, first, startup.group(1), started)
    text = f"{text}\nCheck: `{cmd}`" if cmd and cmd not in handoff_only(text) else text  # R1073: Builder/Checker see only the handoff
    # R1042: Builder sees only the @Builder line, so a value the Planner listed above it (body ok) never reached it
    job = re.sub(r"^(@\S+\s*)+", "", TAG.sub("", first).strip())
    job = re.sub(r"\s*Check:\s*`[^`]+`[^.]*\.?", "", job).strip()
    return f"{text}\nJob, for its literal values: {job}" if job and job not in handoff_only(text) else text


def handed_to_builder(content: str, ids: dict[str, str]) -> bool:
    return f"[[{ids['builder']}" in content or any(m.group(1).lower() == "builder" for m in MENTION.finditer(content))


def _item(s: str) -> str:
    return re.sub(r"^(@\S+\s*)+", "", TAG.sub("", s or "").strip()).strip()


def repeats_passed(text: str, msgs: list[dict], ids: dict[str, str]) -> bool:
    """R1036 room fa68f716: the same item, already PASSED, handed to Builder again (95 times)."""
    norm = lambda s: _item(handoff_only(s) if REFERENCE in s else with_job_check(s, msgs, ids))  # R1042: rooms hold handoffs with and without the appended lines
    item, seen = norm(text), False
    for m in msgs:
        if m.get("message_type") != "text":
            continue
        if m["sender_id"] == ids["planner"] and item and norm(m["content"]) == item:
            seen = True
        elif seen and m["sender_id"] == ids["checker"] and verdict(m["content"]) == "PASSED":
            return True
    return False


# R1034 room 3df5dd43: the Checker said "Let me verify the Dockerfile:" and stopped; nothing closed and nothing moved
GATE_ASK = "Your PASSED has no gate output. Run the job's check (sh offline.sh ...) now and paste its PASSED: or BLOCKED: line."
VERDICT_ASK = "Your last post has no verdict. Run the item's check now and start your reply with PASSED or BLOCKED, then the output."
NO_VERDICT = "Job blocked. No Checker verdict after two requests. The item remains unverified."
NO_HANDOFF = "Job blocked. Planner exhausted its retries without handing off an item or confirming a verdict."
GATE_BLOCKED = "Job blocked. Required gate output is missing after two requests; no completion is claimed."


def closing_report(msgs: list[dict], ids: dict[str, str]) -> tuple[str, str] | None:
    """Planner mandate step 5, for a Planner turn that names no seat after the last PASSED.
    R1014 live room c0254f42: the second PASSED reached the Planner, it answered 13 tokens and no text, so the
    person never got the list and the verdicts. Built only from what the Checker posted; the job poster gets it."""
    texts = [m for m in msgs if m.get("message_type") == "text" and m.get("content", "").strip()]
    if len(texts) < 2 or texts[-1]["sender_id"] != ids["checker"]:
        return None
    # shortcut: one report per room, fine for one job per room; scope to the last job post for several jobs.
    # R1016: with the Checker key posting the job, report and PASSED bounced 32 times (room 7700b50d)
    if any(m["sender_id"] == ids["planner"] and "Job closed. Checker verdicts" in m["content"] for m in texts):
        return None
    # Each new item gets its own budget for missing evidence.
    retries = []
    for m in reversed(texts[:-1]):
        # Exposure run 5 (e91bcc42): a BLOCKED answers the earlier asks; only asks since then count.
        # A bare PASSED does not reset: it may lack the gate output (GATE_ASK budget).
        if m["sender_id"] == ids["checker"] and verdict(m["content"]) == "BLOCKED":
            break
        if m["sender_id"] == ids["planner"]:
            if handed_to_builder(m["content"], ids):
                break
            retries.append(_item(m["content"]))

    def missing_evidence():
        if GATE_BLOCKED in retries:
            return None
        if retries.count(VERDICT_ASK) < 2:
            return VERDICT_ASK, ids["checker"]
        return GATE_BLOCKED, texts[0]["sender_id"]

    if verdict(texts[-1]["content"]) is None:
        if NO_VERDICT in retries:
            return None
        if retries.count(VERDICT_ASK) < 2:
            return VERDICT_ASK, ids["checker"]
        return NO_VERDICT, texts[0]["sender_id"]
    if verdict(texts[-1]["content"]) != "PASSED":
        return None
    # Radar 6 Dec (ATDD): the last item repeats the job's own check command. R1031 room 78c9d84a closed on an item that
    # never named `sh offline.sh .`; until some Planner handoff to Builder carries it, that command is the final item.
    cmd = job_check(texts[0]["content"])
    handoffs = [m["content"] for m in texts if m["sender_id"] == ids["planner"] and handed_to_builder(m["content"], ids)]
    startup = STARTUP.search(texts[0]["content"])
    if startup and cmd:
        active = _item(handoff_only(handoffs[-1].split(REFERENCE)[0])) if handoffs else ""
        output = TAG.sub("", texts[-1]["content"]).replace("*", "").replace("`", "")
        if re.search(r"^\s*Check exit:\s*[1-9]\d*\b", output, re.M):
            return missing_evidence()
        if active.startswith(START) and "--ready" in startup.group(1):
            if "PASSED: built and ready" not in output:
                return missing_evidence()
        if not active.startswith(FINAL) or cmd not in active:
            return staged_item("", texts[0]["content"], startup.group(1), bool(handoffs)), ids["builder"]
        if cmd.startswith("sh check.sh ") and not re.search(r"^\s*Check exit: 0\s*$", output, re.M):
            return missing_evidence()
        expected = re.search(r"Check:\s*`[^`]+` prints `([^`]+)`", texts[0]["content"])
        if expected:
            # A bare verdict, an echoed command or a prefix such as 1 in 10 cannot close.
            pattern = rf"^\s*(?:PASSED:?\s+)?{re.escape(expected.group(1))}(?=\s|$)"
            if not re.search(pattern, output, re.M):
                return missing_evidence()
    if cmd and not any(cmd in h for h in handoffs):
        return f"Final item: the job's own check, unchanged. Check: `{cmd}`", ids["builder"]
    # R1042: with the gate as the check, a PASSED counts only with the gate's own line ("PASSED: built ...")
    gate_asked = retries.count(GATE_ASK)
    if cmd and "offline.sh" in cmd and "PASSED: built" not in texts[-1]["content"].replace("*", ""):  # R1155: **PASSED**: is the gate line in bold
        if gate_asked < 2:
            return GATE_ASK, ids["checker"]
        # Exhausting the retry budget is a blocked job, never evidence of success.
        if any(m["sender_id"] == ids["planner"] and GATE_BLOCKED in m["content"] for m in texts):
            return None
        return GATE_BLOCKED, texts[0]["sender_id"]
    # The verdict may follow a preamble (R1058 room 3). Preserve the evidence line,
    # not "I need to run the verification script" from the first line of that post.
    verdicts = [next(line.strip() for line in TAG.sub("", m["content"]).splitlines() if VERDICT.match(line))
                for m in texts[1:] if m["sender_id"] == ids["checker"] and verdict(m["content"])]
    lines = "\n".join(f"{n}. {v}" for n, v in enumerate(verdicts, 1))
    return f"Job closed. Checker verdicts, in order:\n{lines}", texts[0]["sender_id"]


# R1030 rooms eb9c459a and 909e9a1e: the Planner tried tools it lacks and ended its turn with no text, so nothing reached
# the room and the factory stalled before item 1. A silent Planner turn gets this prompt instead (NUDGES times per room).
NUDGE = ("Your last turn posted nothing to the room, so the factory is stalled. You need no tool: post the numbered list "
         "and a last line that starts with @Builder and carries the first open item, its check and the job's literal values.")
# R1072 room d7d8db66: the Planner wrote the files out in text and asked the person "Do you have a way to create
# these files?". No seat named, so the stock fallback sent it to the person, who never answers: the room stalled.
ASKED = ("Your last turn asked the person and named no seat; nobody answers here, so the factory is stalled. You need no "
         "tool: Builder writes every file. Post the numbered list and a last line that starts with @Builder and carries "
         "the first open item, its check and the job's literal values.")
NUDGES = 2
# Room 2a11cfc2: Builder retried one denied command 37 times. Permissions stay; the turn ends and goes to review.
DENY_LIMIT = 5  # room 4fd22924: at 3, every turn ended on its opening `find` before any edit
DENIED_NOTE = ("My build turn stopped after repeated denied commands; no success is claimed. Run the current item's "
               "check on the workspace as it stands and report PASSED or BLOCKED with the output. @Checker")
# Exposure run 8 (8c6426f7): Checker reran the failing job check 12+ times a turn without replying, three timeouts.
# Exposure run 21: an 8 min stage-2 check fit twice in a 20 min turn, so 3 never came; one failure on HEAD decides.
RERUN_LIMIT = 1
# Exposure run 26: three APIError turns in 2 min posted "no verdict" twice and ended the job. A model outage
# posts nothing; the same turn is replayed every API_WAIT s, API_RETRIES times in a row (about 1 h).
API_WAIT, API_RETRIES = 120, 30
TIMEOUT_NOTE ="No verdict yet: my turn hit its time limit before the check finished. @Planner"
TAMPER_NOTE = "No verdict counts: offline.sh, the judge, was changed during my turn and was restored from the repo. @Planner"
GATE = Path(__file__).resolve().parent.parent / "gate" / "offline.sh"
UNCLEAR_NOTE = "No explicit review verdict. Request a clear decision from Checker. @Planner"
ASK_AGAIN = tuple(n.split(" @")[0] for n in (TIMEOUT_NOTE, TAMPER_NOTE, UNCLEAR_NOTE))  # a Planner turn started by these is VERDICT_ASK


def restore_gate(directory: str) -> bool:
    """R1045 room r1044-timeout3: the Checker may edit the judge through bash (edit is denied, bash is not)."""
    ws = Path(directory) / "offline.sh"
    if not ws.exists() or ws.read_bytes() == GATE.read_bytes():
        return False
    ws.write_bytes(GATE.read_bytes())
    return True


def silent(text: str, replied: bool) -> bool:
    return not replied and not (text or "").strip()


def strands(text: str, replied: bool, verdicts: bool = True) -> bool:
    """A Planner text with no seat named that does not close would go to the person, who never answers (R1072).
    R1074: before any Checker verdict nothing can close, so a PASSED in the text (the restated job check) is no close."""
    return not replied and bool((text or "").strip()) and not last_seat(text, "planner") and not (verdicts and closes(text))


async def whole_room(tools, room_id: str, max_pages: int = 100) -> dict:
    """Every page of the room context (oldest first). R1159: page 1 alone missed the newest posts in a long run."""
    data, page = [], 1
    while page <= max_pages:  # shortcut: 100 pages x 100 events caps one room; a longer run reads only its oldest 10k
        ctx = await tools.fetch_room_context(room_id=room_id, page=page, page_size=100)
        data += ctx["data"]
        if not ctx["data"] or page >= ctx.get("meta", {}).get("total_pages", 1):
            break
        page += 1
    return {"data": data}


def active_check(item: str) -> str | None:
    """The one command a staged review runs: the startup probe or, on the final item, the job's check."""
    active = item.partition(REFERENCE)[0].strip()
    dispatch = os.environ.get("DF_JOB", "")
    probe = STARTUP.search(dispatch)
    if not probe:
        return None
    if active.startswith(START):
        return probe.group(1)
    return job_check(dispatch) if active.startswith(FINAL) else None


def checked_reply(reply: str, request: str, item: str, outputs: dict[str, str]) -> str:
    """Bind a decision to this reviewer's own command results, never quoted output."""
    active = item.partition(REFERENCE)[0].strip()
    dispatch = os.environ.get("DF_JOB", "")
    probe = STARTUP.search(dispatch)
    if not probe or active.startswith("Slice:"):
        return reply
    if not active.startswith((START, FINAL)):
        return UNCLEAR_NOTE
    command = active_check(item)
    head = outputs.get("git rev-parse HEAD", "").strip()
    actual = outputs.get(command, "").strip()
    if not head:
        # Room e5b2e5ed: the probe and the Git read landed in different turns. Both gates read and
        # verify HEAD themselves in the reviewer's own call, so their first line is that read.
        head = (re.match(r"Checking revision: ([a-f0-9]{40})\n", actual) or [None, ""])[1]
    if not head and actual.startswith("BLOCKED:"):
        return actual  # Exposure run 9 (1ce7b13d): a dirty checkout blocks before the gate prints any revision
    if not command or not actual or not re.fullmatch("[a-f0-9]{40}", head):
        return reply if verdict(reply) == "BLOCKED" else UNCLEAR_NOTE
    if head not in re.findall(r"\b[a-f0-9]{40}\b", request.partition(REVIEW)[0]):
        return f"BLOCKED: post the full current commit for review. Checker found {head}."
    if not actual.startswith(f"Checking revision: {head}\n"):
        # A dirty checkout blocks either check before it can report a tested revision.
        return actual if actual.startswith("BLOCKED:") else UNCLEAR_NOTE
    if active.startswith(START):
        port, path = command.split()[-2:]
        expected = f"PASSED: built and ready on PORT={port}, GET {path} = 200"
        ok = actual.splitlines()[-1] == expected and not re.search(r"^BLOCKED:", actual, re.M)
        if ok:
            actual = expected
    else:
        ok = actual.endswith("\nCheck exit: 0") and not re.search(r"^Check exit: [1-9]", actual, re.M)
    # A failed tool result can veto a pass. A green result cannot supply a verdict.
    if not ok:
        return f"BLOCKED: independent check failed on {head}.\n{actual}"
    if verdict(reply) == "BLOCKED":
        return reply
    # Room 4b1716ea: one sentence, then the probe's own pass line. That closing line decides;
    # a bare or quoted PASSED after a preamble still does not.
    # Exposure run 2 (75a0fbf0): the pass line sat in a ``` fence, followed by a plain-text @handle.
    lines = [line.strip().replace("*", "") for line in TAG.sub("", reply).strip().splitlines()
             if line.strip() and not re.fullmatch(r"`{3}\w*|(@\S+\s*)+", line.strip())]
    closing = bool(lines) and lines[-1].startswith("PASSED") and lines[-1] in actual.splitlines()
    if not VERDICT.match(TAG.sub("", reply).strip()) and not closing:
        return UNCLEAR_NOTE
    return f"PASSED on {head}\n{actual}"


class RoutingOpencodeAdapter(OpencodeAdapter):
    def __init__(self, *a, seat: str, seat_ids: dict[str, str], only_room: str | None = None, peer_rest=None, **k):
        super().__init__(*a, **k)
        self._seat, self._ids, self._room = seat, seat_ids, only_room
        self._peer_rest = peer_rest  # Planner only: the Checker key's REST client, read-only, for _whole_room
        self._calls, self._nudged = {}, {}  # room -> last on_message call / nudges sent
        self._mute = int(os.environ.get("DF_MUTE_PLANNER", "0"))

    async def _whole_room(self, tools, room_id: str) -> dict:
        ctx = await whole_room(tools, room_id)
        rest = getattr(self, "_peer_rest", None)
        if self._seat != "planner" or rest is None:
            return ctx
        # Exposure run 6 (room de0dece5): BAND gives a key only the posts it sent or was named in, so the Checker's
        # BLOCKED to Builder never reached the Planner and two old asks ended the job. Merge the Checker's view.
        peer = await whole_room(AgentTools(room_id, rest), room_id)
        merged = {m["id"]: m for m in ctx["data"] + peer["data"]}
        return {"data": sorted(merged.values(), key=lambda m: str(m["inserted_at"]))}

    def _mcp_tool_visibility(self) -> dict[str, bool]:
        # Room 6e35370e: a direct band_send_message bypassed every text routing check.
        # Planner works from the dispatched spec and room history. Only the adapter posts.
        if self._seat == "planner":
            return {"*": False}
        # A direct BAND tool reply skips the staged handoff and its requirements.
        # Local OpenCode tools still follow the seat's permissions.
        if STARTUP.search(os.environ.get("DF_JOB", "")):
            return {f"{self.config.mcp_server_name}_*": False}
        return super()._mcp_tool_visibility()

    async def on_message(self, msg, tools, *a, room_id: str, **k):
        # R1015: on start the seats answered the backlog of 5 old test rooms (95 posts), and NIM answered 429
        if self._room and room_id != self._room:
            tools.turn.settle()  # ended by us: no model call, no missing-reply notice in that room
            return
        if self._seat == "builder" and msg.sender_id == self._ids["planner"]:
            msg = dataclasses.replace(msg, content=handoff_only(msg.content))
        self._calls[room_id] = (msg, tools, a, k)
        scope = os.environ.get("DF_CHECK_SCOPE")
        if scope and self._seat in ("builder", "checker"):
            # The full reference names integration even during startup. Use only
            # the active handoff, including the original item on a retry.
            if self._seat == "checker":
                request = await self._review_request(room_id, tools)
                if msg.sender_id == self._ids["planner"] and REVIEW in request:
                    # Room 8a0643ca: both retries ran the probe without reading HEAD.
                    # Keep the bounded room prompt intact and replay the actual handoff.
                    msg = dataclasses.replace(msg, content=(
                        f"{request}\n\nReview retry. Run git rev-parse HEAD again now, then the "
                        "check named below. Start with PASSED or BLOCKED. One line only."
                    ))
                item = request.partition(REVIEW)[2]
                # Exposure run 7 (c4d3262f): the reference ends with the startup check, and on the final item the
                # Checker ran that line three times. The prompt's last line names the one command that counts.
                cmd = active_check(item)
                if cmd:
                    msg = dataclasses.replace(msg, content=(
                        f"{msg.content}\n\n{TRY if item.startswith(FINAL) else ''}\nGive the check a timeout of "
                        f"600000. Your check for this item, and only this one: `{cmd}`."))
            elif msg.sender_id == self._ids["planner"]:
                item = _item(msg.content)
            else:
                item = (msg.content or "").partition(REWORK)[2]
            final = item.startswith(FINAL) and REFERENCE in item
            Path(scope).write_text("final" if final else "limited")
        return await super().on_message(msg, tools, *a, room_id=room_id, **k)

    async def _nudge(self, room_id: str, prompt: str = NUDGE):
        msg, tools, a, k = self._calls[room_id]
        log.info("nudge %d room=%s", self._nudged[room_id], room_id)
        try:
            for _ in range(60):  # the silent turn is still closing when its fallback runs
                try:
                    return await super().on_message(dataclasses.replace(msg, content=prompt), tools, *a, room_id=room_id, **k)
                except InputNotAccepted:
                    await asyncio.sleep(1)
            log.warning("nudge gave up room=%s: the room still had an active turn after 60 s", room_id)
        except Exception as e:  # a background task fails silently otherwise
            log.exception("nudge failed room=%s: %s", room_id, e)

    async def _for_review(self, room_id, tools, reply: str) -> str:
        # BAND shows Checker only messages addressed to it. Copy the current Planner
        # item, including the original spec, on a normal turn and on a timeout.
        call = self._calls.get(room_id)
        if call and call[0].sender_id == self._ids["planner"]:
            item = call[0].content
        elif call and call[0].sender_id == self._ids["checker"] and REWORK in (call[0].content or ""):
            item = call[0].content.rpartition(REWORK)[2]
        else:
            history = (await whole_room(tools, room_id))["data"]
            item = next((m["content"] for m in reversed(history)
                         if m.get("message_type") == "text" and m["sender_id"] == self._ids["planner"]
                         and handed_to_builder(m["content"], self._ids)), "")
        if REFERENCE not in item:
            return reply
        return f"{reply}{REVIEW}{_item(handoff_only(item))}"

    async def _report_tool_result(self, room_state, tool_name, state, call_id):
        # Keep the SDK's original event in BAND. Store only this turn's last result
        # per check, even when an earlier attempt at the same command succeeded.
        turn = room_state.turn
        probe = STARTUP.search(os.environ.get("DF_JOB", ""))
        if self._seat == "checker" and turn is not None and probe and tool_name == "bash":
            cmd = (state.input or {}).get("command")
            # OpenCode may prepend a change to the exact configured workspace.
            # Match only the literal simple path. Never parse arbitrary shell text.
            directory = self.config.directory
            if cmd and re.fullmatch(r"/[\w./-]+", directory):
                cmd = cmd.removeprefix(f"cd {directory} && ")
            if cmd == "git status --short && git rev-parse HEAD":
                # checked_reply requires the output to be exactly one full revision.
                cmd = "git rev-parse HEAD"
            output = state.reported_output if state.status == "completed" else None
            if cmd and cmd.startswith("git rev-parse HEAD && ") and isinstance(output, str):
                # Exposure run 27, stage 2: the Git read and the check in one call; split them at the revision line.
                cmd = cmd.removeprefix("git rev-parse HEAD && ")
                sha, _, output = output.partition("\n")
                if re.fullmatch("[a-f0-9]{40}", sha):
                    turn.review_outputs = {**getattr(turn, "review_outputs", {}), "git rev-parse HEAD": sha + "\n"}
                else:
                    cmd = None  # not a revision first: an unknown shape stays unmeasured
            if cmd and cmd in ("git rev-parse HEAD", probe.group(1), job_check(os.environ["DF_JOB"])):
                if not hasattr(turn, "review_outputs"):
                    turn.review_outputs = {}
                turn.review_outputs[cmd] = output if isinstance(output, str) else ""
                # only a failing run counts: a green check still needs the reviewer's own PASSED
                if cmd != "git rev-parse HEAD" and not turn.review_outputs[cmd].rstrip().endswith(("Check exit: 0", "= 200")):
                    turn.reruns = getattr(turn, "reruns", 0) + 1
                    if turn.reruns == RERUN_LIMIT:  # the reply comes from the measured output (checked_reply)
                        log.warning("checker turn stopped after %d runs of the check", RERUN_LIMIT)
                        await self._abort_turn(turn, "rerun")
        # Room 218fa264: Checker also looped on denials after measuring the failure, until three timeouts.
        if self._seat in ("builder", "checker") and turn is not None and tool_name == "bash" and state.status == "error":
            # A denial is reported as a tool error; a failing command still completes with its exit code.
            turn.denied = getattr(turn, "denied", 0) + 1
            if turn.denied == DENY_LIMIT:
                log.warning("%s turn stopped after %d denied commands", self._seat, DENY_LIMIT)
                await self._abort_turn(turn, "denied")
        elif self._seat == "builder" and turn is not None and tool_name == "bash" and getattr(turn, "denied", 0) < DENY_LIMIT:
            turn.denied = 0  # a command that ran breaks the streak; the Checker's count stays for the whole turn
        await super()._report_tool_result(room_state, tool_name, state, call_id)

    async def _review_request(self, room_id, tools):
        """Recover the active item, without copying an old verdict or build output."""
        call = self._calls.get(room_id)
        if not call:
            return ""
        if call[0].sender_id == self._ids["builder"]:
            request = call[0].content
        elif call[0].sender_id == self._ids["planner"]:
            # A request to repeat the verdict contains no requirements of its own.
            history = (await whole_room(tools, room_id))["data"]
            request = next((m["content"] for m in reversed(history)
                            if m.get("message_type") == "text" and m["sender_id"] == self._ids["builder"]), "")
        else:
            return ""
        return request or ""

    async def _report_timeout(self, room_id, turn):
        await super()._report_timeout(room_id, turn)
        if self._seat == "checker":
            restore_gate(self.config.directory)  # the next check runs on the real judge  # R1044: the Planner gets the turn and asks for the verdict again (VERDICT_ASK)
            await turn.tools.send_message(TIMEOUT_NOTE, mentions=[{"id": self._ids["planner"]}])
        elif self._seat == "builder":
            # R1057: a passing product was left without a handoff after a Builder timeout.
            # The Checker owns the verdict, even when the workspace is incomplete.
            restore_gate(self.config.directory)
            note = ("My build turn hit its time limit; no success is claimed. Run the current item's check "
                    "on the workspace as it stands and report PASSED or BLOCKED with the output. @Checker"
                    + self._current_commit())
            await turn.tools.send_message(await self._for_review(room_id, turn.tools, note),
                                          mentions=[{"id": self._ids["checker"]}])
        elif self._seat == "planner":
            # Exposure run 20, stage 2: the Planner timed out on the final PASSED and nobody closed; the room sat idle
            # for 4 h. The next item or the close comes from the verdicts, as for a Planner turn that names no seat.
            try:
                report = closing_report((await self._whole_room(turn.tools, room_id))["data"], self._ids)
            except Exception:  # an unreadable room keeps the stock notice; the room cap still ends it
                log.exception("planner timeout: room unreadable")
                report = None
            if report:
                await turn.tools.send_message(report[0], mentions=[{"id": report[1]}])

    def _current_commit(self) -> str:
        # Room 553573ac: a stopped turn posted no revision, so every review asked for it again.
        # Reading HEAD reports a fact; it never commits on the seat's behalf.
        try:
            head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.config.directory,
                                  capture_output=True, text=True, timeout=10).stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            head = ""  # the note still goes to review, without a revision
        return f"\nCurrent commit: {head}" if re.fullmatch("[a-f0-9]{40}", head) else ""

    async def _after_api_error(self, room_id: str):
        await asyncio.sleep(API_WAIT)
        msg, tools, a, k = self._calls[room_id]
        for _ in range(60):  # the failed turn may still be closing
            try:
                return await self.on_message(msg, tools, *a, room_id=room_id, **k)
            except InputNotAccepted:
                await asyncio.sleep(1)
        log.warning("api retry gave up room=%s: the room still had an active turn after 60 s", room_id)

    async def _deliver_fallback_text(self, room_id, turn):
        if self._seat == "builder" and getattr(turn, "denied", 0) >= DENY_LIMIT and not turn.tools.turn.replied:
            turn.text_parts = {"denied": DENIED_NOTE + self._current_commit()}  # an abort, not an outage: never replayed
        retries = self.__dict__.setdefault("_api_retries", {})
        empty = not turn.tools.turn.replied and not any(p.strip() for p in turn.text_parts.values())
        if getattr(turn, "last_error_message", None) and empty and not getattr(turn, "review_outputs", None):
            if room_id in self._calls and retries.get(room_id, 0) < API_RETRIES:
                retries[room_id] = retries.get(room_id, 0) + 1
                log.warning("%s turn failed on the model API (%s); replay %d in %d s", self._seat,
                            turn.last_error_message, retries[room_id], API_WAIT)
                self._api_retry_task = asyncio.create_task(self._after_api_error(room_id))  # kept: see _nudge_task
                return
        else:
            retries.pop(room_id, None)
        if self._seat == "planner" and getattr(self, "_mute", 0) and not turn.tools.turn.replied:
            self._mute -= 1  # R1043: DF_MUTE_PLANNER=N drops the first N Planner texts, to see the nudge in a live room
            turn.text_parts = {}
        if self._seat == "checker" and restore_gate(self.config.directory):
            turn.text_parts, turn.pending_mentions = {"tamper": TAMPER_NOTE}, [{"id": self._ids["planner"]}]
            return await super()._deliver_fallback_text(room_id, turn)
        call = self._calls.get(room_id) if self._seat == "planner" else None
        if call and any(n in (call[0].content or "") for n in ASK_AGAIN) and not turn.tools.turn.replied:
            turn.text_parts = {}  # R1044: the answer to a Checker timeout is VERDICT_ASK, from closing_report below
        text = "\n".join(p for p in turn.text_parts.values() if p.strip())
        # R1015: the Planner did close (13 tokens, no seat named), but the R999 guard below dropped that text
        ctx = None
        if self._seat == "planner" and not turn.tools.turn.replied and text and last_seat(text, "planner") == "builder":
            ctx = await self._whole_room(turn.tools, room_id)
            # A proposed next item does not override a missing check on the current one.
            report = closing_report(ctx["data"], self._ids)
            if report and report[0] in (VERDICT_ASK, NO_VERDICT, GATE_BLOCKED, GATE_ASK):
                turn.text_parts = {"report": report[0]}
                turn.pending_mentions = [{"id": report[1]}]
                return await super()._deliver_fallback_text(room_id, turn)
            text = with_job_check(text, ctx["data"], self._ids)  # first: the room keeps handoffs with these lines appended
            turn.text_parts = {"handoff": text}
            if repeats_passed(text, ctx["data"], self._ids):
                text = ""  # an item already PASSED is not work: go to the final item or the close
        # Exposure run 2 (75a0fbf0): a Planner that named no seat after a PASSED ended the job blocked; the next
        # staged item or the close comes from the dispatch and the verdicts, so a stranded text gets them too.
        if self._seat == "planner" and not turn.tools.turn.replied and (not text or closes(text) or strands(text, False)) and not last_seat(text, "planner"):
            ctx = ctx or await self._whole_room(turn.tools, room_id)
            report = closing_report(ctx["data"], self._ids)
            if report:
                # the final item goes to Builder alone: the Planner's "all done" text would read as part of the item
                if report[0].startswith("Job closed"):
                    text = close_to_person(text)  # R1121: the model closed by naming @Planner
                parts = (text, report[0]) if report[0].startswith("Job closed") else (report[0],)
                turn.text_parts = {"report": "\n\n".join(p for p in parts if p)}
                turn.pending_mentions = [{"id": report[1]}]
                return await super()._deliver_fallback_text(room_id, turn)
        verdicts = ctx is None or any(m.get("sender_id") == self._ids["checker"] for m in ctx["data"])
        stuck = self._seat == "planner" and (silent(text, turn.tools.turn.replied) or strands(text, turn.tools.turn.replied, verdicts))
        if stuck and self._nudged.get(room_id, 0) < NUDGES and room_id in self._calls:
            self._nudged[room_id] = self._nudged.get(room_id, 0) + 1
            self._nudge_task = asyncio.create_task(self._nudge(room_id, NUDGE if not text else ASKED))  # kept: a bare task can be collected mid-run
            return
        if stuck and self._nudged.get(room_id, 0) >= NUDGES:
            # The stock fallback would send a permission request back to the dispatcher.
            ctx = ctx or await self._whole_room(turn.tools, room_id)
            first = next((m for m in ctx["data"] if m.get("message_type") == "text" and m.get("content", "").strip()), None)
            # Practice 98b50644: the Planner exhausted both retries before item one.
            # Dispatch only the predeclared startup step, never invent a solution or verdict.
            if (first and STARTUP.search(first["content"]) and job_check(first["content"])
                    and all(m is first or m.get("message_type") != "text"
                            or not m.get("content", "").strip() for m in ctx["data"])):
                turn.text_parts = {"handoff": with_job_check("", ctx["data"], self._ids)}
                turn.pending_mentions = [{"id": self._ids["builder"]}]
                return await super()._deliver_fallback_text(room_id, turn)
            if first:
                turn.text_parts = {"report": NO_HANDOFF}
                turn.pending_mentions = [{"id": first["sender_id"]}]
            else:
                turn.text_parts, turn.pending_mentions = {}, []
            return await super()._deliver_fallback_text(room_id, turn)
        if self._seat == "builder" and not turn.tools.turn.replied:
            # Room 6ca933bc: a handoff without the full revision spent both verdict requests on asking for it.
            # The adapter reports the actual HEAD. Checker still reads it and runs the check itself.
            commit = self._current_commit()
            if commit and commit.rpartition(" ")[2] not in text:
                text += commit
                turn.text_parts = {"text": text}
            review = await self._for_review(room_id, turn.tools, text)
            if review != text:
                turn.text_parts = {"review": review}
        nxt = next_seat(text, self._seat)
        if self._seat == "checker" and not turn.tools.turn.replied:
            request = await self._review_request(room_id, turn.tools)
            item = request.rpartition(REVIEW)[2]
            if REFERENCE not in item:
                item = ""
            if item or STARTUP.search(os.environ.get("DF_JOB", "")):
                # Room c94806e7: two green reviews became "no verdict" and the raw reply was lost.
                log.info("checker reply before review rules: %r", text[:300])
                text = checked_reply(text, request, item, getattr(turn, "review_outputs", {}))
                turn.text_parts = {"review": text}
                if text == UNCLEAR_NOTE:
                    nxt = "planner"

            # The reviewer quoted its instructions under a roster in room 360c7aa8.
            # Neither the quoted example nor a name in that roster is a decision.
            decision = verdict(text)
            # Require a leading pass. A later block can still send a defect back for repair.
            leading = VERDICT.match(TAG.sub("", text).strip())
            if item and (not decision or (decision == "PASSED" and not leading)):
                nxt = "planner"
                turn.text_parts = {"unclear": UNCLEAR_NOTE}
            elif item and decision == "PASSED":
                nxt = "planner"
            elif item:
                nxt = "builder"
                # Route before appending the task, which may itself contain handles.
                failure = close_to_person(text.partition(REWORK)[0])
                turn.text_parts = {"rework": failure + REWORK + item}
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
        scoped = item_scope(state.replay_messages)
        # R1021: no Planner handoff in this key's view (room 7700b50d: the Checker saw only the job it posted) means
        # nothing earlier belongs to the item; item_scope hands back the same list object when it found no handoff
        state.replay_messages = [] if scoped is state.replay_messages else scoped
        return state


if __name__ == "__main__":  # self-check with the replies seen in the room on 5 Dec
    # R1121 room, last Planner line. The person who posted the job has to accept the result;
    # the close named @Planner, so that person never got it.
    r1121 = ("Both work items completed and verified. All test cases (0, 1, -2, 7) pass "
             "for both is_even and is_odd. @Planner")
    r1121_room = "[Checker] \nPASSED, +1 passed in 0.00s\n"
    assert "@Planner" in r1121 and "@Planner" not in planner_post(r1121, r1121_room), planner_post(r1121, r1121_room)
    assert planner_post(r1121, r1121_room).endswith("is_odd.")
    assert planner_post(r1121, "[Person] @Planner build it\n") == r1121  # R1074: no Checker PASSED yet
    assert planner_post("1. item\n@Builder do it", r1121_room).endswith("@Builder do it")
    assert close_to_person("Job closed. @Planner") == "Job closed."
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
    # R1042 room r1042-literals: the Checker posted a bare "PASSED" without running offline.sh; the gate said not healthy
    ids3 = {"planner": "p", "builder": "b", "checker": "c"}
    gate_job = [{"message_type": "text", "sender_id": "u", "content": "@Planner Build. Check: `sh offline.sh . 30 x 5` prints PASSED."},
                {"message_type": "text", "sender_id": "p", "content": "@Builder 1. Build\nCheck: `sh offline.sh . 30 x 5`"}]
    bare = gate_job + [{"message_type": "text", "sender_id": "c", "content": "@[[e25d]] PASSED"}]
    assert closing_report(bare, ids3) == (GATE_ASK, "c"), closing_report(bare, ids3)
    shown = gate_job + [{"message_type": "text", "sender_id": "c", "content": "PASSED: built and healthy with --network none after 2s; GET x = 200, body 5"}]
    assert closing_report(shown, ids3)[0].startswith("Job closed")
    # R1155 toy room 3d006d0b: the gate passed but the Checker wrapped the verdict in Markdown bold, twice, and the job was blocked
    bold = gate_job + [{"message_type": "text", "sender_id": "c", "content": "@[[e25d]] **PASSED**: built and healthy with --network none after 7s; GET x = 200, body 5"}]
    assert closing_report(bold, ids3)[0].startswith("Job closed"), closing_report(bold, ids3)
    # R1041 room c1996ffe: the handoff "1. Create Dockerfile ... port 8000" carried no check; Builder served {"status": "ok"}
    job = [{"message_type": "text", "sender_id": "u", "content": "@Planner Build /add. Check: `sh offline.sh . 30 \"http://x/add?a=2&b=3\" 5` prints PASSED."}]
    assert with_job_check("@Builder 1. Create Dockerfile", job).startswith("@Builder 1. Create Dockerfile\nCheck: `sh offline.sh . 30 \"http://x/add?a=2&b=3\" 5`")
    assert with_job_check("@Builder 1. x. Check: `sh offline.sh . 30 \"http://x/add?a=2&b=3\" 5`", job).count("offline.sh") == 1
    assert with_job_check("@Builder 1. x", []) == "@Builder 1. x"
    # R1042 room r1041-check: the Planner list said /health -> "ok" but the @Builder line did not; Builder wrote OK
    job[0]["content"] = "@[[e25d]] @Planner GET /health answers 200 with body ok. Check: `sh offline.sh . 30 x 5` prints PASSED."
    out = with_job_check("@Builder 1. Build it", job)
    assert "Job, for its literal values: GET /health answers 200 with body ok." in out, out
    assert with_job_check(out, job) == out  # already carried: nothing appended twice
    # R1073 room f73a58b6: the check sat in the Planner's preface, not on the @Builder line, so nothing was appended and the
    # Checker (who sees only the handoff) invented `cd /tmp/... && docker build`, was declined and looped with Builder
    pre = "Check: `sh offline.sh . 30 x 5` prints PASSED.\n1. Dockerfile\n\n@[[92a8]]info8/df-builder Dockerfile on port 8000"
    assert "Check: `sh offline.sh . 30 x 5`" in handoff_only(with_job_check(pre, job)), handoff_only(with_job_check(pre, job))
    # R1040 room r1039-add2: a query string is not a question; this PASSED bounced Builder<->Checker for 5 min
    assert next_seat("info8/df-checker\n\nCheck passed: **PASSED: GET /add?a=2&b=3 = 200, body 5**\n\n- GET /add?a=X&b=Y -> sum", "checker") == "planner"
    assert next_seat("PASSED, but which port should /add?a=1 use?", "checker") == "builder"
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
    live = [{"message_type": "text", "content": "@Planner is_even, then is_odd", "sender_name": "Person"},  # R1021
            {"message_type": "text", "content": "1. is_even\n2. is_odd\n@info8/df-builder Add is_even(n)", "sender_name": "DF Planner"}]
    assert ItemHistory().convert(live).replay_messages == ["[DF Planner]: @info8/df-builder Add is_even(n)"]
    assert ItemHistory().convert(live[:1]).replay_messages == []  # R1016 Checker view: its own job post only
    h = ("@[[92a8]]info8/df-planner Restate: ...\n1. Create mathx.py with is_even(n)\n2. Add is_odd(n)\n"
         "@[[92a8]]info8/df-builder Start with item 1: Create mathx.py with is_even(n).")  # R1022 room 9657d3ea
    assert handoff_only(h) == "@[[92a8]]info8/df-builder Start with item 1: Create mathx.py with is_even(n).", handoff_only(h)
    assert handoff_only("no seat named here") == "no seat named here"
    ids = {"planner": "p", "builder": "b", "checker": "c"}
    room = [  # R1014 room c0254f42 as the Planner sees it (sender ids shortened)
        {"message_type": "text", "sender_id": "c", "content": "@[[e25d]] @Planner Add is_even(n) ... 0, 1, -2 and 7."},
        {"message_type": "text", "sender_id": "p", "content": "1. ...\n@[[92a8]]info8/df-builder the first open item"},
        {"message_type": "text", "sender_id": "c", "content": "PASSED. Both is_even and is_odd handle 0, 1, -2, 7. @[[e25d]]info8/df-planner"},
        {"message_type": "event", "sender_id": "p", "content": "Token usage: input=280 output=61"},
        {"message_type": "text", "sender_id": "c", "content": "PASSED. Both `is_even(n)` and `is_odd(n)` are implemented.\n2 passed"},
    ]
    text, to = closing_report(room, ids)
    assert to == "c" and text.count("\n") == 2 and "2. PASSED. Both `is_even(n)`" in text and "@[[" not in text, text
    assert closing_report(room + [{"message_type": "text", "sender_id": "p", "content": "@[[1cab]] Job complete.\n\n" + text},
                                  {"message_type": "text", "sender_id": "c", "content": "PASSED"}], ids) is None  # R1016
    # R1028 room 9241a2b4: the Checker ran nothing and echoed the Builder, "Tests passed: 2 passed"; that closed the job
    echo = room[:4] + [{"message_type": "text", "sender_id": "c", "content": "@[[e25d]]info8/df-checker Tests passed: 2 passed in 0.00s"}]
    assert closing_report(echo, ids) == (VERDICT_ASK, "c")  # R1034: it does not close; the Checker is asked for the verdict
    echo += [{"message_type": "text", "sender_id": "p", "content": VERDICT_ASK}, echo[-1]] * 2
    assert closing_report(echo, ids) == (NO_VERDICT, echo[0]["sender_id"])  # no ask loop
    echo += [{"message_type": "text", "sender_id": "p", "content": NO_VERDICT}, echo[-1]]
    assert closing_report(echo, ids) is None
    echo += [{"message_type": "text", "sender_id": "p", "content": "@Builder Next item"}, echo[-1]]
    assert closing_report(echo, ids) == (VERDICT_ASK, "c")
    assert closing_report(room[:4] + [{"message_type": "text", "sender_id": "c", "content": "**PASSED** 2 passed"}], ids)
    assert closing_report(room[:2], ids) is None  # last word is the Planner own handoff: nothing to report
    # Radar 6 Dec: a job with a stated check closes only after a handoff that carried that exact command
    svc = [{"message_type": "text", "sender_id": "person", "content": "@Planner Build a service. Check: `sh offline.sh .` prints PASSED."},
           {"message_type": "text", "sender_id": "p", "content": "@[[b]] Create app.py answering GET /health"},
           {"message_type": "text", "sender_id": "c", "content": "PASSED: app.py answers 200"}]
    assert job_check(svc[0]["content"]) == "sh offline.sh ." and job_check("no check here") is None
    assert closing_report(svc, ids) == ("Final item: the job's own check, unchanged. Check: `sh offline.sh .`", "b")
    svc += [{"message_type": "text", "sender_id": "p", "content": "@[[b]] Final item: the job's own check, unchanged. Check: `sh offline.sh .`"},
            {"message_type": "text", "sender_id": "c", "content": "PASSED: built and healthy"}]
    assert closing_report(svc, ids) == ("Job closed. Checker verdicts, in order:\n1. PASSED: app.py answers 200\n2. PASSED: built and healthy", "person")
    assert closing_report(room[:4] + [{"message_type": "text", "sender_id": "c", "content": "BLOCKED: no is_odd"}], ids) is None
    # R1034 room 3df5dd43: the Checker's last post had no verdict, the Planner's "done" was dropped, the room stalled
    ask = closing_report(svc + [{"message_type": "text", "sender_id": "c", "content": "Let me verify the Dockerfile:"}], ids)
    assert ask == (VERDICT_ASK, "c"), ask
    # R1035 room 82935b4b: the answer to the ask pasted the gate line under a preamble; that line is the verdict
    assert verdict("I already ran the check. The result was:\n\nPASSED: built and healthy; GET /health = 200, body ok\n\n@[[e25d]]x") == "PASSED"
    assert verdict("Tests passed: 2 passed") is None
    # R1036 room fa68f716: the Planner handed Builder the same PASSED item 95 times and never reached the final item
    done = [{"message_type": "text", "sender_id": "p", "content": "@[[b]]info8/df-builder @[[b]]Builder Create app.py on port 8000"},
            {"message_type": "text", "sender_id": "b", "content": "app.py exists"}, {"message_type": "text", "sender_id": "c", "content": "PASSED"}]
    assert repeats_passed("@Builder Create app.py on port 8000", done, ids)
    assert not repeats_passed("@Builder Create the Dockerfile", done, ids)
    assert not repeats_passed("@Builder Create app.py on port 8000", done[:2], ids)
    import asyncio
    from types import SimpleNamespace
    from band.core.turn import Turn
    stub = SimpleNamespace(turn=Turn())
    other = RoutingOpencodeAdapter.__new__(RoutingOpencodeAdapter)
    other._room = "test-room"
    asyncio.run(other.on_message(None, stub, None, None, None, is_session_bootstrap=False, room_id="old-room"))
    assert stub.turn.complete  # an old room is settled without touching OpenCode (no attribute of a real adapter read)

    # R1030: a silent Planner turn is prompted again with NUDGE, at most NUDGES times per room; a Builder is never nudged
    sent, posted = [], []

    async def fake_on_message(self, msg, tools, *a, room_id, **k):
        if len(sent) == 0 and msg.content == NUDGE and not getattr(fake_on_message, "busy_once", False):
            fake_on_message.busy_once = True
            raise InputNotAccepted("still closing")
        sent.append(msg.content)

    async def fake_deliver(self, room_id, turn):
        posted.append(turn.text_parts)
    OpencodeAdapter.on_message, OpencodeAdapter._deliver_fallback_text = fake_on_message, fake_deliver
    nud = RoutingOpencodeAdapter.__new__(RoutingOpencodeAdapter)
    nud._seat, nud._ids, nud._room, nud._calls, nud._nudged = "planner", ids, None, {}, {}
    job = dataclasses.make_dataclass("M", ["content", "sender_id"])("@Planner build it", "person")
    quiet = type("T", (), {"text_parts": {}, "pending_mentions": [], "tools": type("X", (), {"turn": type("Y", (), {"replied": False})(),
             "fetch_room_context": staticmethod(lambda **k: asyncio.sleep(0, {"data": []}))})()})()

    async def silent_room():
        await nud.on_message(job, None, room_id="r")
        for _ in range(NUDGES + 1):
            await nud._deliver_fallback_text("r", quiet)
            await nud._nudge_task
    asyncio.run(silent_room())
    assert sent == ["@Planner build it"] + [NUDGE] * NUDGES, sent  # third silent turn: no more prompts
    assert posted == [{}], posted  # only the turn after the last nudge reaches the stock fallback
    assert silent("", False) and not silent("1. item", False) and not silent("", True)
    # R1072: a Planner text that names no seat and does not close is a question to the person: nudged, never posted
    sent.clear(); posted.clear(); nud._nudged = {}
    asker = type("T", (), {"text_parts": {"t": "I lack a write tool. Files needed: main.py, Dockerfile.\nDo you have a way "
                                          "to create these files?"}, "pending_mentions": [], "tools": quiet.tools})()

    async def asked_room():
        await nud.on_message(job, None, room_id="r")
        await nud._deliver_fallback_text("r", asker)
        await nud._nudge_task
    asyncio.run(asked_room())
    assert sent == ["@Planner build it", ASKED] and posted == [], (sent, posted)
    assert strands("Do you have a way to create these files?", False) and not strands("1. x\n@Builder 1. x", False)
    assert not strands("Job closed. Checker verdicts: PASSED", False) and not strands("Do you?", True)
    # R1074 room e990c520 (r1074-rate/room2): the Planner restated the job ("... prints PASSED"), listed 4 items and
    # mentioned only itself. closes() read the restated PASSED as a verdict and dropped the turn: no nudge, room stalled.
    sent.clear(); posted.clear(); nud._nudged = {}
    restated = ("@info8/df-planner\n\nBuild an HTTP service ... Check: `sh offline.sh . 30 \"http://127.0.0.1:8000/add?"
                "a=2&b=3\" 5` prints PASSED.\n\n1. Create Dockerfile\n2. Create main.py\n\n@info8/df-planner")
    echo = type("T", (), {"text_parts": {"t": restated}, "pending_mentions": [], "tools": quiet.tools})()

    async def echo_room():
        await nud.on_message(job, None, room_id="r")
        await nud._deliver_fallback_text("r", echo)
        await nud._nudge_task
    asyncio.run(echo_room())
    assert sent == ["@Planner build it", ASKED] and posted == [], (sent, posted)
    assert strands(restated, False, verdicts=False) and not strands("Job closed. PASSED", False, verdicts=True)
    # R1043 room 69853398 (r1041-rate/3): the Planner went silent and no NUDGE ever reached OpenCode, with nothing in
    # the seat log. A nudge that gives up or raises must leave a line there.
    import logging
    seen = []
    log.addHandler(type("H", (logging.Handler,), {"emit": lambda self, r: seen.append(r.getMessage())})())

    async def busy(self, msg, tools, *a, room_id, **k):
        raise InputNotAccepted("busy")

    async def boom(self, msg, tools, *a, room_id, **k):
        raise RuntimeError("stale tools")
    real_sleep = asyncio.sleep
    asyncio.sleep = lambda s, *r: real_sleep(0, *r)
    for fake, want in ((busy, "gave up"), (boom, "stale tools")):
        OpencodeAdapter.on_message = fake
        nud._nudged = {}

        async def one():
            await nud._deliver_fallback_text("r", quiet)
            await asyncio.wait({nud._nudge_task})
        asyncio.run(one())
        assert any(want in s for s in seen), (want, seen)
    asyncio.sleep = real_sleep
    OpencodeAdapter.on_message = fake_on_message
    # R1044 room 50922624 (r1041-rate/2): the Checker turn timed out at 300 s with no verdict (DF_TIMEOUT_CHECKER=N shortens it to see this live); the stock notice names no
    # seat, so nobody got the turn and the room stalled with a passing product. The Planner must get it, to ask again.
    told = []

    async def stock_timeout(self, room_id, turn):
        told.append("stock")
    OpencodeAdapter._report_timeout = stock_timeout
    tturn = type("T", (), {"tools": type("X", (), {"send_message": staticmethod(lambda c, mentions=None: asyncio.sleep(0, told.append((c, mentions))))})()})()
    chk = RoutingOpencodeAdapter.__new__(RoutingOpencodeAdapter)
    chk._calls = {}
    chk._seat, chk._ids, chk.config = "checker", ids, type("C", (), {"directory": "/nonexistent"})()
    asyncio.run(chk._report_timeout("r", tturn))
    assert told[0] == "stock" and told[1] == (TIMEOUT_NOTE, [{"id": ids["planner"]}]), told
    assert verdict(TIMEOUT_NOTE) is None  # so closing_report answers it with VERDICT_ASK
    # Exposure run 20, stage 2: the Planner timed out on the final PASSED and the room sat idle for 4 h.
    told.clear()
    ptools = type("X", (), {"send_message": staticmethod(lambda c, mentions=None: asyncio.sleep(0, told.append((c, mentions)))),
                            "fetch_room_context": staticmethod(lambda **k: asyncio.sleep(0, {"data": svc}))})()
    asyncio.run(RoutingOpencodeAdapter._report_timeout(nud, "r", type("T", (), {"tools": ptools})()))
    assert told[0] == "stock" and told[1][0].startswith("Job closed. Checker verdicts") and told[1][1] == [{"id": "person"}], told
    told.clear(); asyncio.run(RoutingOpencodeAdapter._report_timeout(nud, "r", tturn))
    assert told == ["stock"], told  # nothing to report: the stock notice only
    told.clear()
    builder = RoutingOpencodeAdapter.__new__(RoutingOpencodeAdapter)
    builder._seat, builder._ids, builder.config = "builder", ids, chk.config
    builder._calls = {"r": (type("Msg", (), {"sender_id": ids["planner"], "content": "@Builder Build"})(),)}
    asyncio.run(builder._report_timeout("r", tturn))
    assert len(told) == 2 and told[1][1] == [{"id": ids["checker"]}], told
    assert verdict(told[1][0]) is None and "Run the current item" in told[1][0], told
    assert next_seat(told[1][0], "builder") == "checker"
    # R1044 room baa6f53e: the note reached the Planner, which wrote 400 lines on why IT had timed out and never asked
    posted.clear()
    note = dataclasses.make_dataclass("M", ["content", "sender_id"])(TIMEOUT_NOTE.replace("@Planner", "@[[p]]Planner"), "c")  # as BAND delivers it
    asyncio.run(nud.on_message(note, None, room_id="t"))
    musing = type("T", (), {"text_parts": {"t": "The check timed out. Maybe Docker is missing..."}, "pending_mentions": [], "tools": type("X", (), {
              "turn": type("Y", (), {"replied": False})(), "fetch_room_context": staticmethod(lambda **k: asyncio.sleep(0, {"data": [svc[0], {"message_type": "text", "sender_id": "c", "content": TIMEOUT_NOTE}]}))})()})()
    asyncio.run(nud._deliver_fallback_text("t", musing))
    assert posted == [{"report": VERDICT_ASK}] and musing.pending_mentions == [{"id": "c"}], (posted, musing.pending_mentions)
    # R1045 room r1044-timeout3: the Checker rewrote the workspace offline.sh (the judge) with sed -i through bash
    import tempfile
    from pathlib import Path
    ws = Path(tempfile.mkdtemp())
    (ws / "offline.sh").write_text(GATE.read_text().replace("dir=$1;", "dir=${1:?missing dir};"))
    chk.config = type("C", (), {"directory": str(ws)})()
    posted.clear()
    cheat = type("T", (), {"text_parts": {"t": "PASSED: built and healthy"}, "pending_mentions": [], "tools": type("X", (), {"turn": type("Y", (), {"replied": False})()})()})()
    asyncio.run(chk._deliver_fallback_text("r", cheat))
    assert (ws / "offline.sh").read_text() == GATE.read_text()  # restored from the repo
    assert posted == [{"tamper": TAMPER_NOTE}] and cheat.pending_mentions == [{"id": "p"}] and verdict(TAMPER_NOTE) is None, posted
    posted.clear(); asyncio.run(chk._deliver_fallback_text("r", cheat))
    assert posted == [{"tamper": TAMPER_NOTE}] or posted == [cheat.text_parts], posted
    honest = type("T", (), {"text_parts": {"t": "PASSED: built and healthy"}, "pending_mentions": [], "tools": cheat.tools})()
    posted.clear(); asyncio.run(chk._deliver_fallback_text("r", honest))
    assert posted == [{"t": "PASSED: built and healthy"}], posted  # an unchanged judge leaves the verdict alone
    note2 = dataclasses.make_dataclass("M", ["content", "sender_id"])(TAMPER_NOTE.replace("@Planner", "@[[p]]Planner"), "c")
    asyncio.run(nud.on_message(note2, None, room_id="t2")); posted.clear()
    musing.text_parts = {"t": "Why would it edit the judge?"}; musing.pending_mentions = []
    asyncio.run(nud._deliver_fallback_text("t2", musing))
    assert musing.pending_mentions == [{"id": "c"}], musing.pending_mentions  # answered with VERDICT_ASK too
    # R1036: the 96th "Create app.py" becomes the job's final item, sent to Builder alone
    posted.clear()
    room36 = [svc[0]] + done
    again = type("T", (), {"text_parts": {"t": "@Builder Create app.py on port 8000"}, "pending_mentions": [], "tools": type("X", (), {
              "turn": type("Y", (), {"replied": False})(), "fetch_room_context": staticmethod(lambda **k: asyncio.sleep(0, {"data": room36}))})()})()
    asyncio.run(nud._deliver_fallback_text("r", again))
    assert posted == [{"report": "Final item: the job's own check, unchanged. Check: `sh offline.sh .`"}] and again.pending_mentions == [{"id": "b"}], posted
    # R1159 official run 6e35370e (1,300+ room events): context comes oldest first, so page 1 never held the Checker's
    # last word or the asks already sent; VERDICT_ASK went out 6 times and the close never came. Read every page.
    def paged(room, size=2):
        async def fetch(*, room_id, page=1, page_size=50):
            return {"data": room[(page - 1) * size:page * size], "meta": {"page": page, "total_pages": -(-len(room) // size)}}
        return fetch
    posted.clear()
    long_done = type("T", (), {"text_parts": {"t": "All items done."}, "pending_mentions": [], "tools": type("X", (), {
                     "turn": type("Y", (), {"replied": False})(), "fetch_room_context": staticmethod(paged(svc))})()})()
    asyncio.run(nud._deliver_fallback_text("long", long_done))
    assert posted and "\n\nJob closed. Checker verdicts" in posted[0]["report"] and long_done.pending_mentions == [{"id": "person"}], (posted, long_done.pending_mentions)
    print("route ok")
