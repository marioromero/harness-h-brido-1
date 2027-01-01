"""Restart on the same dispatch. Only temporary repositories and synthetic observers."""
import contextlib
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import test_adaptive as fixtures
from harness import ci, common, context, delivery, doctor, handoff, operations, publication
from harness.__main__ import main, status

PID, BASE, HEAD = "F-001", "a"*40, "b"*40
BRANCH = "hh/f-001"


def pull(sha=HEAD, base=BASE):
    return dict(number=19, state="open", head=dict(ref=BRANCH, sha=sha, repo=dict(full_name="example/product")),
                base=dict(ref="main", sha=base))


class Resume(unittest.TestCase):
    def fixture(self, web=False):
        case=fixtures.Adaptive()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.ready(web=web, level=2)
        return case

    def test_future_decision_does_not_replace_partial_review_or_grant_acceptance(self):
        case=self.fixture(web=True)
        roadmap=case.get("roadmap")
        group=roadmap["groups"][0]
        group["status"]="VISUAL_PENDING"
        case.put("roadmap",roadmap)
        packet=dict(case.get("packets/"+PID), visual_scenarios=["list","conflict","retry"])
        case.put("packets/"+PID,packet)
        cp=dict(kind="VISUAL_PENDING", packet=PID, integrated_sha=HEAD, issue=1, evidence_ref="review-1",
                reviewed=dict(sha=HEAD,scenarios={"list":"observation-1","conflict":" ","removed":"obsolete"}))
        state=dict(case.get("state"), status="READY", active_packet=None, issue=None, next_actor="ARCH",
                   next_group=PID,checkpoint=cp)
        case.put("state",state)
        case.put("decisions/D-002",dict(id="D-002",decision="Later feature"))
        route=status(case.root)["continuation"]
        self.assertEqual(route,context.route(case.root,"ARCH")["continuation"])
        self.assertEqual(route["next_actor"],"ARCH")
        self.assertEqual(route["resume_review"]["reviewed"],["list"])
        self.assertEqual(route["resume_review"]["remaining"],["conflict","retry"])
        self.assertEqual(case.get("state"),state)
        cp["integrated_sha"]=BASE
        resumed=handoff.checkpoint_route(case.root,state)
        self.assertEqual(resumed["resume_review"]["remaining"],packet["visual_scenarios"])
        cp["integrated_sha"]=HEAD
        for change in (dict(next_group="F-002"),dict(phase="INTEGRATION"),dict(next_actor="OC"),
                       dict(active_packet=PID),dict(issue=2)):
            with self.subTest(change=change):
                self.assertNotIn("resume_review",handoff.checkpoint_route(case.root,dict(state,**change)))
        case.put("packets/"+PID,dict(packet,stage="INTEGRATION"))
        self.assertNotIn("resume_review",handoff.checkpoint_route(case.root,state))
        case.put("packets/"+PID,packet)
        group["stage"]="INTEGRATION"
        case.put("roadmap",roadmap)
        self.assertNotIn("resume_review",handoff.checkpoint_route(case.root,state))
        group.update(stage="FRONTEND",status="APPROVED")
        case.put("roadmap",roadmap)
        self.assertNotIn("resume_review",handoff.checkpoint_route(case.root,state))

    def test_completion_has_no_actor_and_no_network(self):
        for done in ("COMPLETE","RELEASED"):
            with patch.object(handoff,"read",return_value=dict(status=done,next_actor="OC")), \
                 patch.object(handoff,"live_comments",side_effect=AssertionError):
                result=handoff.live(None,"ARCH",diagnose=True)
                self.assertIsNone(result["next_actor"])
                self.assertIsNone(result["next_step"])
                self.assertEqual(handoff.recover_for_oc(None,PID),result)
        self.assertEqual(handoff.checkpoint_route(None,dict(status="BLOCKED"))["next_actor"],"ARCH")
        self.assertEqual(operations.receipt("OPERATION_REPLIED",1,"BLOCK",8)["next_actor"],"ARCH")

    def test_missing_consumed_wrong_or_already_answered_task_cannot_route_to_oc(self):
        first=dict(id=11,body=handoff.dispatch_header(PID,BASE))
        self.assertEqual(handoff.pending([],"ARCH",PID,BASE)["next_actor"],"ARCH")
        result=handoff.pending([first],"ARCH",PID,BASE,"001")
        self.assertEqual(result["next_actor"],"ARCH")
        with self.assertRaises(common.Block):
            handoff.pending([first],"ARCH","F-002",BASE)
        state=dict(status="ACTIVE",active_packet=PID,issue=9)
        reply=dict(id=12,body=handoff.header(handoff.parse(first["body"]),"RESULT",HEAD))
        with patch.object(handoff,"read",return_value=state), \
             patch.object(handoff,"live_comments",return_value=(state,[first,reply])), \
             patch.object(publication,"recover",side_effect=AssertionError):
            result=handoff.recover_for_oc(None,PID)
            self.assertEqual((result["next_actor"],result["comment_id"]),("ARCH",12))

    def test_incomplete_lookup_blocks_before_dispatch_or_redirect(self):
        state=dict(status="ACTIVE",active_packet=PID,issue=9,last_consumed="002")
        issue=dict(state="open",title="[HH1] "+PID,number=9,comments=2)
        first=dict(id=11,body=handoff.dispatch_header(PID,BASE))
        with patch.object(handoff,"read",return_value=state), \
             patch.object(handoff,"profile",return_value=dict(schema=1,repository="example/product")):
            for partial in ([first],[first,first]):
                with patch.object(handoff,"gh_json",side_effect=[issue,partial]) as api, \
                     self.assertRaisesRegex(common.Block,"incomplete or changing"):
                    handoff.live(None,"ARCH")
                self.assertEqual(api.call_count,2)
        case=self.fixture()
        with patch.object(handoff,"check_origin"), \
             patch.object(handoff,"live_comments",return_value=(dict(case.get("state"),last_consumed="002"),[])), \
             self.assertRaisesRegex(common.Block,"missing committed"):
            handoff.emit_task(case.root,PID)

    def test_unchanged_ok_diagnoses_without_publish_wait_or_inventing_local_activity(self):
        case=self.fixture()
        rows=[dict(id=17,body=handoff.dispatch_header(PID,case.base))]
        candidate=None
        prs=[]
        observation=dict(status="PENDING",workflows=[dict(run_id=37,attempt=2,status="PENDING")])
        with patch.object(handoff,"live_comments",return_value=(case.get("state"),rows)), \
             patch.object(handoff,"check_origin"), \
             patch.object(publication,"remote_head",side_effect=lambda root,branch: case.base if branch=="main" else candidate), \
             patch.object(handoff,"gh_json",return_value=prs) as api, \
             patch.object(publication,"publish",side_effect=AssertionError), \
             patch.object(ci,"wait",side_effect=AssertionError), \
             patch.object(ci,"check",return_value=observation) as checks:
            out=io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(main(["handoff","--actor","ARCH","--diagnose"],root=case.root),0)
            local=json.loads(out.getvalue())
            self.assertEqual(local["next_actor"],"ARCH")
            self.assertIn("LOCAL_ATTEMPT",local["next_step"])
            self.assertIsNone(local["diagnosis"]["head"])
            candidate=HEAD
            self.assertEqual(handoff.live(case.root,"ARCH",diagnose=True)["next_step"],"RECOVER_AND_COMPLETE_PR")
            checks.assert_not_called()
            prs.append(pull(base=case.base))
            run=handoff.live(case.root,"ARCH",diagnose=True)
            checks.assert_called_once_with(case.root,HEAD,BRANCH,"pull_request")
            self.assertEqual(run["diagnosis"]["ci"]["workflows"][0]["attempt"],2)
            self.assertEqual(run["next_step"],"RESUME_DELIVERY_AFTER_CI_CHANGE")
            observation["status"]="SUCCESS"
            self.assertEqual(handoff.live(case.root,"ARCH",diagnose=True)["next_step"],"RECOVER_AND_DELIVER_EXACT_HEAD")
            self.assertTrue(all("POST" not in call.args for call in api.call_args_list))
            prs[0]["state"]="closed"
            with self.assertRaises(common.Block):
                handoff.live(case.root,"ARCH",diagnose=True)
            rows.append(dict(id=18,body=handoff.header(handoff.parse(rows[0]["body"]),"BLOCK")))
            api.reset_mock()
            self.assertEqual(handoff.live(case.root,"ARCH",diagnose=True)["message"]["kind"],"BLOCK")
            api.assert_not_called()

    def test_interruption_before_push_then_lost_push_and_pr_responses_are_reconciled_once(self):
        case=self.fixture()
        origin=case.root.parent/("resume-"+case.root.name+".git")
        self.addCleanup(shutil.rmtree,origin,ignore_errors=True)
        subprocess.run(["git","init","--bare",str(origin)],capture_output=True,check=True)
        case.git("remote","add","origin",str(origin))
        case.git("push","origin","main")
        rows=[dict(id=17,body=handoff.dispatch_header(PID,case.base))]
        prs=[]
        pushes=[]
        original=publication.git

        def api(*args):
            if "POST" in args:
                self.assertFalse(prs)
                prs.append(pull(common.head(case.root),case.base))
                raise subprocess.TimeoutExpired("gh",30)
            return prs

        def git(root,*args,**kwargs):
            if args[0]=="push":
                if not pushes:
                    pushes.append("interrupted")
                    raise KeyboardInterrupt
                pushes.append("sent")
                original(root,*args,**kwargs)
                raise subprocess.TimeoutExpired("git",30)
            return original(root,*args,**kwargs)

        with patch.object(handoff,"live_comments",return_value=(case.get("state"),rows)), \
             patch.object(publication,"origin_check"), patch.object(publication,"git",side_effect=git), \
             patch.object(handoff,"gh_json",side_effect=api):
            handoff.live(case.root,"OC",True)
            case.write_text("app/model.py","value=3\n")
            with self.assertRaises(KeyboardInterrupt):
                publication.publish(case.root,PID)
            sha=common.head(case.root)
            with patch.object(handoff,"live_comments",return_value=(case.get("state"),rows)) as reads:
                self.assertEqual(handoff.recover_for_oc(case.root,PID)["status"],"COMMITTED_LOCAL")
                reads.assert_called_once()
            self.assertIsNone(publication.remote_head(case.root,BRANCH))
            for _ in range(2):
                actual=publication.publish(case.root,PID)
                self.assertEqual((actual["head"],actual["pr"]),(sha,19))
            self.assertEqual(pushes,["interrupted","sent"])
            self.assertEqual(len(prs),1)
            self.assertEqual(case.git("rev-list","--count",case.base+"..HEAD").strip(),b"1")
            self.assertEqual(publication.remote_head(case.root,"main"),case.base)

    def test_ambiguous_create_does_not_repeat_post_or_accept_wrong_pr(self):
        p=dict(repository="example/product",branch="main",schema=2)
        for observed in ([], [pull(base=HEAD)], [pull(sha=BASE)], [pull(),pull()]):
            with self.subTest(observed=observed), \
                 patch.object(handoff,"gh_json",side_effect=[[],subprocess.TimeoutExpired("gh",30),observed]) as api:
                with self.assertRaises((common.Block,subprocess.TimeoutExpired)):
                    publication.ensure_pr(None,p,PID,HEAD,BRANCH,base=BASE)
                self.assertEqual(sum("POST" in call.args for call in api.call_args_list),1)

    def test_active_topic_requires_exact_dispatch_and_open_pr_before_sync(self):
        case=self.fixture()
        case.git("remote","add","origin",".")
        case.git("switch","-c",BRANCH)
        case.write_text("app/model.py","value=5\n")
        case.commit()
        sha=common.head(case.root)
        rows=[dict(id=11,body=handoff.dispatch_header(PID,case.base))]
        pr=pull(sha,case.base)
        with patch.object(publication,"origin_check"), \
             patch.object(handoff,"live_comments",return_value=(case.get("state"),rows)), \
             patch.object(handoff,"gh_json",return_value=[pr]) as api:
            self.assertEqual(doctor.sync(case.root)["head"],sha)
            for wrong in (dict(pr,state="closed"),pull(HEAD,case.base),pull(sha,BASE)):
                api.return_value=[wrong]
                with self.subTest(pr=wrong),self.assertRaises(common.Block):
                    doctor.sync(case.root)
                with self.assertRaises(common.Block):
                    publication.recover(case.root,PID)
                self.assertEqual(common.head(case.root),sha)
            api.return_value=[pr]
            rows[0]["body"]=handoff.dispatch_header(PID,BASE)
            with self.assertRaises(common.Block):
                doctor.sync(case.root)
            self.assertEqual(common.head(case.root),sha)

    def test_interrupted_wait_preserves_only_same_candidate_summary_without_charging(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            state=dict(status="ACTIVE",active_packet=PID,issue=4)
            rows=[dict(id=1,body=handoff.dispatch_header(PID,BASE))]
            candidate=dict(head=HEAD,base=BASE,branch=BRANCH,ci_event="pull_request")
            prior=dict(ci=dict(status="FAILURE",sha=BASE))
            path=delivery.proof.local(PID,"remote.json")
            common.write(root,path,prior)
            note="R-001 pending check for backend"
            with patch.object(handoff,"live_comments",return_value=(state,rows)), \
                 patch.object(handoff,"relay_exhaustion",return_value=None), \
                 patch.object(delivery,"profile",return_value=dict(schema=2)), \
                 patch.object(publication,"publish",return_value=candidate), \
                 patch.object(ci,"wait",side_effect=[KeyboardInterrupt,dict(status="PENDING"),
                     dict(status="SUCCESS"),dict(status="SUCCESS")]), \
                 patch.object(delivery.proof,"record_failure",side_effect=AssertionError), \
                 patch.object(handoff,"post",return_value=dict(status="POSTED")) as post:
                with self.assertRaises(KeyboardInterrupt):
                    delivery.deliver(root,PID,note)
                self.assertEqual(common.read(root,path)["ci"],prior["ci"])
                self.assertEqual(delivery.deliver(root,PID,None)["status"],"CI_PENDING")
                post.assert_not_called()
                delivery.deliver(root,PID,None)
                self.assertEqual(post.call_args.args[3],note)
                candidate["head"]="d"*40
                delivery.deliver(root,PID,None)
                self.assertNotEqual(post.call_args.args[3],note)
