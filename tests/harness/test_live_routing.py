"""Regression: the live directed relay wins over a stale committed actor."""
import unittest
from harness import handoff
from harness.common import Block

BASE = "a" * 40
PID = "F-003-C12"
TASK = f"HH1|i=001|src=ARCH|dst=OC|kind=TASK|re=-|id={PID}|base={BASE}|ref=.harness/packets/{PID}.json"

def rows(kind):
    head = "|head=" + "b" * 40 if kind == "RESULT" else ""
    reply = f"HH1|i=002|src=OC|dst=ARCH|kind={kind}|re=001|id={PID}|base={BASE}{head}|ref=.harness/packets/{PID}.json"
    return [{"id": 1, "body": TASK}, {"id": 2, "body": reply}, {"id": 3, "body": "ARCH note, not a relay"}]

class LiveRoutingTests(unittest.TestCase):
    def test_newer_directed_result_or_block_wins(self):
        for kind in ("RESULT", "BLOCK"):
            with self.subTest(kind=kind):
                result = handoff.pending(rows(kind), "ARCH", PID, BASE, "001")
                self.assertEqual(result["status"], "PENDING")
                self.assertEqual(result["message"]["i"], "002")
                self.assertEqual(handoff.pending(rows(kind), "OC", PID, BASE, "001")["next_actor"], "ARCH")
                self.assertEqual(handoff.pending(rows(kind), "ARCH", PID, BASE, "002")["status"], "NO_PENDING_HANDOFF")

    def test_incomplete_issue_is_not_waiting(self):
        for comments in ([], rows("RESULT")[:1]):
            with self.assertRaises(Block):
                handoff.pending(comments, "ARCH", PID, BASE, "002")

    def test_wrong_active_packet_requires_reconciliation(self):
        with self.assertRaises(Block):
            handoff.pending(rows("RESULT"), "ARCH", "F-003-C13", BASE, "001")
