"""Closure must never convert a missing judge result into success."""
import asyncio
import copy
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).parent))
import route

IDS = {"planner": "p", "builder": "b", "checker": "c"}
CHECK = 'sh offline.sh . 30 "http://127.0.0.1:8000/add?a=2&b=3" 5'


def post(sender, content):
    return {"message_type": "text", "sender_id": sender, "content": content}


def room(attempts=0, result="PASSED"):
    messages = [post("person", f'@Planner Build the service. Check: `{CHECK}` prints PASSED.'),
                post("p", f'@Builder Build the service. Check: `{CHECK}`')]
    for _ in range(attempts):
        messages += [post("c", "PASSED"), post("p", route.GATE_ASK)]
    return messages + [post("c", result)]


class ClosingReportTests(unittest.TestCase):
    def test_missing_output_requests_are_bounded_and_never_become_success(self):
        for attempts in (0, 1):
            self.assertEqual(route.closing_report(room(attempts), IDS), (route.GATE_ASK, "c"))
        for attempts in (2, 3, 10):
            with self.subTest(attempts=attempts):
                report, recipient = route.closing_report(room(attempts), IDS)
                self.assertTrue(report.startswith("Job blocked."), report)
                self.assertNotIn("Job closed", report)
                self.assertEqual(recipient, "person")

    def test_adapter_delivers_blocked_report_to_person(self):
        adapter = route.RoutingOpencodeAdapter.__new__(route.RoutingOpencodeAdapter)
        adapter._seat, adapter._ids, adapter._calls, adapter._nudged = "planner", IDS, {}, {}
        turn = SimpleNamespace(text_parts={"text": "The job is complete."}, pending_mentions=[],
                               tools=SimpleNamespace(turn=SimpleNamespace(replied=False),
                                                     fetch_room_context=AsyncMock(return_value={"data": room(2)})))
        delivered = []

        async def capture(_self, _room, emitted):
            delivered.append((copy.deepcopy(emitted.text_parts), copy.deepcopy(emitted.pending_mentions)))

        with patch.object(route.OpencodeAdapter, "_deliver_fallback_text", capture):
            asyncio.run(adapter._deliver_fallback_text("fixture", turn))
        self.assertEqual(len(delivered), 1)
        text = "\n".join(delivered[0][0].values())
        self.assertTrue(text.startswith("Job blocked."), text)
        self.assertNotIn("The job is complete", text)
        self.assertEqual(delivered[0][1], [{"id": "person"}])

    def test_planner_cannot_send_or_inspect_files_but_other_seats_keep_their_tools(self):
        for seat in IDS:
            adapter = route.RoutingOpencodeAdapter.__new__(route.RoutingOpencodeAdapter)
            adapter._seat, adapter._mcp_server_name = seat, "band_probe"
            adapter.config = SimpleNamespace(mcp_server_name="band")
            with self.subTest(seat=seat):
                expected = {"*": False} if seat == "planner" else {"band_*": False, "band_probe_*": True}
                self.assertEqual(adapter._mcp_tool_visibility(), expected)

    def test_official_run_permission_request_never_goes_to_the_person(self):
        import json
        transcript = Path(__file__).parents[1] / "evid/official-s1/room.txt"
        lines = transcript.read_text().splitlines()
        prefix = "18:03:29 [DF Planner] "
        original = next(line[len(prefix):] for line in lines if line.startswith(prefix + '{"name": "band_send_message", "args"'))
        args = json.loads(original)["args"]
        self.assertEqual(args["mentions"], ["@info8"])
        self.assertIn("Need permission", args["content"])
        timeout = next(line.split("] ", 1)[1] for line in lines if line.startswith("18:03:14 [DF Checker] No verdict"))
        asks = [line.split("] ", 1)[1] for line in lines if "[DF Planner] " in line and route.VERDICT_ASK in line]
        self.assertEqual(len(asks), 5)
        for attempts in (0, 1, 2, len(asks)):
            with self.subTest(attempts=attempts):
                messages = room()[:2] + [post("c", timeout)]
                for ask in asks[:attempts]:
                    messages.extend([post("p", ask), post("c", timeout)])
                adapter = route.RoutingOpencodeAdapter.__new__(route.RoutingOpencodeAdapter)
                adapter._seat, adapter._ids = "planner", IDS
                adapter._calls = {"fixture": (SimpleNamespace(content=timeout),)}
                adapter._nudged = {"fixture": route.NUDGES}
                tools = SimpleNamespace(turn=SimpleNamespace(replied=False),
                                        send_message=AsyncMock(), fetch_room_context=AsyncMock(return_value={"data": messages}))
                turn = SimpleNamespace(text_parts={"text": args["content"]}, pending_mentions=[{"id": "person"}],
                                       tools=tools, last_error_message=None)
                adapter.config = SimpleNamespace(fallback_send_agent_text=True)
                asyncio.run(adapter._deliver_fallback_text("fixture", turn))
                tools.send_message.assert_awaited_once()
                delivery = tools.send_message.await_args
                if attempts < 2:
                    self.assertEqual(delivery.args[0], route.VERDICT_ASK)
                    self.assertEqual(delivery.kwargs["mentions"], [{"id": "c"}])
                else:
                    self.assertTrue(delivery.args[0].startswith("Job blocked."))
                    self.assertNotIn("permission", delivery.args[0])
                    self.assertNotIn("Job closed", delivery.args[0])
                    self.assertEqual(delivery.kwargs["mentions"], [{"id": "person"}])

    def test_exhausted_nudges_cannot_send_a_permission_request_by_fallback(self):
        adapter = route.RoutingOpencodeAdapter.__new__(route.RoutingOpencodeAdapter)
        adapter._seat, adapter._ids, adapter._calls = "planner", IDS, {}
        adapter._nudged = {"fixture": route.NUDGES}
        adapter.config = SimpleNamespace(fallback_send_agent_text=True)
        tools = SimpleNamespace(turn=SimpleNamespace(replied=False), send_message=AsyncMock(),
                                fetch_room_context=AsyncMock(return_value={"data": room()[:1]}))
        turn = SimpleNamespace(text_parts={"text": "Need permission to write. @info8"},
                               pending_mentions=[{"id": "person"}], tools=tools, last_error_message=None)
        asyncio.run(adapter._deliver_fallback_text("fixture", turn))
        delivery = tools.send_message.await_args
        self.assertTrue(delivery.args[0].startswith("Job blocked."), delivery)
        self.assertNotIn("permission", delivery.args[0])
        self.assertEqual(delivery.kwargs["mentions"], [{"id": "person"}])

    def test_missing_output_block_is_not_reposted(self):
        messages = room(2)
        report = route.closing_report(messages, IDS)
        messages += [post("p", report[0]), post("c", "PASSED")]
        self.assertIsNone(route.closing_report(messages, IDS))

    def test_real_gate_line_survives_preamble_in_published_room(self):
        transcript = Path(__file__).parents[1] / "evid/r1058-live/3/room.txt"
        # This exact Checker reply is in the failed R1058 room, after the real gate ran.
        text = transcript.read_text()
        start = text.index("09:37:06 [DF Checker] ") + len("09:37:06 [DF Checker] ")
        reply = text[start:text.index("\n09:37:06 [DF Checker] Token usage:", start)]
        report, recipient = route.closing_report(room(2, reply), IDS)
        self.assertTrue(report.startswith("Job closed."))
        self.assertIn("3. PASSED: built and still running", report)
        self.assertIn("body 5", report)
        self.assertNotIn("I need to run", report)
        self.assertEqual(recipient, "person")

    def test_late_real_evidence_can_close_a_previously_blocked_room(self):
        messages = room(2)
        report = route.closing_report(messages, IDS)
        messages += [post("p", report[0]), post("c", "PASSED: built and healthy; GET /add = 200, body 5")]
        self.assertTrue(route.closing_report(messages, IDS)[0].startswith("Job closed."))

    def test_blocked_checker_and_missing_final_handoff_do_not_close(self):
        self.assertIsNone(route.closing_report(room(2, "BLOCKED: service unavailable"), IDS))
        messages = room(0, "PASSED: built and healthy")
        messages[1] = post("p", "@Builder Create app.py")
        report, recipient = route.closing_report(messages, IDS)
        self.assertTrue(report.startswith("Final item:"))
        self.assertEqual(recipient, "b")


class StartupTests(unittest.TestCase):
    root = Path(__file__).parents[1] / "evid/official-s1"
    spec = (root / "job-stage-1.txt").read_text().strip()
    probe = "sh offline.sh stage-1 60 --ready 8080 /health"
    dispatch = spec + f"\nStartup check: `{probe}`"
    job = [post("person", dispatch)]

    def test_real_oversized_handoff_becomes_startup_only_with_all_requirements(self):
        transcript = (self.root / "room.txt").read_text()
        raw = next(line for line in transcript.splitlines() if "]]Builder Create stage-1/app.py" in line)
        handoff = route.with_job_check(raw, self.job)
        self.assertTrue(handoff.startswith("@Builder Startup only:"), handoff[:140])
        self.assertNotIn("handling all required endpoints", handoff)
        self.assertEqual(route.job_check(handoff), self.probe)
        self.assertEqual(handoff.count(self.spec.removeprefix("@Planner ")), 1)
        self.assertEqual(route.handoff_only(handoff), handoff)
        self.assertEqual(route.with_job_check(handoff, self.job), handoff)

    def test_passed_startup_cannot_close_on_the_quoted_final_check(self):
        start = route.with_job_check("@Builder Build all", self.job)
        messages = self.job + [post("p", start), post("c", "PASSED: built and ready")]
        report, recipient = route.closing_report(messages, IDS)
        self.assertEqual(recipient, "b")
        self.assertTrue(report.startswith("@Builder Final item:"), report[:80])
        self.assertEqual(route.job_check(report), "sh check.sh 1")
        self.assertIn(self.spec.removeprefix("@Planner "), report)
        messages += [post("p", report), post("c", "PASSED: built and ready")]
        self.assertFalse(route.closing_report(messages, IDS)[0].startswith("Job closed"))
        messages[-1] = post("c", "PASSED\nclaimed stage: none")
        self.assertFalse(route.closing_report(messages, IDS)[0].startswith("Job closed"))
        messages[-1] = post("c", "PASSED\nclaimed stage: 1 on the shipped checks")
        self.assertEqual(route.closing_report(messages, IDS), (route.VERDICT_ASK, "c"))
        messages[-1]["content"] += "\nCheck exit: 0"
        self.assertTrue(route.closing_report(messages, IDS)[0].startswith("Job closed"))

    def test_partial_claim_with_nonzero_exit_is_not_a_clean_check(self):
        start = route.with_job_check("@Builder Build", self.job, IDS)
        messages = self.job + [post("p", start), post("c", "PASSED: built and ready")]
        final = route.with_job_check("@Builder Finish", messages, IDS)
        output = "PASSED\nclaimed stage: 1 (88% of its suites)\nCheck exit: 1"
        messages += [post("p", final), post("c", output)]
        self.assertEqual(route.closing_report(messages, IDS), (route.VERDICT_ASK, "c"))

    def test_intermediate_item_stays_local_and_last_handoff_wins(self):
        start = route.with_job_check("@Builder Build all", self.job)
        messages = self.job + [post("p", start), post("c", "PASSED: built and ready")]
        local = route.with_job_check("@Builder Slice: one behavior. Verify: run its focused test", messages, IDS)
        self.assertIn("Slice: one behavior", local)
        self.assertIn(self.spec.removeprefix("@Planner "), local)
        self.assertEqual(route.closing_report(messages + [post("p", local), post("c", "PASSED")], IDS)[1], "b")
        final = route.with_job_check("@Builder Finish the job", messages, IDS)
        self.assertTrue(final.startswith("@Builder Final item:"))
        self.assertIn("Finish the job", final)
        after = messages + [post("p", final), post("c", "PASSED"), post("p", local), post("c", "PASSED")]
        self.assertEqual(route.closing_report(after, IDS)[1], "b")

    def test_plan_stays_in_room_but_not_in_active_item(self):
        plan = "1. Start\n2. Verify one behavior\n3. Integrate"
        result = route.with_job_check(plan + "\n@Builder Build all", self.job, IDS)
        self.assertTrue(result.startswith(plan))
        self.assertNotIn(plan, route.handoff_only(result))
        self.assertIn("Startup only:", route.handoff_only(result))

    def test_stalled_first_dispatch_can_only_delegate_explicit_startup_once(self):
        adapter = route.RoutingOpencodeAdapter.__new__(route.RoutingOpencodeAdapter)
        adapter._seat, adapter._ids, adapter._calls = "planner", IDS, {}
        adapter._nudged = {"fixture": route.NUDGES}
        adapter.config = SimpleNamespace(fallback_send_agent_text=True)
        messages = self.job.copy()
        for recipient in ("b", "person"):
            tools = SimpleNamespace(turn=SimpleNamespace(replied=False), send_message=AsyncMock(),
                                    fetch_room_context=AsyncMock(return_value={"data": messages}))
            turn = SimpleNamespace(text_parts={}, pending_mentions=[], tools=tools, last_error_message=None)
            asyncio.run(adapter._deliver_fallback_text("fixture", turn))
            delivery = tools.send_message.await_args
            self.assertEqual(delivery.kwargs["mentions"], [{"id": recipient}])
            if recipient == "b":
                self.assertEqual(route.job_check(delivery.args[0]), self.probe)
                self.assertIn("Startup only:", delivery.args[0])
            else:
                self.assertEqual(delivery.args[0], route.NO_HANDOFF)
            messages.append(post("p", delivery.args[0]))

    def test_bare_startup_verdict_cannot_unlock_next_instruction(self):
        start = route.with_job_check("@Builder Build", self.job, IDS)
        messages = self.job + [post("p", start), post("c", "PASSED")]
        adapter = route.RoutingOpencodeAdapter.__new__(route.RoutingOpencodeAdapter)
        adapter._seat, adapter._ids, adapter._calls = "planner", IDS, {}
        adapter.config = SimpleNamespace(fallback_send_agent_text=True)
        for attempt in range(3):
            tools = SimpleNamespace(turn=SimpleNamespace(replied=False), send_message=AsyncMock(),
                                    fetch_room_context=AsyncMock(return_value={"data": messages}))
            turn = SimpleNamespace(text_parts={"text": "@Builder Finish"}, pending_mentions=[],
                                   tools=tools, last_error_message=None)
            asyncio.run(adapter._deliver_fallback_text("fixture", turn))
            delivery = tools.send_message.await_args
            self.assertEqual(delivery.kwargs["mentions"], [{"id": "c" if attempt < 2 else "person"}])
            self.assertEqual(delivery.args[0], route.VERDICT_ASK if attempt < 2 else route.GATE_BLOCKED)
            messages += [post("p", delivery.args[0]), post("c", "PASSED")]

    def test_room_expands_handles_before_replay(self):
        plan = "1. Serve\n2. Finish"
        active = "@[[92a83ea7-70e1-401f-bf16-b60a2a66d227]]Builder Startup only: run the probe"
        self.assertEqual(route.handoff_only(plan + "\n" + active), active)

    def test_reviewer_does_not_inherit_the_plan_from_a_doubled_live_handle(self):
        # bbc1457b: the SDK expanded Builder twice before the Reviewer received it.
        handle = "@[[1cab6206-fdc7-4ef7-8764-f70caa26dcf1]]info8/df-builderBuilder"
        active = f"{handle} Startup only: build and start"
        self.assertEqual(route.handoff_only("Plan:\n1. Later work\n" + active), active)
        self.assertEqual(route._item(route.handoff_only(active)), "Startup only: build and start")

    def test_prior_retries_do_not_spend_final_budget_and_no_early_close(self):
        start = route.with_job_check("@Builder Build all", self.job, IDS)
        messages = self.job + [post("p", start), post("p", route.VERDICT_ASK),
                               post("p", route.VERDICT_ASK), post("c", "PASSED: built and ready")]
        final = route.with_job_check("@Builder Finish", messages, IDS)
        messages += [post("p", final), post("c", "PASSED\nclaimed stage: 10")]
        for _ in range(2):
            self.assertEqual(route.closing_report(messages, IDS), (route.VERDICT_ASK, "c"))
            messages += [post("p", route.VERDICT_ASK), post("c", "PASSED")]
        self.assertEqual(route.closing_report(messages, IDS), (route.GATE_BLOCKED, "person"))

    def checker_delivery(self, request, reply, sender="b", history=None):
        adapter = route.RoutingOpencodeAdapter.__new__(route.RoutingOpencodeAdapter)
        adapter._seat, adapter._ids = "checker", IDS
        adapter._calls = {"room": (SimpleNamespace(sender_id=sender, content=request),)}
        adapter.config = SimpleNamespace(fallback_send_agent_text=True, directory=str(self.root))
        tools = SimpleNamespace(turn=SimpleNamespace(replied=False), send_message=AsyncMock(),
                                fetch_room_context=AsyncMock(return_value={"data": history or []}))
        turn = SimpleNamespace(text_parts={"text": reply}, pending_mentions=[],
                               tools=tools, last_error_message=None)
        asyncio.run(adapter._deliver_fallback_text("room", turn))
        delivery = tools.send_message.await_args
        return delivery.args[0], delivery.kwargs["mentions"]

    def test_staged_seats_keep_local_tools_but_delegate_room_delivery(self):
        adapter = route.RoutingOpencodeAdapter.__new__(route.RoutingOpencodeAdapter)
        adapter._mcp_server_name = "band_probe"
        adapter.config = SimpleNamespace(mcp_server_name="band")
        with patch.dict(route.os.environ, DF_JOB=self.dispatch):
            for adapter._seat in ("builder", "checker"):
                self.assertEqual(adapter._mcp_tool_visibility(), {"band_*": False})

    def test_real_rejections_return_the_full_assignment_once(self):
        transcript = (self.root / "room.txt").read_text()
        item = route.with_job_check("@Builder Build", self.job, IDS)
        builder = route.RoutingOpencodeAdapter.__new__(route.RoutingOpencodeAdapter)
        builder._ids = IDS
        builder._calls = {"room": (SimpleNamespace(sender_id="p", content=item),)}
        request = asyncio.run(builder._for_review("room", None, "Build timed out. @Checker"))
        for timestamp in ("17:10:24", "17:15:46", "17:20:53"):
            end = transcript.index(timestamp + " [DF Checker] Token usage:")
            block = transcript[:end].rsplit(" [DF Checker] ", 1)[1].strip()
            self.assertEqual(route.verdict(block), "BLOCKED")
            with self.subTest(timestamp=timestamp):
                text, to = self.checker_delivery(request, block)
                self.assertEqual(to, [{"id": "b"}])
                self.assertIn("Dockerfile", text)
                self.assertEqual(text.count(self.spec.removeprefix("@Planner ")), 1)
                self.assertIn(route._item(item), text)
                self.assertNotIn("Build timed out.", text)
                self.assertEqual(self.checker_delivery(request, text)[0], text)

    def test_builder_can_resubmit_from_the_rejection_without_room_history(self):
        start = route.with_job_check("@Builder Start", self.job, IDS)
        request = "Revision one" + route.REVIEW + route._item(start)
        blocked, _ = self.checker_delivery(request, "BLOCKED missing file @Builder")
        builder = route.RoutingOpencodeAdapter.__new__(route.RoutingOpencodeAdapter)
        builder._ids = IDS
        builder._calls = {"room": (SimpleNamespace(sender_id="c", content=blocked),)}
        tools = SimpleNamespace(fetch_room_context=AsyncMock(return_value={"data": []}))
        review = asyncio.run(builder._for_review("room", tools, "Revision two @Checker"))
        self.assertEqual(review, "Revision two @Checker" + route.REVIEW + route._item(start))
        tools.fetch_room_context.assert_not_awaited()
        self.assertEqual(self.checker_delivery(review, "PASSED: built and ready"),
                         ("PASSED: built and ready", [{"id": "p"}]))

    def test_rejected_retry_uses_latest_builder_review_not_the_planner_nudge(self):
        start = route.with_job_check("@Builder Start", self.job, IDS)
        final = route.with_job_check("@Builder Finish", self.job + [post("p", start)], IDS)
        marker = "\n\nReview this item independently:\n"
        history = [post("b", "Old" + marker + route._item(start)), post("b", "Current" + marker + route._item(final)),
                   post("p", route.VERDICT_ASK)]
        text, to = self.checker_delivery(route.VERDICT_ASK, "BLOCKED missing output @Planner", "p", history)
        self.assertEqual(to, [{"id": "b"}])
        self.assertIn(route._item(final), text)
        self.assertNotIn("Startup only:", text)
        self.assertNotIn("@Planner", text)

    def test_staged_reviewer_cannot_route_a_quoted_mandate_as_a_pass(self):
        # 360c7aa8 at 03:33:29 UTC, reduced to the roster and quoted instruction.
        request = "Revision" + route.REVIEW + route._item(route.with_job_check("@Builder Start", self.job, IDS))
        roster = "1. @Planner\n2. @Builder\n3. @Checker\n"
        quote = "PASSED, plus the check output posted in this room that supports it."
        for reply in (roster + quote + "\nOK I'll report PASSED.", roster + "Still looking",
                      "Example reply:\nPASSED: built and ready\nI still need to run the probe."):
            text, to = self.checker_delivery(request, reply)
            self.assertEqual(to, [{"id": "p"}])
            self.assertIsNone(route.verdict(text))
            self.assertNotIn(quote, text)
            self.assertTrue(any(note in text for note in route.ASK_AGAIN))
        passed = "PASSED: built and ready on PORT=8080, GET /health = 200"
        self.assertEqual(self.checker_delivery(request, roster + passed)[1], [{"id": "p"}])

    def test_seat_scope_tracks_assignment_rework_and_review_retry(self):
        from dataclasses import dataclass
        from tempfile import TemporaryDirectory

        @dataclass
        class Message:
            sender_id: str
            content: str

        start = route.with_job_check("@Builder Start", self.job, IDS)
        final = route.with_job_check("@Builder Finish", self.job + [post("p", start)], IDS)
        request = "Review" + route.REVIEW + route._item(final)
        history = [post("b", request), post("p", route.VERDICT_ASK)]
        adapter = route.RoutingOpencodeAdapter.__new__(route.RoutingOpencodeAdapter)
        adapter._ids, adapter._room, adapter._calls = IDS, "room", {}
        tools = SimpleNamespace(fetch_room_context=AsyncMock(return_value={"data": history}))
        with TemporaryDirectory() as tmp, patch.object(route.OpencodeAdapter, "on_message", new_callable=AsyncMock) as send:
            scope = Path(tmp) / "current"
            with patch.dict(route.os.environ, DF_CHECK_SCOPE=str(scope), DF_JOB=self.dispatch):
                for seat, sender, body, expected in [
                    ("builder", "p", start, "limited"),
                    ("builder", "p", final, "final"),
                    ("builder", "c", "BLOCKED" + route.REWORK + route._item(final), "final"),
                    ("builder", "c", "BLOCKED" + route.REWORK + route._item(start), "limited"),
                    ("checker", "b", request, "final"),
                    ("checker", "b", "startup" + route.REVIEW + route._item(start), "limited"),
                    ("checker", "p", route.VERDICT_ASK, "final"),
                    ("checker", "b", "Final item: no assignment", "limited"),
                ]:
                    adapter._seat = seat
                    asyncio.run(adapter.on_message(Message(sender, body), tools, room_id="room"))
                    if body == route.VERDICT_ASK:
                        retry = send.await_args.args[0].content
                        self.assertIn("git rev-parse HEAD", retry)
                        self.assertIn(request, retry)
                        self.assertEqual(retry.count(route.REFERENCE), 1)
                    self.assertTrue(scope.is_file())
                    self.assertEqual(scope.read_text(), expected, body[:30])

    def test_reviewer_prompt_ends_with_the_one_check_of_the_active_item(self):
        from dataclasses import dataclass

        @dataclass
        class Message:
            sender_id: str
            content: str

        # Exposure run 7 (room c4d3262f): on the final item the Checker ran the reference's last line, the startup
        # probe, three times instead of the job check, and the job closed with no verdict after 6 minutes.
        start = route.with_job_check("@Builder Start", self.job, IDS)
        final = route.with_job_check("@Builder Finish", self.job + [post("p", start)], IDS)
        final_cmd = route.job_check(self.dispatch)
        request = "Review" + route.REVIEW + route._item(final)
        adapter = route.RoutingOpencodeAdapter.__new__(route.RoutingOpencodeAdapter)
        adapter._seat, adapter._ids, adapter._room, adapter._calls = "checker", IDS, "room", {}
        tools = SimpleNamespace(fetch_room_context=AsyncMock(return_value={"data": [post("b", request)]}))
        with patch.object(route.OpencodeAdapter, "on_message", new_callable=AsyncMock) as send, \
                patch.dict(route.os.environ, DF_CHECK_SCOPE="/dev/null", DF_JOB=self.dispatch):
            for sender, body, cmd in [("b", request, final_cmd), ("p", route.VERDICT_ASK, final_cmd),
                                      ("b", "startup" + route.REVIEW + route._item(start), self.probe)]:
                asyncio.run(adapter.on_message(Message(sender, body), tools, room_id="room"))
                prompt = send.await_args.args[0].content
                self.assertTrue(prompt.rstrip().endswith(f"`{cmd}`."), prompt[-200:])

    def test_startup_must_report_the_same_commit_as_the_reviewer(self):
        revision = "a" * 40
        item = route._item(route.with_job_check("@Builder Start", self.job, IDS))
        ready = "PASSED: built and ready on PORT=8080, GET /health = 200"
        with patch.dict(route.os.environ, DF_JOB=self.dispatch):
            for prefix in ("", "Checking revision: " + "b" * 40 + "\n"):
                outputs = {"git rev-parse HEAD": revision, self.probe: prefix + ready}
                self.assertEqual(route.checked_reply("PASSED", revision, item, outputs), route.UNCLEAR_NOTE)
            outputs[self.probe] = "BLOCKED: commit product changes\nCheck exit: 1"
            failure = route.checked_reply("PASSED", revision, item, outputs)
            self.assertEqual(route.verdict(failure), "BLOCKED")
            self.assertIn("commit product changes", failure)

    def test_startup_compares_the_reported_endpoint_and_allows_cold_image_logs(self):
        revision = "a" * 40
        item = route._item(route.with_job_check("@Builder Start", self.job, IDS))
        ready = "PASSED: built and ready on PORT=8080, GET /health = 200"
        outputs = {"git rev-parse HEAD": revision, self.probe: f"Checking revision: {revision}\nPulling fs layer\n" + ready}
        with patch.dict(route.os.environ, DF_JOB=self.dispatch):
            self.assertEqual(route.checked_reply("PASSED", revision, item, outputs),
                             f"PASSED on {revision}\n{ready}")
            for wrong in (ready.replace("8080", "8000"), ready.replace("/health", "/"),
                          ready + "\nBLOCKED: unexpected restart"):
                outputs[self.probe] = f"Checking revision: {revision}\n" + wrong
                self.assertEqual(route.verdict(route.checked_reply("PASSED", revision, item, outputs)), "BLOCKED")

    def test_measured_pass_closing_a_preamble_is_the_decision(self):
        # Room 4b1716ea 19:13:45 UTC: the probe passed on the handed-off commit and the raw reply ended
        # on the pass line after one sentence. It cost a verdict request; in c94806e7 two such replies blocked the job.
        revision = "a" * 40
        item = route._item(route.with_job_check("@Builder Start", self.job, IDS))
        ready = "PASSED: built and ready on PORT=8080, GET /health = 200"
        outputs = {"git rev-parse HEAD": revision, self.probe: f"Checking revision: {revision}\n" + ready}
        with patch.dict(route.os.environ, DF_JOB=self.dispatch):
            said = "The builder has already completed this item. Let me verify by running the check:\n" + ready
            self.assertEqual(route.checked_reply(said, revision, item, outputs), f"PASSED on {revision}\n{ready}")
            # Only the probe's own pass line, closing the reply, decides after a preamble.
            for unclear in ("Example reply:\nPASSED: built and ready\nI still need to run the probe.",
                            "Example:\nPASSED", "Example:\nPASSED: built and ready"):
                self.assertEqual(route.checked_reply(unclear, revision, item, outputs), route.UNCLEAR_NOTE, unclear)
            # Exposure run 2, room 75a0fbf0 19:52:13 UTC: bold verdict, the pass line in a fence, then a plain handle.
            fenced = ("Let me check what was committed and run the check again:\n**PASSED**\n\n```\n" + ready
                      + "\n```\n\n@info8/df-plannerinfo8/df-planner")
            self.assertEqual(route.checked_reply(fenced, revision, item, outputs), f"PASSED on {revision}\n{ready}")
            blocked = "Looks fine:\nBLOCKED: missing RUN.md\n" + ready
            self.assertEqual(route.verdict(route.checked_reply(blocked, revision, item, outputs)), "BLOCKED")

    def test_stranded_planner_after_startup_pass_hands_off_the_final_item(self):
        # Exposure run 2, room 75a0fbf0 19:52:27 UTC: the startup item PASSED on the handed-off commit, the Planner
        # named no seat with its nudges spent, and the room ended "Job blocked" instead of moving to the final item.
        start = route.with_job_check("@Builder Start", self.job, IDS)
        ready = "PASSED: built and ready on PORT=8080, GET /health = 200"
        messages = self.job + [post("p", start), post("c", f"PASSED on {'a' * 40}\n{ready}")]
        adapter = route.RoutingOpencodeAdapter.__new__(route.RoutingOpencodeAdapter)
        adapter._seat, adapter._ids, adapter._calls = "planner", IDS, {}
        adapter._nudged = {"fixture": route.NUDGES}
        adapter.config = SimpleNamespace(fallback_send_agent_text=True)
        tools = SimpleNamespace(turn=SimpleNamespace(replied=False), send_message=AsyncMock(),
                                fetch_room_context=AsyncMock(return_value={"data": messages}))
        turn = SimpleNamespace(text_parts={"text": "Startup is verified; the remaining stages come next."},
                               pending_mentions=[], tools=tools, last_error_message=None)
        asyncio.run(adapter._deliver_fallback_text("fixture", turn))
        delivery = tools.send_message.await_args
        self.assertEqual(delivery.kwargs["mentions"], [{"id": "b"}])
        self.assertIn(route.FINAL, delivery.args[0])
        self.assertNotIn("remaining stages come next", delivery.args[0])

    def test_invented_final_pass_does_not_reach_planner_as_an_approval(self):
        start = route.with_job_check("@Builder Start", self.job, IDS)
        final = route.with_job_check("@Builder Finish", self.job + [post("p", start)], IDS)
        request = "a" * 40 + route.REVIEW + route._item(final)
        claimed = "PASSED\nclaimed stage: 1\nCheck exit: 0"
        with patch.dict(route.os.environ, DF_JOB=self.dispatch):
            text, to = self.checker_delivery(request, claimed)
        self.assertEqual(to, [{"id": "p"}])
        self.assertIsNone(route.verdict(text))
        self.assertEqual(route.closing_report(self.job + [post("p", final), post("c", text)], IDS),
                         (route.VERDICT_ASK, "c"))

    def test_verdict_requests_count_only_since_the_last_verdict(self):
        # Exposure run 5, room e91bcc42: asks at 02:52 and 03:10 UTC, four BLOCKED verdicts between them,
        # then one more unclear reply ended the job blocked with 2 h 20 min of the limit left.
        unclear = post("c", "Let me look at the kit first.")
        room = self.job + [post("p", "@[[b]] Final item: build it"), unclear, post("p", route.VERDICT_ASK),
                           post("c", "BLOCKED: independent check failed on " + "a" * 40), post("b", "Fixed, @[[c]]"),
                           unclear, post("p", route.VERDICT_ASK),
                           post("c", "BLOCKED: independent check failed on " + "b" * 40), post("b", "Fixed, @[[c]]"),
                           unclear]
        self.assertEqual(route.closing_report(room, IDS), (route.VERDICT_ASK, "c"))
        room += [post("p", route.VERDICT_ASK), unclear, post("p", route.VERDICT_ASK), unclear]
        self.assertEqual(route.closing_report(room, IDS)[0], route.NO_VERDICT)  # two asks in a row still end it

    def test_planner_reads_the_checker_view_before_counting_verdict_requests(self):
        # Exposure run 6, room de0dece5: BAND gives a key only the posts it sent or was named in. Asks at 07:56 and
        # 07:57 UTC, then BLOCKED verdicts to Builder the Planner never saw, and one unclear reply at 08:21 ended the job.
        unclear = post("c", "No explicit review verdict. Request a clear decision from Checker. @[[p]]Planner")
        room = self.job + [post("p", "@[[b]] Final item: build it"), unclear, post("p", route.VERDICT_ASK), unclear,
                           post("p", route.VERDICT_ASK), post("c", "@[[b]] BLOCKED: independent check failed on " + "a" * 40),
                           post("b", "Fixed, @[[c]]"), unclear]
        room = [dict(m, id=str(n), inserted_at=f"2026-12-16T08:{n:02d}:00Z") for n, m in enumerate(room)]
        planner_view = [m for m in room if m["sender_id"] in ("p", "person") or "[[p]]" in m["content"]]
        checker_view = [m for m in room if m["sender_id"] in ("c", "p") or "[[c]]" in m["content"]]
        self.assertEqual(route.closing_report(planner_view, IDS)[0], route.NO_VERDICT)  # the blind spot itself
        adapter = route.RoutingOpencodeAdapter.__new__(route.RoutingOpencodeAdapter)
        adapter._seat, adapter._peer_rest = "planner", object()
        tools = SimpleNamespace(fetch_room_context=AsyncMock(return_value={"data": planner_view}))
        peer = SimpleNamespace(fetch_room_context=AsyncMock(return_value={"data": checker_view}))
        with patch.object(route, "AgentTools", lambda room_id, rest: peer, create=True):
            ctx = asyncio.run(adapter._whole_room(tools, "fixture"))
        self.assertEqual([m["id"] for m in ctx["data"]], [m["id"] for m in room])
        self.assertEqual(route.closing_report(ctx["data"], IDS), (route.VERDICT_ASK, "c"))

    def test_final_blocked_heading_is_a_failure_verdict(self):
        # Exposure run 3, room 7f6b6c9e 01:07:55 UTC: the Checker opened with "**FINAL BLOCKED**" and the
        # gate's failing output. Read as no verdict twice, it ended the job blocked while the build was still failing.
        start = route.with_job_check("@Builder Start", self.job, IDS)
        final = route._item(route.with_job_check("@Builder Finish", self.job + [post("p", start)], IDS))
        said = ("**FINAL BLOCKED**: The implementation still fails with 2 remaining errors:\n\n```\n"
                "claimed stage: 1 on the shipped checks\nCheck exit: 1\n```")
        with patch.dict(route.os.environ, DF_JOB=self.dispatch):
            self.assertEqual(route.checked_reply(said, "a" * 40, final, {}), said)
        self.assertEqual(route.verdict(said), "BLOCKED")
        self.assertIsNone(route.verdict("FINAL PASSED? not yet"))  # shortcut: only BLOCKED takes the heading

    def test_staged_review_cannot_pass_after_losing_the_task(self):
        with patch.dict(route.os.environ, DF_JOB=self.dispatch):
            for request in ("timeout without assignment", "commit" + route.REVIEW + "Final item: missing reference"):
                text, to = self.checker_delivery(request, "PASSED\nclaimed stage: 1\nCheck exit: 0")
                self.assertEqual(to, [{"id": "p"}])
                self.assertIsNone(route.verdict(text))

    def test_checker_must_run_active_command_on_the_handed_off_commit(self):
        revision = "386cf057c28ae0c1a698be82ced50baaa7be23c5"
        start = route.with_job_check("@Builder Start", self.job, IDS)
        final = route.with_job_check("@Builder Finish", self.job + [post("p", start)], IDS)
        real = (self.root.parent / "r1163-review/final.txt").read_text().split("\n", 1)[1]
        claimed = "PASSED\nclaimed stage: 1\nCheck exit: 0"
        success = f"Checking revision: {revision}\nclaimed stage: 1\nCheck exit: 0"
        ready = "PASSED: built and ready on PORT=8080, GET /health = 200"
        integration = "sh check.sh 1"

        async def replay():
            adapter = route.RoutingOpencodeAdapter.__new__(route.RoutingOpencodeAdapter)
            adapter._seat, adapter._ids = "checker", IDS
            adapter.config = SimpleNamespace(fallback_send_agent_text=True, directory=str(self.root))
            adapter._abort_turn = AsyncMock()  # a failing run ends the turn; the delivered verdict is what is checked

            async def review(item, events, reply, sha=revision):
                request = sha + route.REVIEW + route._item(item)
                adapter._calls = {"room": (SimpleNamespace(sender_id="b", content=request),)}
                tools = SimpleNamespace(turn=SimpleNamespace(replied=False), send_message=AsyncMock(),
                                        send_event=AsyncMock())
                turn = SimpleNamespace(text_parts={"text": reply}, pending_mentions=[], tools=tools,
                                       last_error_message=None)
                room_state = SimpleNamespace(turn=turn, tools=tools)
                for i, (command, output) in enumerate(events):
                    state = SimpleNamespace(input={"command": command}, reported_output=output, status="completed")
                    await adapter._report_tool_result(room_state, "bash", state, str(i))
                self.assertEqual(tools.send_event.await_count, len(events))
                await adapter._deliver_fallback_text("room", turn)
                call = tools.send_message.await_args
                return call.args[0], call.kwargs["mentions"][0]["id"]

            head = ("git rev-parse HEAD", revision + "\n")
            # Same room as the next turn. The old success may not be reused.
            passed, to = await review(final, [head, (integration, success)], "PASSED")
            self.assertEqual(to, "p")
            self.assertIn(success, passed)
            # The gate's own revision line stands in for a separate Git read in the same turn.
            text, to = await review(final, [(integration, success)], "PASSED")
            self.assertEqual((route.verdict(text), to), ("PASSED", "p"))
            # Exposure run 27, stage 2: the Git read and the check in one call; the measured PASSED became "no verdict".
            text, to = await review(final, [(f"git rev-parse HEAD && {integration}", f"{revision}\n{success}")], "PASSED")
            self.assertEqual((route.verdict(text), to), ("PASSED", "p"))
            text, to = await review(final, [(integration, success)], "PASSED", "f" * 40)
            self.assertEqual((route.verdict(text), to), ("BLOCKED", "b"))
            for evidence in [[], [head, (self.probe, ready)], [(integration, "PASSED\nclaimed stage: 1\nCheck exit: 0")],
                             [head, (integration, success.replace(revision, "f" * 40))],
                             [head, (integration, success), (integration, "")]]:
                text, to = await review(final, evidence, claimed)
                self.assertEqual((route.verdict(text), to), (None, "p"))
            stale, to = await review(final, [head, (integration, success)], "PASSED", "f" * 40)
            self.assertEqual((route.verdict(stale), to), ("BLOCKED", "b"))
            self.assertIn("post the full current commit", stale)
            # Room 6734f4ef used a redundant cd and combined two read-only Git calls.
            prefix = f"cd {self.root} && "
            probe = (prefix + self.probe, f"Checking revision: {revision}\n{ready}")
            inspect = (prefix + "git status --short && git rev-parse HEAD", revision)
            text, to = await review(start, [probe, inspect], "PASSED", revision[:7])
            self.assertEqual((route.verdict(text), to), ("BLOCKED", "b"))
            self.assertIn("post the full current commit", text)
            text, to = await review(start, [probe, inspect], "PASSED")
            self.assertEqual((route.verdict(text), to), ("PASSED", "p"))
            for suspect in ["cd /another && ", prefix + "echo x && "]:
                text, to = await review(start, [head, (suspect + self.probe, probe[1])], "PASSED")
                self.assertEqual((route.verdict(text), to), (None, "p"))
            text, to = await review(start, [probe, (inspect[0], " M stage-1/app.py\n" + revision)], "PASSED")
            self.assertEqual((route.verdict(text), to), (None, "p"))
            # The shared revision guard may reject a dirty folder before either build starts.
            dirty = "BLOCKED: commit product changes\n?? stage-1/RUN.md\nCheck exit: 1"
            for assignment, cmd in [(start, self.probe), (final, integration)]:
                text, to = await review(assignment, [head, (cmd, dirty)], "PASSED")
                self.assertEqual((route.verdict(text), to), ("BLOCKED", "b"))
                self.assertIn(dirty, text)
                self.assertEqual(text.count(route.REFERENCE), 1)
            blocked, to = await review(final, [head, (integration, real)], claimed)
            self.assertEqual((route.verdict(blocked), to), ("BLOCKED", "b"))
            self.assertIn("expected 200, got 501", blocked)
            self.assertEqual(blocked.count(route.REFERENCE), 1)
            self.assertNotIn("Check exit: 0", blocked)
            # The same integration failure is out of scope at startup.
            text, to = await review(start, [head, (self.probe, f"Checking revision: {revision}\n" + ready), (integration, real)], "PASSED")
            self.assertEqual((route.verdict(text), to), ("PASSED", "p"))
            self.assertIn(ready, text)
            self.assertNotIn("501", text)
            text, to = await review(final, [head, (integration, success)], "BLOCKED missing documentation")
            self.assertEqual((route.verdict(text), to), ("BLOCKED", "b"))
            self.assertIn("missing documentation", text)
            text, to = await review(final, [head, (integration, success)], "Example:\nPASSED")
            self.assertEqual((route.verdict(text), to), (None, "p"))

        with patch.dict(route.os.environ, DF_JOB=self.dispatch):
            asyncio.run(replay())

    def test_reviewer_looping_on_denials_returns_the_measured_failure(self):
        # Room 218fa264: Checker measured 7 of 8, then probed denied commands until three timeouts.
        revision = "6a86fb1ee5611968d2b928bb976b97c1cbf599a4"
        start = route.with_job_check("@Builder Start", self.job, IDS)
        final = route.with_job_check("@Builder Finish", self.job + [post("p", start)], IDS)
        failed = f"Checking revision: {revision}\nclaimed stage: 1 (88% of its suites)\nCheck exit: 1"
        adapter = route.RoutingOpencodeAdapter.__new__(route.RoutingOpencodeAdapter)
        adapter._seat, adapter._ids = "checker", IDS
        adapter.config = SimpleNamespace(fallback_send_agent_text=True, directory=str(self.root))
        adapter._abort_turn = AsyncMock()
        adapter._calls = {"room": (SimpleNamespace(sender_id="b", content=revision + route.REVIEW + route._item(final)),)}
        tools = SimpleNamespace(turn=SimpleNamespace(replied=False), send_message=AsyncMock(), send_event=AsyncMock())
        turn = SimpleNamespace(text_parts={"text": "Let me look at the diff"}, pending_mentions=[], tools=tools,
                               last_error_message=None)
        room_state = SimpleNamespace(turn=turn, tools=tools)

        async def replay():
            ran = SimpleNamespace(input={"command": "sh check.sh 1"}, reported_output=failed, status="completed")
            await adapter._report_tool_result(room_state, "bash", ran, "0")
            for i in range(route.DENY_LIMIT):
                await adapter._report_tool_result(room_state, "bash", SimpleNamespace(
                    input={"command": "git diff HEAD~1"}, status="error", error="denied"), f"d{i}")
            self.assertEqual(adapter._abort_turn.await_args_list[0].args[1], "rerun")  # run 21: the failure alone ends it
            await adapter._deliver_fallback_text("room", turn)

        with patch.dict(route.os.environ, DF_JOB=self.dispatch):
            asyncio.run(replay())
        sent = tools.send_message.await_args
        self.assertEqual(sent.kwargs["mentions"], [{"id": "b"}])
        self.assertEqual(route.verdict(sent.args[0]), "BLOCKED")
        self.assertIn("Check exit: 1", sent.args[0])

    def test_reviewer_rerunning_the_check_returns_the_measured_failure(self):
        # Exposure run 8 (8c6426f7): Checker ran `sh check.sh 1` 12+ times per turn on the same failing
        # revision, never replied, and three timeouts ended the job. The repeat stops the turn instead.
        revision = "1b972c9c919effb10d8d8f29e19c4252c08ce5be"
        start = route.with_job_check("@Builder Start", self.job, IDS)
        final = route.with_job_check("@Builder Finish", self.job + [post("p", start)], IDS)
        failed = f"Checking revision: {revision}\nhighest contiguous stage: 0\nCheck exit: 1"
        adapter = route.RoutingOpencodeAdapter.__new__(route.RoutingOpencodeAdapter)
        adapter._seat, adapter._ids = "checker", IDS
        adapter.config = SimpleNamespace(fallback_send_agent_text=True, directory=str(self.root))
        adapter._abort_turn = AsyncMock()
        adapter._calls = {"room": (SimpleNamespace(sender_id="b", content=revision + route.REVIEW + route._item(final)),)}
        tools = SimpleNamespace(turn=SimpleNamespace(replied=False), send_message=AsyncMock(), send_event=AsyncMock())
        turn = SimpleNamespace(text_parts={}, pending_mentions=[], tools=tools, last_error_message=None)
        room_state = SimpleNamespace(turn=turn, tools=tools)

        async def replay():
            green = SimpleNamespace(input={"command": "sh check.sh 1"}, reported_output=failed[:-1] + "0", status="completed")
            for i in range(route.RERUN_LIMIT):  # a green check is never cut short: the reviewer writes its own PASSED
                await adapter._report_tool_result(room_state, "bash", green, f"g{i}")
            ran = SimpleNamespace(input={"command": "sh check.sh 1"}, reported_output=failed, status="completed")
            for i in range(route.RERUN_LIMIT - 1):
                await adapter._report_tool_result(room_state, "bash", ran, f"r{i}")
            adapter._abort_turn.assert_not_awaited()
            await adapter._report_tool_result(room_state, "bash", ran, "last")
            adapter._abort_turn.assert_awaited_once()
            await adapter._deliver_fallback_text("room", turn)

        with patch.dict(route.os.environ, DF_JOB=self.dispatch):
            with patch.object(route.OpencodeAdapter, "_report_tool_result", new_callable=AsyncMock):
                asyncio.run(replay())
        sent = tools.send_message.await_args
        self.assertEqual(sent.kwargs["mentions"], [{"id": "b"}])
        self.assertEqual(route.verdict(sent.args[0]), "BLOCKED")
        self.assertIn("Check exit: 1", sent.args[0])

    def test_one_measured_failure_is_the_verdict(self):
        # Exposure run 21, stage 2: the check took 8 min, so three failing runs never fit a 20 min Checker turn;
        # three timeouts in a row ended the job unverified. A rerun on the same HEAD can only pass by luck.
        revision = "1b972c9c919effb10d8d8f29e19c4252c08ce5be"
        start = route.with_job_check("@Builder Start", self.job, IDS)
        final = route.with_job_check("@Builder Finish", self.job + [post("p", start)], IDS)
        failed = f"Checking revision: {revision}\nQUARTER 1 BROKEN: too slow\nCheck exit: 1"
        adapter = route.RoutingOpencodeAdapter.__new__(route.RoutingOpencodeAdapter)
        adapter._seat, adapter._ids = "checker", IDS
        adapter.config = SimpleNamespace(fallback_send_agent_text=True, directory=str(self.root))
        adapter._abort_turn = AsyncMock()
        tools = SimpleNamespace(turn=SimpleNamespace(replied=False), send_message=AsyncMock(), send_event=AsyncMock())
        turn = SimpleNamespace(text_parts={}, pending_mentions=[], tools=tools, last_error_message=None)
        ran = SimpleNamespace(input={"command": "sh check.sh 1"}, reported_output=failed, status="completed")
        with patch.dict(route.os.environ, DF_JOB=self.dispatch):
            with patch.object(route.OpencodeAdapter, "_report_tool_result", new_callable=AsyncMock):
                asyncio.run(adapter._report_tool_result(SimpleNamespace(turn=turn, tools=tools), "bash", ran, "0"))
        adapter._abort_turn.assert_awaited_once()

    def test_model_api_error_replays_the_turn_instead_of_posting(self):
        # Exposure run 26: the seat model answered APIError three times in 2 min; each empty Checker turn posted
        # "No explicit review verdict" and two asks ended the job. An outage is not a verdict: wait and replay.
        adapter = route.RoutingOpencodeAdapter.__new__(route.RoutingOpencodeAdapter)
        adapter._seat, adapter._ids = "checker", IDS
        adapter.config = SimpleNamespace(fallback_send_agent_text=True, directory=str(self.root))
        adapter.on_message = AsyncMock()
        msg = SimpleNamespace(sender_id="b", content="review")
        tools = SimpleNamespace(turn=SimpleNamespace(replied=False), send_message=AsyncMock(), send_event=AsyncMock(),
                                send_failure=AsyncMock())
        adapter._calls = {"room": (msg, tools, (), {})}
        turn = SimpleNamespace(text_parts={}, pending_mentions=[], tools=tools, last_error_message="APIError")

        async def replay():
            await adapter._deliver_fallback_text("room", turn)
            await adapter._api_retry_task

        with patch.dict(route.os.environ, DF_JOB=self.dispatch), patch.object(route, "API_WAIT", 0):
            asyncio.run(replay())
        tools.send_message.assert_not_awaited()
        tools.send_failure.assert_not_awaited()
        adapter.on_message.assert_awaited_once_with(msg, tools, room_id="room")

    def test_dirty_checkout_goes_back_to_builder_without_a_git_read(self):
        # Exposure run 9 (1ce7b13d): Builder timed out with an uncommitted edit. The gate blocked before printing a
        # revision and Checker never ran git rev-parse HEAD, so three reviews read as "no verdict" and ended the job.
        start = route.with_job_check("@Builder Start", self.job, IDS)
        final = route._item(route.with_job_check("@Builder Finish", self.job + [post("p", start)], IDS))
        dirty = "BLOCKED: commit product changes and keep generated files outside the stage folders\n M stage-1/app.py\nCheck exit: 1"
        with patch.dict(route.os.environ, DF_JOB=self.dispatch):
            reply = route.checked_reply("", "a" * 40 + route.REVIEW + final, final, {"sh check.sh 1": dirty})
            self.assertEqual(reply, dirty)
            # no command behind it: still unclear
            self.assertEqual(route.checked_reply("", "a" * 40, final, {}), route.UNCLEAR_NOTE)

    def test_rework_does_not_widen_other_reviews(self):
        for request, reply, who in [("Review it", "BLOCKED missing file", "b"),
                                     ("Review it", "PASSED: built and ready", "p")]:
            self.assertEqual(self.checker_delivery(request, reply), (reply, [{"id": who}]))

    def test_toy_checker_receives_complete_task_even_on_timeout(self):
        spec = (self.root.parent / "r1155-toy-job.txt").read_text().strip()
        job = [post("person", spec + "\nStartup check: `sh offline.sh . 20 --ready 8080 /health`")]
        item = route.with_job_check("@Builder Implement everything", job)
        adapter = route.RoutingOpencodeAdapter.__new__(route.RoutingOpencodeAdapter)
        adapter._seat, adapter._ids, adapter._calls = "builder", IDS, {}
        adapter.config = SimpleNamespace(fallback_send_agent_text=True, directory=str(self.root))
        tools = SimpleNamespace(turn=SimpleNamespace(replied=False), send_message=AsyncMock(),
                                fetch_room_context=AsyncMock(return_value={"data": [post("p", item)]}))
        turn = SimpleNamespace(text_parts={"text": "Committed. @Checker"}, pending_mentions=[],
                               tools=tools, last_error_message=None)
        asyncio.run(adapter._deliver_fallback_text("toy", turn))
        with patch.object(route.OpencodeAdapter, "_report_timeout", new_callable=AsyncMock):
            asyncio.run(adapter._report_timeout("toy", turn))
        self.assertEqual(tools.send_message.await_count, 2)
        for call in tools.send_message.await_args_list:
            self.assertEqual(call.kwargs["mentions"], [{"id": "c"}])
            self.assertIn(spec.removeprefix("@Planner "), call.args[0])
            self.assertIn("Startup only:", call.args[0])

    def test_repeated_denials_end_the_build_turn_and_go_to_review(self):
        # Room 2a11cfc2: Builder retried a denied parent-directory git status 37 times until cutoff.
        spec = (self.root.parent / "r1155-toy-job.txt").read_text().strip()
        job = [post("person", spec + "\nStartup check: `sh offline.sh . 20 --ready 8080 /health`")]
        item = route.with_job_check("@Builder Implement everything", job)
        adapter = route.RoutingOpencodeAdapter.__new__(route.RoutingOpencodeAdapter)
        adapter._seat, adapter._ids, adapter._calls = "builder", IDS, {}
        adapter.config = SimpleNamespace(fallback_send_agent_text=True, directory=str(self.root))
        adapter._abort_turn = AsyncMock()
        tools = SimpleNamespace(turn=SimpleNamespace(replied=False), send_message=AsyncMock(), send_event=AsyncMock(),
                                fetch_room_context=AsyncMock(return_value={"data": [post("p", item)]}))
        turn = SimpleNamespace(text_parts={"text": "Let me check the parent repo"}, pending_mentions=[],
                               tools=tools, last_error_message=None)
        room_state = SimpleNamespace(turn=turn, tools=tools)
        ok = SimpleNamespace(input={"command": "git status --short"}, reported_output="", status="completed")
        denied = SimpleNamespace(input={"command": "git -C .. status"}, status="error", error="denied")

        async def replay():
            await adapter._report_tool_result(room_state, "bash", ok, "0")
            for i in range(route.DENY_LIMIT - 1):
                await adapter._report_tool_result(room_state, "bash", denied, f"d{i}")
            # Stray denials spread over a long working turn are not a loop: only a run of them ends it.
            await adapter._report_tool_result(room_state, "bash", ok, "1")
            for i in range(route.DENY_LIMIT - 1):
                await adapter._report_tool_result(room_state, "bash", denied, f"m{i}")
            adapter._abort_turn.assert_not_awaited()
            for i in range(3):
                await adapter._report_tool_result(room_state, "bash", denied, f"e{i}")
            adapter._abort_turn.assert_awaited_once()
            await adapter._deliver_fallback_text("toy", turn)

        with patch.dict(route.os.environ, DF_JOB=job[0]["content"]):
            asyncio.run(replay())
        call = tools.send_message.await_args
        self.assertEqual(call.kwargs["mentions"], [{"id": "c"}])
        self.assertTrue(call.args[0].startswith(route.DENIED_NOTE))
        self.assertIn(spec.removeprefix("@Planner "), call.args[0])
        self.assertNotIn("parent repo", call.args[0])
        # Room 553573ac: without the revision Checker could only answer "post the full current commit".
        head = route.subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.root, capture_output=True, text=True).stdout.strip()
        self.assertIn(f"Current commit: {head}", call.args[0].partition(route.REVIEW)[0])
        # Room 6ca933bc: an ordinary handoff with a short or missing revision used up both verdict requests.
        for reply, count in [("Committed f9ae930. @Checker", 1), (f"Committed {head}. @Checker", 1)]:
            tools.send_message.reset_mock()
            turn = SimpleNamespace(text_parts={"text": reply}, pending_mentions=[], tools=tools, last_error_message=None)
            with patch.dict(route.os.environ, DF_JOB=job[0]["content"]):
                asyncio.run(adapter._deliver_fallback_text("toy", turn))
            sent = tools.send_message.await_args
            self.assertEqual(sent.kwargs["mentions"], [{"id": "c"}])
            self.assertEqual(sent.args[0].partition(route.REVIEW)[0].count(head), count)


if __name__ == "__main__":
    unittest.main(verbosity=2)
