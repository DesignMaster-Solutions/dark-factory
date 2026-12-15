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


if __name__ == "__main__":
    unittest.main(verbosity=2)
