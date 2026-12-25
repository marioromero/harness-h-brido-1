"""Continuity across an owner decision, local interruption and a lost reply."""
import errno
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import call, patch

from harness import common, context, handoff, delivery

PID = "F-003"
BASE = "a"*40
STATE = dict(status="ACTIVE", issue=14, active_packet=PID, last_consumed=None)
TASK = dict(id=17, body=handoff.dispatch_header(PID, BASE))


class Continuity(unittest.TestCase):
    @patch("time.sleep")
    @patch("subprocess.run")
    def test_read_recovers_without_another_turn(self, run, sleep):
        run.side_effect = [BlockingIOError(errno.EAGAIN, "busy"),
            subprocess.CompletedProcess([], 1, b"", b"pthread_create failed"),
            subprocess.CompletedProcess([], 0, b"[]", b"")]
        self.assertEqual(handoff.gh_json("api", "repos/o/r/issues"), [])
        self.assertEqual(sleep.call_args_list, [call(1),call(3)])

    @patch("time.sleep")
    @patch("subprocess.run")
    def test_limit_and_writes(self, run, sleep):
        run.return_value = subprocess.CompletedProcess([], 1, b"", b"EAGAIN")
        with self.assertRaises(common.ResourceLimit):
            common.git(".", "status")
        self.assertEqual(run.call_count, 3)
        with self.assertRaises(common.ResourceLimit):
            handoff.gh_json("api","--method","POST","repos/o/r/issues")
        with self.assertRaises(common.ResourceLimit):
            common.git(".", "push", "origin", "HEAD")
        self.assertEqual(run.call_count, 5)
        run.return_value = subprocess.CompletedProcess([], 1, b"", b"unauthorized")
        with self.assertRaisesRegex(common.Block, "unauthorized"):
            handoff.gh_json("api","repos/o/r/issues")
        self.assertEqual(run.call_count, 6)

    def test_ready_after_decision_resumes_visual_checkpoint(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            common.write(root,".harness/project.json",{})
            common.write(root,".harness/state.json",dict(status="READY",phase="FRONTEND",next_actor="ARCH",
                checkpoint=dict(kind="VISUAL_PENDING",issue=14,packet=PID,evidence_ref="existing")))
            with patch.object(context,"profile",return_value=dict(repository="o/r",ui="web")), patch.object(context,"head",return_value=BASE):
                result=context.route(root)
                self.assertEqual(result["review_pending"]["packet"], PID)
                self.assertTrue(result["live_handoff"].startswith("READY"))
                self.assertNotIn("review_pending",context.route(root,"OC"))

    def test_arch_diagnoses_outstanding_dispatch(self):
        with patch.object(handoff,"read",return_value=STATE), patch.object(handoff,"live_comments",return_value=(STATE,[TASK])), \
             patch.object(handoff,"validate_lineage"), patch.object(handoff,"head",return_value=BASE):
            result=handoff.live(None,"ARCH")
        self.assertEqual(result["dispatch"]["comment_id"],17)
        self.assertIn("CHECK_BRANCH_PR_CI",result["next_step"])

    def test_lost_post_response_verified_once(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        rows=[TASK]
        def lost(*args):
            rows.append(dict(id=18,body=args[-1][5:]))
            raise subprocess.TimeoutExpired("gh", 30)
        with patch.object(handoff,"profile",return_value=dict(repository="o/r",schema=1)), \
             patch.object(handoff,"live_comments",return_value=(STATE,rows)), \
             patch("harness.proof.correction_snapshot",return_value={}), \
             patch.object(handoff,"gh_json",side_effect=lost) as post:
            result=handoff.post(Path(tmp.name),PID,"BLOCK","Local resource limit")
            self.assertEqual(post.call_count,1)
            rows.pop()
            def different(*args):
                rows.append(dict(id=19,body=args[-1][5:]+" different"))
                raise subprocess.TimeoutExpired("gh",30)
            post.side_effect=different
            with self.assertRaises(subprocess.TimeoutExpired):
                handoff.post(Path(tmp.name),PID,"BLOCK","Local resource limit")
        self.assertEqual(result["status"],"ALREADY_POSTED")
        self.assertEqual(result["comment_id"],18)
        self.assertEqual(post.call_count,2)

    def test_ci_wait_keeps_actor_and_budget(self):
        candidate=dict(head=BASE,branch="hh/f-003",ci_event="pull_request")
        with patch.object(handoff,"live_comments",return_value=(STATE,[TASK])), \
             patch.object(handoff,"relay_exhaustion",return_value=None), \
             patch.object(delivery,"profile",return_value=dict(schema=1)), \
             patch.object(delivery.publication,"publish",return_value=candidate), \
             patch.object(delivery.ci,"wait",return_value=dict(status="PENDING")), \
             patch.object(delivery.proof,"record_failure",side_effect=AssertionError):
            self.assertEqual(delivery.deliver(None,PID,None)["next_actor"],"OC")
