import json
import unittest
from unittest.mock import patch
from harness import operations as o
from harness.common import Block

BASE, TARGET = "a"*40, "b"*40
Q = dict(schema=1, base=BASE, target_branch="trial/agenda", target_sha=TARGET,
         kind="PREVIEW", port=8126, path="/preview")
P = dict(schema=2, repository="example/product", branch="main",
         actors={"ARCH": ["arch"], "OC": ["oc"]})
READY = dict(status="READY", next_actor="ARCH", active_packet=None, issue=None)


class OperationsTests(unittest.TestCase):
    def test_schema(self):
        self.assertEqual(o.task(json.dumps(Q)), Q)
        for change in ({"kind": "SHELL"}, {"command": "anything"}, {"port": 80},
                       {"target_branch": "../main"}, {"target_sha": "HEAD"},
                       {"path": "/../private"}, {"schema": True}):
            with self.subTest(change=change), self.assertRaises(Block):
                o.task(json.dumps(dict(Q, **change)))

    def test_no_active_override(self):
        with patch.object(o, "profile", return_value=P), patch.object(
                o, "read", return_value=dict(READY, status="ACTIVE")), patch.object(o, "gh_json") as gh:
            self.assertEqual(o.inspect(None)[0]["status"], "NO_PENDING_OPERATION")
            gh.assert_not_called()

    def test_claim_replied_and_invalid(self):
        issue = dict(number=7, title=o.PREFIX+"preview", body=json.dumps(Q), user={"login": "arch"})
        with patch.object(o, "profile", return_value=P), patch.object(o, "read", return_value=READY), \
             patch.object(o, "check_origin"), patch.object(o, "changed_names", return_value=[]), \
             patch.object(o, "head", return_value=BASE), patch.object(o, "paged") as pages, \
             patch.object(o, "gh_json") as gh:
            pages.side_effect = [[issue], []]
            gh.side_effect = [{"object": {"sha": BASE}}, {"object": {"sha": TARGET}}]
            self.assertEqual(o.inspect(None)[0]["status"], "OPERATION_PENDING")
            reply = dict(id=17, body=o.REPLY+"RESULT "+TARGET+"\n\nObserved at target", user={"login": "oc"})
            pages.side_effect = [[issue], [reply]]
            self.assertEqual(o.inspect(None)[0]["status"], "OPERATION_REPLIED")
            for invalid in (None, 0, -8, True, "17"):
                pages.side_effect = [[issue], [dict(reply, id=invalid)]]
                with self.subTest(invalid=invalid), self.assertRaisesRegex(Block, "comment ID"):
                    o.inspect(None)
            pages.side_effect = [[issue], [dict(reply, body=o.REPLY+"BLOCK "+TARGET+"\n ")]]
            with self.assertRaisesRegex(Block, "invalid operation reply"):
                o.inspect(None)
            pages.side_effect = [[dict(issue, user={"login": "other"})]]
            with self.assertRaises(Block):
                o.inspect(None)
            pages.side_effect = [[issue, issue]]
            with self.assertRaises(Block):
                o.inspect(None)
            pages.side_effect = [[issue], []]
            gh.side_effect = [{"object": {"sha": TARGET}}]
            with self.assertRaises(Block):
                o.inspect(None)
