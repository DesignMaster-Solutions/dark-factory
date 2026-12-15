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


if __name__ == "__main__":
    unittest.main(verbosity=2)
