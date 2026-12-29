"""Regression: the live directed relay wins over a stale committed actor."""
import unittest
from unittest.mock import patch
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


class LiveSnapshot(unittest.TestCase):
    """Comments and metadata from synthetic issue reads. No remote writes."""
    def setUp(self):
        self.state = dict(status="ACTIVE", issue=8, active_packet=PID, last_consumed="002")
        self.issue = dict(number=8, state="open", title="[HH1] work", comments=102, updated_at="before")
        self.final = self.issue.copy()
        self.profile = dict(schema=2, repository="example/repo", actors={"ARCH":["planner"], "OC":["worker"]})
        self.comments = [dict(id=i, body="ordinary comment") for i in range(1,103)]
        self.comments[0].update(body=TASK, user=dict(login="Planner"))
        self.comments[99].update(body=rows("BLOCK")[1]["body"], user=dict(login="worker"))
        self.comments[100].update(body=self.comments[99]["body"], user=dict(login="worker"))
        self.comments[101].update(body=handoff.dispatch_header("F-004", "c"*40,
            handoff.parse(self.comments[99]["body"])), user=dict(login="planner"))
        self.enterContext(patch.object(handoff, "profile", return_value=self.profile))
        self.enterContext(patch.object(handoff, "read", return_value=self.state))
        self.enterContext(patch.object(handoff, "git", return_value=b""))
        self.api = self.enterContext(patch.object(handoff, "gh_json", side_effect=self.request))
        self.metadata = 0

    def request(self, verb, url):
        self.assertEqual(verb, "api")
        if "comments?" in url:
            return self.comments[:100] if url.endswith("page=1") else self.comments[100:]
        self.metadata += 1
        return self.issue if self.metadata % 2 else self.final

    def test_second_page_duplicate_and_newer_task(self):
        route = handoff.recover_for_oc(None, PID)
        self.assertEqual((route["packet"],route["latest"], route["comment_id"]), ("F-004","003",102))
        self.assertEqual(route["next_step"], "SYNC_THEN_CLAIM")
        self.assertEqual(sum("comments?" in c.args[1] for c in self.api.call_args_list), 2)
        with patch.object(handoff, "git", return_value=b" M file"):
            self.assertEqual(handoff.recover_for_oc(None, PID)["next_step"], "PRESERVE_WORK_AND_RECONCILE")

    def test_unexpected_author_on_second_page(self):
        self.comments[-1]["user"]["login"] = "viewer"
        with self.assertRaisesRegex(Block, "unexpected HH1 author"):
            handoff.recover_for_oc(None, PID)

    def test_live_correction_outranks_previous_local_reply(self):
        self.comments = [dict(id=i, body="ordinary comment") for i in range(1,43)]
        previous = None
        for number in range(1,64,2):
            packet = f"F-{number:03}"
            task = handoff.dispatch_header(packet, BASE, previous)
            self.comments.append(dict(id=number+42, body=task, user=dict(login="planner")))
            if number in (61,63):
                old = f"F-{number-2:03}"
                self.state.update(last_consumed=f"{number-1:03}", active_packet=old)
                self.issue.update(comments=len(self.comments))
                self.final = self.issue.copy()
                state, comments = handoff.live_comments(None)
                self.assertEqual(handoff.latest_record(comments[:100])["i"], "058")
                pending = handoff.pending(comments, "OC", packet, BASE, state["last_consumed"])
                self.assertEqual(pending["message"]["i"], f"{number:03}")
                route = handoff.recover_for_oc(None, old)
                self.assertEqual((route["latest"],route["packet"]), (f"{number:03}",packet))
            result = handoff.header(handoff.parse(task), "RESULT", "d"*40)
            self.comments.append(dict(id=number+43, body=result, user=dict(login="worker")))
            previous = handoff.parse(result)

    def test_non_positive_comment_never_proves_a_handoff(self):
        for identity in (0, -2, True, "11"):
            self.comments[-1]["id"] = identity
            with self.subTest(identity=identity), self.assertRaisesRegex(Block, "incomplete or changing"):
                handoff.recover_for_oc(None, PID)

    def test_changed_or_closed_while_reading(self):
        for update in (dict(state="closed"), dict(comments=103), dict(updated_at="after"), dict(number=9)):
            with self.subTest(update=update), self.assertRaises(Block):
                self.metadata = 0
                self.final = dict(self.issue, **update)
                handoff.recover_for_oc(None, PID)

    def test_conflicting_duplicate_cannot_hide_budget(self):
        self.comments[100]["body"] += '\nHH1-BUDGET {"group":"F-003","epoch":0,"failures":["new"]}'
        with self.assertRaisesRegex(Block, "conflicting"):
            handoff.recover_for_oc(None, PID)

    def test_close_is_terminal_even_if_followed_by_a_correction(self):
        close = TASK.replace("i=001", "i=003").replace("kind=TASK|re=-", "kind=CLOSE|re=002")
        self.comments[100].update(body=close, user=dict(login="planner"))
        self.comments[-1]["body"] = self.comments[-1]["body"].replace("i=003", "i=004").replace("re=002", "re=003")
        action = handoff.recover_for_oc(None, PID)
        self.assertEqual((action["next_actor"],action["next_step"]), ("ARCH","RECONCILE_CLOSURE_AND_ACTIVE_STATE"))
