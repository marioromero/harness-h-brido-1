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
             patch.object(ci,"wait",return_value=dict(status="FAILURE",sha=HEAD,branch=candidate["branch"],
                event=candidate["ci_event"],workflows=[{"product_gate_failed":True}])), \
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

    def test_post_echo_without_accepted_comment_is_not_a_receipt(self):
        def echo(*args):
            return dict(id=18, body=args[-1][5:])
        with patch.object(handoff,"gh_json",side_effect=echo) as api, \
             patch.object(publication,"publish",side_effect=AssertionError):
            with self.assertRaisesRegex(Block,"unconfirmed"):
                handoff.recover_for_oc(self.root,PID)
            self.assertEqual(api.call_count,1)
            self.assertEqual(self.comments,[TASK])
            api.side_effect=self.api
            self.assertEqual(handoff.recover_for_oc(self.root,PID)["status"],"BLOCK_POSTED")
            self.assertEqual(handoff.recover_for_oc(self.root,PID)["status"],"BLOCK_ALREADY_POSTED")
            self.assertEqual(api.call_count,2)

    def test_receipt_requires_same_dispatch_comment(self):
        def replaced(*args):
            self.comments[0]["id"]=99
            return self.api(*args)
        with patch.object(handoff,"gh_json",side_effect=replaced) as api, self.assertRaises(Block):
            handoff.recover_for_oc(self.root,PID)
        self.assertEqual(api.call_count,1)

    def test_wrong_ci_event_cannot_be_relayed_as_result(self):
        self.budget["failures"].clear()
        observed=dict(head=HEAD,branch="hh/f-001",base=BASE,status="PUBLISHED",ci_event="pull_request")
        checked=dict(sha=HEAD,branch="hh/f-001",event="push",status="SUCCESS")
        p=dict(repository="owner/repo",schema=1,publication="PR",branch="main")
        with patch.object(handoff,"profile",return_value=p), \
             patch.object(publication,"remote_head",return_value=HEAD), \
             patch.object(handoff,"gh_json",side_effect=self.api) as api, self.assertRaisesRegex(Block,"identity"):
            handoff.post(self.root,PID,"RESULT","ready",observed=observed,checked=checked)
        api.assert_not_called()

    def test_remote_receipt_requires_pr_identity_and_executed_attempt(self):
        from harness import remote
        p=dict(repository="owner/repo",schema=2,branch="main",ci={"workflows":["project-ci.yml"]})
        candidate=dict(head=HEAD,branch="hh/f-001",base=BASE,pr=14)
        live=dict(number=14,state="open",base=dict(ref="main",sha=BASE,repo=dict(full_name=p["repository"])),
                  head=dict(ref="hh/f-001",sha=HEAD,repo=dict(full_name=p["repository"])))
        row=dict(workflow="project-ci.yml",basis="EXECUTED",status="SUCCESS",run_id=51,attempt=1)
        checked=dict(sha=HEAD,branch="hh/f-001",event="pull_request",status="SUCCESS",workflows=[row])
        with patch.object(handoff,"gh_json",return_value=live), \
             patch.object(publication,"remote_head",return_value=BASE):
            self.assertEqual(remote.qualify(self.root,p,PID,candidate,checked)["pr"],14)
            for change in (dict(number=15),dict(base=dict(live["base"],repo=dict(full_name="other/repo")))):
                with self.subTest(change=change), patch.dict(live,change), self.assertRaises(Block):
                    remote.qualify(self.root,p,PID,candidate,checked)
            for change in (dict(attempt=0),dict(run_id=True)):
                with self.subTest(change=change), patch.dict(row,change), self.assertRaises(Block):
                    remote.qualify(self.root,p,PID,candidate,checked)

    def test_visual_feedback_and_consumed_dispatch_never_publish(self):
        with patch.object(publication,"publish",side_effect=AssertionError):
            result=handoff.header(handoff.parse(TASK["body"]),"RESULT",HEAD)
            feedback=(f"HH1|i=003|src=OWNER|dst=ARCH|kind=FEEDBACK|re=002|id={PID}|base={BASE}"
                      f"|ref=.harness/packets/{PID}.json")
            self.comments.extend([dict(id=18,body=result),dict(id=19,body=feedback)])
            self.assertEqual(delivery.deliver(self.root,PID,None)["next_actor"],"ARCH")
            self.comments[1:]=[]
            with patch.dict(STATE,last_consumed="001"):
                self.assertEqual(delivery.deliver(self.root,PID,None)["next_step"],
                                 "RECONCILE_CONSUMED_RELAY_AND_ACTIVE_STATE")

    def test_failure_from_another_run_target_does_not_consume_budget(self):
        self.budget["failures"].pop()
        candidate=dict(head=HEAD,branch="hh/f-001",ci_event="pull_request")
        check=dict(sha=HEAD,branch="hh/f-001",event="pull_request",status="FAILURE",
                   workflows=[dict(product_gate_failed=True,run_id=4,attempt=1)])
        with patch.object(delivery,"profile",return_value={"schema":1}), \
             patch.object(publication,"publish",return_value=candidate), \
             patch.object(proof,"record_failure",side_effect=AssertionError):
            for change in (dict(sha=BASE),dict(branch="main"),dict(event="push")):
                with self.subTest(change=change), patch.object(ci,"wait",return_value=dict(check,**change)), \
                     self.assertRaisesRegex(Block,"identity"):
                    delivery.deliver(self.root,PID,None)
