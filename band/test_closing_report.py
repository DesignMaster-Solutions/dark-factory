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
