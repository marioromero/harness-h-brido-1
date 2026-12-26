"""Offline HH-OPS checks with a simulated issue, references and comment history."""
import datetime as dt
import json
import subprocess
import unittest
from unittest.mock import patch

import test_operations as fixtures
from harness import common, operations as ops
from harness.common import Block


class PreviewRevision(unittest.TestCase):
    def setUp(self):
        self.q = dict(fixtures.Q, target_branch="main", target_sha=fixtures.BASE)
        self.now = dt.datetime.now(dt.timezone.utc)
        self.receipt = dict(target_sha=fixtures.BASE, listener="instance-15", http_status=200,
                            url="http://127.0.0.1:8126/preview", observed_at=self.time(-90),
                            assets={"app.js": "a"*64}, inputs={"build": "b"*64},
                            rendered_sha256="c"*64, evidence="probe-1")
        self.live = dict(self.receipt, observed_at=self.time(-2), evidence="probe-2")
        self.issue = dict(number=8, user={"login": "arch"}, title="[HH-OPS] preview",
                          body=json.dumps(self.q), state="closed", state_reason="completed",
                          created_at=self.time(-120), closed_at=self.time(-30))
        self.summary = ops.PREVIEW + json.dumps(self.receipt)
        self.result = dict(id=26, user={"login": "oc"}, created_at=self.time(-60),
                           body=ops.REPLY + "RESULT " + fixtures.BASE + "\n\n" + self.summary)
        self.comments = [self.result]
        self.open_issues = []
        self.posts = []
        self.lost = False
        for module, name, value in [(ops, "profile", fixtures.P), (ops, "read", fixtures.READY),
                                    (ops, "changed_names", []), (ops, "check_origin", None),
                                    (ops, "head", fixtures.BASE), (common, "development_root", None)]:
            self.enterContext(patch.object(module, name, return_value=value))
        self.api = self.enterContext(patch.object(ops, "gh_json", side_effect=self.request))

    def time(self, seconds):
        return (self.now + dt.timedelta(seconds=seconds)).isoformat()

    def request(self, *args):
        if args[1] == "--method":
            self.assertEqual(args[2:5], ("POST", "repos/example/product/issues/8/comments", "-f"))
            self.posts.append(args[-1][5:])
            result = dict(self.result, body=self.posts[-1])
            self.comments.append(result)
            if self.lost:
                raise subprocess.TimeoutExpired(["gh"], 30)
            return result
        return {"repos/example/product/issues?state=open&per_page=100&page=1": self.open_issues,
                "repos/example/product/git/ref/heads/main": {"object": {"sha": fixtures.BASE}},
                "repos/example/product/issues/8": self.issue,
                "repos/example/product/issues/8/comments?per_page=100&page=1": self.comments}[args[1]]

    def reuse(self):
        return ops.reuse_preview(None, 8, self.q, self.live)

    def pending(self):
        self.open_issues = [dict(self.issue, state="open", closed_at=None)]
        self.comments.clear()

    def test_same_ref_read_once_no_write_and_exact_duplicate_ignored(self):
        self.comments.append(dict(self.result, id=27))
        self.assertEqual(self.reuse()["comment_id"], 26)
        self.assertEqual(self.api.call_count, 4)  # open issues, main, closed issue, comments
        self.assertEqual(self.posts, [])

    def test_replayed_receipt_or_observation_before_closure(self):
        for live in [self.receipt, dict(self.live, evidence=" probe-1 "),
                     dict(self.live, observed_at=self.time(-90)), dict(self.live, observed_at=self.time(-32))]:
            with self.subTest(live=live), patch.object(self, "live", live), self.assertRaises(Block):
                self.reuse()

    def test_wrong_base_cancelled_issue_historical_or_edited_reply(self):
        for row, change in [(self.issue, {"body": json.dumps(dict(self.q, base="d"*40))}),
                            (self.issue, {"state_reason": "not_planned"}),
                            (self.issue, {"created_at": self.time(-70)}),
                            (self.issue, {"user": {"login": "oc"}}),
                            (self.result, {"created_at": self.time(-20)}),
                            (self.result, {"updated_at": self.time(-10)}),
                            (self.result, {"created_at": self.time(-91)}),
                            (self.result, {"user": {"login": "arch"}})]:
            with self.subTest(change=change), patch.dict(row, change), self.assertRaises(Block):
                self.reuse()
        self.assertFalse(self.posts)

    def test_bad_live_observation_stops_before_remote_reads(self):
        for change in [dict(http_status=200.0), dict(observed_at=None), dict(observed_at=self.time(15)),
                       dict(observed_at="2026-01-01T10:35:00"), dict(observed_at=self.time(-601)),
                       dict(evidence="TOKEN=sample"), dict(url="https://unapproved.invalid/preview"),
                       dict(extra="unverified"), dict(assets={})]:
            with self.subTest(change=change), patch.dict(self.live, change), self.assertRaises(Block):
                self.reuse()
        self.api.assert_not_called()

    def test_no_reuse_outside_ready_or_with_dirty_checkout(self):
        for state in [dict(status="ACTIVE"), dict(next_actor="OC"), dict(active_packet="F-001"),
                      dict(issue=7)]:
            with patch.dict(fixtures.READY, state), self.assertRaises(Block):
                self.reuse()
        with patch.object(ops, "changed_names", return_value=["pending.txt"]), self.assertRaises(Block):
            self.reuse()
        self.api.assert_not_called()

    def test_conflicting_reply_or_nested_header_is_not_a_result(self):
        block = ops.REPLY + "BLOCK " + fixtures.BASE
        for comments in [[self.result, dict(self.result, id=27, body=block)],
                         [dict(self.result, body=self.result["body"] + "\n" + block)]]:
            with patch.object(self, "comments", comments), self.assertRaises(Block):
                self.reuse()

    def test_ambiguous_json_and_invalid_structured_reply_never_post(self):
        with self.assertRaises(Block):
            ops.task('{"port":8127,' + self.issue["body"][1:])
        self.pending()
        for summary in [self.summary + "\n" + self.summary, ops.PREVIEW + "invalid",
                        self.summary.replace('"app.js":', '"app.js":"stale","app.js":'),
                        ops.PREVIEW + json.dumps(dict(self.receipt, observed_at=self.time(-602))),
                        ops.PREVIEW + json.dumps(dict(self.receipt, target_sha="e"*40))]:
            with self.subTest(summary=summary), self.assertRaises(Block):
                ops.reply(None, 8, "RESULT", summary)
        with self.assertRaises(Block):
            ops.reply(None, 8, "BLOCK", self.summary)
        self.assertFalse(self.posts)

    def test_lost_response_then_retry_only_one_post_and_no_false_success(self):
        self.pending()
        self.lost = True
        for _ in range(2):
            self.assertEqual(ops.reply(None, 8, "RESULT", self.summary)["comment_id"], 26)
        for kind, summary in [("BLOCK", "unavailable"), ("RESULT", "different result")]:
            with self.assertRaises(Block):
                ops.reply(None, 8, kind, summary)
        self.assertEqual(self.posts, [self.result["body"]])

    def test_lost_response_without_exact_readback_remains_blocked(self):
        self.pending()
        self.lost = True
        with patch.object(ops, "paged", side_effect=[self.open_issues, [], []]):
            with self.assertRaisesRegex(Block, "unconfirmed"):
                ops.reply(None, 8, "RESULT", self.summary)
        self.assertEqual(len(self.posts), 1)

    def test_legacy_summary_remains_valid_but_cannot_substitute_for_receipt(self):
        self.pending()
        self.assertEqual(ops.reply(None, 8, "RESULT", "local evidence")["status"], "OPERATION_POSTED")
        self.assertEqual(ops.inspect(None)[0]["kind"], "RESULT")
        self.open_issues.clear()
        with self.assertRaises(Block):
            self.reuse()
        self.assertEqual(len(self.posts), 1)
