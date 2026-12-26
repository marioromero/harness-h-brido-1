"""Regression: exhaustion must end in a durable directed BLOCK, not a local loop."""
import unittest
from unittest.mock import patch
from harness import handoff, delivery, proof, publication, ci
from harness.common import Block

PID="F-001"
BASE="a"*40
HEAD="b"*40
STATE={"status":"ACTIVE","active_packet":PID,"issue":14,"last_consumed":None}
TASK={"id":17,"body":handoff.dispatch_header(PID,BASE)}


class ExhaustedRelay(unittest.TestCase):
    def setUp(self):
        self.root=object()
        self.comments=[TASK.copy()]
        self.budget={"group":PID,"epoch":0,"failures":["one","two","three"]}
        patches=[
            patch.object(handoff,"development_root"),
            patch.object(handoff,"live_comments",return_value=(STATE,self.comments)),
            patch.object(handoff,"read",return_value=STATE),
            patch.object(handoff,"head",return_value=HEAD),
            patch.object(handoff,"validate_lineage"),
            patch.object(handoff,"profile",return_value={"branch":"main","repository":"owner/repo","schema":1}),
            patch.object(publication,"ancestor",return_value=True),
            patch.object(publication,"origin_check"),
            patch.object(publication,"current_branch",return_value="hh/f-001"),
            patch.object(publication,"branch_name",return_value="hh/f-001"),
            patch.object(proof,"restore_correction_budget",side_effect=lambda *a:self.budget),
            patch.object(proof,"correction_snapshot",side_effect=lambda *a:self.budget),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def api(self,*args):
        self.assertIn("POST",args)
        row={"id":18,"body":args[-1][5:]}
        self.comments.append(row)
        return row

    def test_dirty_recover_posts_and_next_ok_is_idempotent(self):
        with patch.object(handoff,"gh_json",side_effect=self.api) as api, \
             patch.object(publication,"recover",side_effect=AssertionError("must not inspect dirty candidate")), \
             patch.object(publication,"publish",side_effect=AssertionError("must not publish")):
            first=handoff.recover_for_oc(self.root,PID)
            self.assertEqual(first["status"],"BLOCK_POSTED")
            self.assertEqual(first["next_actor"],"ARCH")
            self.assertEqual(handoff.latest_record(self.comments)["kind"],"BLOCK")
            self.assertIn('HH1-BUDGET {"group":"F-001","epoch":0,"failures":["one","two","three"]}',self.comments[-1]["body"])
            second=handoff.live(self.root,"OC",True)
            self.assertEqual(second["status"],"BLOCK_ALREADY_POSTED")
            self.assertEqual(delivery.deliver(self.root,PID,None)["status"],"BLOCK_ALREADY_POSTED")
            self.assertEqual(api.call_count,1)

    def test_failed_relay_retries_without_product_work(self):
        with patch.object(handoff,"gh_json",side_effect=Block("network unavailable")), \
             patch.object(publication,"recover",side_effect=AssertionError):
            with self.assertRaisesRegex(Block,"network unavailable"):
                handoff.recover_for_oc(self.root,PID)
        self.assertEqual(len(self.comments),1)
        with patch.object(handoff,"gh_json",side_effect=self.api):
            self.assertEqual(handoff.live(self.root,"OC",True)["status"],"BLOCK_POSTED")

    def test_third_ci_failure_posts_before_return(self):
        self.budget["failures"].pop()
        candidate={"head":HEAD,"branch":"hh/f-001","ci_event":"pull_request"}
        def third(*args):
            self.budget["failures"].append("third-ci")
            return 3
        with patch.object(delivery,"profile",return_value={"schema":1}), \
             patch.object(publication,"publish",return_value=candidate), \
             patch.object(ci,"wait",return_value={"status":"FAILURE","workflows":[{"product_gate_failed":True}]}), \
             patch.object(proof,"record_failure",side_effect=third), \
             patch.object(handoff,"gh_json",side_effect=self.api):
            reply=delivery.deliver(self.root,PID,None)
        self.assertEqual(reply["status"],"BLOCK_POSTED")
        self.assertIn(HEAD,self.comments[-1]["body"])

    def test_stale_base_and_arch_read_do_not_post(self):
        with patch.object(publication,"ancestor",return_value=False), \
             patch.object(handoff,"gh_json",side_effect=AssertionError("no writes")):
            self.assertIsNone(handoff.relay_exhaustion(self.root,PID,STATE,self.comments))
            self.assertEqual(handoff.live(self.root,"ARCH")["status"],"NO_PENDING_HANDOFF")

    def test_total_epoch_cap_posts_even_with_resolved_keys(self):
        self.budget["failures"]=[str(n) for n in range(9)]
        self.budget["resolved"]={str(n):{"actor":"ARCH"} for n in range(8)}
        with patch.object(handoff,"gh_json",side_effect=self.api), \
             patch.object(publication,"recover",side_effect=AssertionError):
            result=handoff.recover_for_oc(self.root,PID)
        self.assertEqual(result["status"],"BLOCK_POSTED")
        self.assertIn("1/3 active, 9/9 total",self.comments[-1]["body"])

    def test_two_failures_continue(self):
        self.budget["failures"].pop()
        with patch.object(handoff,"gh_json",side_effect=AssertionError("no writes")), \
             patch.object(publication,"recover",return_value={"status":"RESUME_WORKTREE"}):
            self.assertEqual(handoff.recover_for_oc(self.root,PID)["status"],"RESUME_WORKTREE")
