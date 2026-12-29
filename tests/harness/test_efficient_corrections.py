"""Offline regression: exact receipts and bounded correction/preview reuse."""
import contextlib
import datetime as dt
import io
import json
import shutil
import unittest
from unittest import mock

import test_harness as legacy
import test_adaptive as adaptive
import test_operations as previews
from harness import ci, common as c, delivery, handoff, impact, operations, policy, proof, publication

PID="F-001"


class BudgetTests(unittest.TestCase):
    def fixture(self):
        case=legacy.Fixture()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.ready()
        return case

    def persist(self,case,budget,commit=True):
        row=case.get("roadmap")
        row["groups"][0]["correction_budget"]=budget
        case.put("roadmap",row)
        if commit:
            case.commit()

    def resolve(self,case,classification="FIXED"):
        with contextlib.redirect_stdout(io.StringIO()):
            proof.record_failure(case.root,PID,"one","CI")
            proof.record_failure(case.root,PID,"two","CI")
        data=proof.correction_snapshot(case.root,PID)
        data["resolved"]={k:dict(actor="ARCH",classification=classification,sha=c.head(case.root),
                                    cause="diagnosed first defect",evidence="original failing and corrected assertion")
                          for k in data["failures"]}
        return data

    def test_successful_correction_then_independent_fix_and_recovery(self):
        case=self.fixture()
        data=self.resolve(case)
        before=c.head(case.root)
        self.persist(case,data)
        ci.check_budget_updates(case.root,before)
        shutil.rmtree(case.root/".harness/.run")
        self.assertEqual(proof.active_failures(proof.correction_snapshot(case.root,PID)),0)
        with contextlib.redirect_stdout(io.StringIO()):
            proof.record_failure(case.root,PID,"three","CI")
            report=proof.verify(case.root,PID)
        self.assertEqual(report["verdict"],"GATES_PASS")
        actual=proof.correction_snapshot(case.root,PID)
        self.assertEqual(len(actual["failures"]),3)
        self.assertEqual(proof.active_failures(actual),1)
        # A green run alone cannot close the remaining failure.
        self.assertEqual(actual["resolved"],data["resolved"])
        # Historical failure keys remain present and published replies cannot add closures.
        task=handoff.dispatch_header(PID,c.head(case.root))
        reply=handoff.header(handoff.parse(task),"BLOCK")
        fake=dict(actual,resolved={k:{"actor":"OC"} for k in actual["failures"]})
        comments=[{"id":1,"body":task},{"id":2,"body":reply+"\nHH1-BUDGET "+json.dumps(fake)}]
        self.assertEqual(proof.restore_correction_budget(case.root,PID,comments),actual)

    def test_real_gate_failure_corrected_then_new_packet_independent_failure(self):
        case=self.fixture()
        path="app/tests/test_example.py"
        good=(case.root/path).read_text()
        # Change file length too: timestamp-based Python bytecode can retain
        # the previous assertion for same-size edits within one second.
        case.write_text(path,good.replace("2+2,4","2+2,555"))
        with contextlib.redirect_stdout(io.StringIO()):
            failed=proof.verify(case.root,PID)
        self.assertEqual(failed["verdict"],"GATES_FAIL")
        case.write_text(path,good)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(proof.verify(case.root,PID)["verdict"],"GATES_PASS")
        # Synthetic ARCH observes and records the original and corrected reports.
        data=proof.correction_snapshot(case.root,PID)
        key=data["failures"][0]
        data["resolved"]={key:dict(actor="ARCH",classification="FIXED",sha=c.head(case.root),
                                  cause="incorrect assertion expected value",
                                  evidence="failed run "+failed["run"]+"; corrected run "+case.get(".run/"+PID+"/latest")["run"])}
        self.persist(case,data)
        q=case.get("packets/"+PID)
        other="F-002"
        case.put("packets/"+other,dict(q,id=other,group_id=PID))
        case.put("state",dict(case.get("state"),active_packet=other,issue=2))
        case.commit()
        case.write_text(path,good.replace("2+2,4","2+2,333"))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(proof.verify(case.root,other)["verdict"],"GATES_FAIL")
        budget=proof.correction_snapshot(case.root,other)
        self.assertEqual(len(budget["failures"]),2)
        self.assertEqual(proof.active_failures(budget),1)

    def test_per_id_history_and_epoch_reconciliation(self):
        case=self.fixture()
        data=self.resolve(case)
        old=case.get("roadmap")["groups"][0]
        case.put("roadmap",dict(schema=2,groups=[PID]))
        case.put("groups/"+PID,dict(old,correction_budget=data))
        case.commit()
        before=c.head(case.root)
        self.assertEqual(proof.active_failures(proof.correction_snapshot(case.root,PID)),0)
        case.put("groups/"+PID,dict(old,correction_budget=dict(epoch=1,failures=[],reconciliation="diagnosed and approved next plan")))
        case.put("state",dict(case.get("state"),correction_epoch=1))
        case.commit()
        ci.check_budget_updates(case.root,before)
        self.assertEqual(proof.correction_snapshot(case.root,PID)["epoch"],1)

    def test_uncommitted_closure_and_unknown_flake_remain_blocked(self):
        case=self.fixture()
        data=self.resolve(case)
        self.persist(case,data,False)
        with self.assertRaisesRegex(c.Block,"committed"):
            proof.correction_snapshot(case.root,PID)
        data["resolved"][data["failures"][0]]["classification"]="UNKNOWN_FLAKE"
        with self.assertRaises(c.Block):
            proof.validate_budget(data)

    def test_confirmed_infrastructure_closure_and_repeated_failure_limit(self):
        case=self.fixture()
        data=self.resolve(case,"INFRASTRUCTURE")
        self.persist(case,data)
        for n in range(3):
            with contextlib.redirect_stdout(io.StringIO()):
                proof.record_failure(case.root,PID,"repeated-"+str(n),"CI")
        budget=proof.correction_snapshot(case.root,PID)
        self.assertEqual(proof.active_failures(budget),3)
        self.assertTrue(proof.budget_exhausted(budget))
        with self.assertRaises(c.Block):
            proof.verify(case.root,PID)
        with self.assertRaises(c.Block):
            proof.stage_publication(case.root,PID)

    def test_total_epoch_cap_and_cannot_delete_past_keys(self):
        case=self.fixture()
        data=self.resolve(case)
        self.persist(case,data)
        before=c.head(case.root)
        invalid=dict(data,failures=[],resolved={})
        self.persist(case,invalid)
        with self.assertRaisesRegex(c.Block,"history changed"):
            ci.check_budget_updates(case.root,before)
        many={str(n):data["resolved"][data["failures"][0]] for n in range(9)}
        self.assertTrue(proof.budget_exhausted(dict(epoch=0,failures=list(many),resolved=many)))

    def test_exhaustion_cannot_be_closed_without_epoch_reconciliation(self):
        case=self.fixture()
        data=self.resolve(case)
        data["resolved"]={}
        self.persist(case,data)
        before=c.head(case.root)
        data["failures"].append("third")
        data["resolved"]={"third":dict(actor="ARCH",classification="FIXED",sha=before,
                                       cause="diagnosed",evidence="observed proof")}
        self.persist(case,data)
        with self.assertRaisesRegex(c.Block,"exhausted epoch"):
            ci.check_budget_updates(case.root,before)

    def test_same_ci_attempt_not_charged_twice_but_new_attempt_is(self):
        case=self.fixture()
        base=c.head(case.root)
        task={"id":1,"body":handoff.dispatch_header(PID,base)}
        state=case.get("state")
        candidate=dict(head="a"*40,branch="main",ci_event="push")
        def check(attempt):
            return dict(status="FAILURE",sha=candidate["head"],branch=candidate["branch"],event=candidate["ci_event"],
                        workflows=[dict(product_gate_failed=True,run_id=17,attempt=attempt)])
        with mock.patch.object(handoff,"live_comments",return_value=(state,[task])), \
             mock.patch.object(handoff,"relay_exhaustion",return_value=None), \
             mock.patch.object(publication,"publish",return_value=candidate), \
             mock.patch.object(ci,"wait",side_effect=[check(1),check(1),check(2)]):
            counts=[delivery.deliver(case.root,PID,None)["technical_failures"] for _ in range(3)]
        self.assertEqual(counts,[1,1,2])


class VisualCarry(unittest.TestCase):
    def test_carry_forward_for_unchanged_inputs_and_indirect_change(self):
        case=legacy.Fixture()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.ready("web")
        case.write_text("app/shared.css",".dialog { overflow: auto; }")
        case.commit()
        original=c.head(case.root)
        paths=["app/shared.css","app/model.py"]
        inputs={p:case.git("rev-parse",original+":"+p).decode().strip() for p in paths}
        case.write_text("app/other.py","unrelated = 1")
        case.commit()
        current=c.head(case.root)
        row=dict(mode="CARRY",origin_sha=original,receipt="original rendered dialog",inputs=inputs,
                 context="same synthetic role, viewport, theme, fixture, runtime",
                 impact_basis="reviewed direct and shared CSS/import dependencies")
        e=dict(published_sha=current,arch_ux=dict(actor="ARCH",decision="APPROVED",sha=current,
                 receipt="reviewed whole flow",scenario_evidence={
                     "dialog":row,"other":dict(mode="FRESH",sha=current,receipt="current observed result")}))
        policy.verify_visual_carry(case.root,e,["dialog","other"])
        with self.assertRaises(c.Block):
            policy.verify_visual_carry(case.root,e,["dialog","other","missing"])
        case.write_text("app/shared.css",".dialog { overflow: hidden; }")
        case.commit()
        e["published_sha"]=e["arch_ux"]["sha"]=c.head(case.root)
        e["arch_ux"]["scenario_evidence"]["other"]["sha"]=e["published_sha"]
        with self.assertRaisesRegex(c.Block,"input changed"):
            policy.verify_visual_carry(case.root,e,["dialog","other"])


class PreviewReuse(unittest.TestCase):
    def test_same_version_and_destination_reuses_only_observed_matching_content(self):
        q=previews.Q
        p=previews.P
        issue=dict(number=4,state="closed",title=operations.PREFIX+"preview",body=json.dumps(q),
                   user={"login":"arch"})
        now=dt.datetime.now(dt.timezone.utc)
        identity=dict(target_sha=q["target_sha"],url=f"http://127.0.0.1:{q['port']}{q['path']}",
                      listener="verified process instance",inputs={"build lock":"a"*64},
                      assets={"app.js":"b"*64},rendered_sha256="c"*64,http_status=200,
                      evidence="issue original",observed_at=(now-dt.timedelta(minutes=15)).isoformat())
        live=dict(identity,evidence="current authorized inspection",observed_at=now.isoformat())
        reply=dict(id=10,user={"login":"oc"},body=operations.REPLY+"RESULT "+q["target_sha"]+
                   "\nHH-OPS-PREVIEW "+json.dumps(identity))
        def run(request=q,observation=live,prior=reply,open_status="NO_PENDING_OPERATION"):
            with mock.patch.object(operations,"profile",return_value=p), \
                 mock.patch.object(operations,"read",return_value=previews.READY), \
                 mock.patch.object(operations,"inspect",return_value=({"status":open_status},None,None)), \
                 mock.patch.object(operations,"head",return_value=q["base"]), \
                 mock.patch.object(operations,"gh_json",side_effect=[{"object":{"sha":q["base"]}},
                     {"object":{"sha":q["target_sha"]}},issue]) as api, \
                 mock.patch.object(operations,"paged",return_value=[prior]):
                result=operations.reuse_preview(None,4,request,observation)
                self.assertTrue(all("POST" not in call.args for call in api.call_args_list))
                return result
        self.assertEqual(run()["status"],"PREVIEW_RECEIPT_REUSED")
        bad=[dict(request=dict(q,port=9000)),dict(observation=dict(live,assets={"app.js":"e"*64})),
             dict(observation=dict(live,inputs={"build lock":"e"*64})),
             dict(observation=dict(live,observed_at=(now-dt.timedelta(minutes=11)).isoformat())),
             dict(prior=dict(reply,body=operations.REPLY+"BLOCK "+q["target_sha"])),
             dict(open_status="OPERATION_PENDING"),dict(open_status="OPERATION_REPLIED")]
        for change in bad:
            with self.subTest(change=change),self.assertRaises(c.Block):
                run(**change)


class MergeReuseV2(unittest.TestCase):
    def test_approved_ordinary_exact_merge_and_invalidations(self):
        case=adaptive.Adaptive()
        case.setUp()
        self.addCleanup(case.doCleanups)
        p,q=case.ready(level=1)
        p["ci"].update(reuse_pr_merge=True,pr_merge_reviewed_basis="isolated pinned synthetic fixture",
                       equivalence=dict(pinned_environment=True,locked=True,event_independent=True,
                           branch_independent=True,sha_independent=True,recheck_paths=["app/lock.txt"]))
        case.put("project",p)
        case.write_text("app/lock.txt","pinned")
        case.commit()
        base=c.head(case.root)
        case.git("switch","-c","hh/f-001")
        case.write_text("app/model.py","value = 11")
        case.commit()
        candidate=c.head(case.root)
        case.git("switch","main")
        case.git("merge","--no-ff","hh/f-001","-m","exact")
        merged=c.head(case.root)
        pr=dict(number=7,merged_at="2026-12-26T12:30:00Z",merge_commit_sha=merged,
                head=dict(sha=candidate,ref="hh/f-001",repo=dict(full_name=p["repository"])),
                base=dict(ref="main",sha=base))
        run=dict(id=17,run_attempt=2,pull_requests=[pr],head_sha=candidate,head_branch="hh/f-001",event="pull_request",
                 head_repository=dict(full_name=p["repository"]),status="completed",conclusion="success",
                 path=".github/workflows/project-ci.yml",updated_at="2026-12-26T12:00:00Z")
        job=dict(name="Full project gates",run_id=17,run_attempt=2,head_sha=candidate,conclusion="success",
                 steps=[dict(name="Execute full project gate plan",conclusion="success")])
        def reuse(profile=p,pr_data=pr,run_data=run,job_data=job,completed_before=None):
            with mock.patch.object(ci,"gh_json",side_effect=[[pr_data],dict(workflow_runs=[run_data]),
                                                             dict(jobs=[job_data])]):
                return ci.merge_source(case.root,profile,merged,"push","refs/heads/main",completed_before=completed_before)
        result=reuse()
        self.assertEqual((result["run"],result["attempt"],result["base"]),(17,2,base))
        self.assertIsNone(reuse(pr_data=dict(pr,base=dict(ref="main",sha="a"*40))))
        self.assertIsNone(reuse(job_data=dict(job,run_attempt=1)))
        self.assertIsNone(reuse(run_data=dict(run,conclusion="failure")))
        self.assertIsNone(reuse(run_data=dict(run,pull_requests=[])))
        self.assertIsNone(reuse(run_data=dict(run,updated_at="2026-12-26T12:31:00Z")))
        self.assertIsNone(reuse(completed_before="2026-12-26T11:00:00Z"))
        self.assertIsNotNone(reuse(completed_before="2026-12-26T13:00:00Z"))
        self.assertIsNone(reuse(profile=dict(p,ci=dict(p["ci"],equivalence=dict(
            p["ci"]["equivalence"],recheck_paths=["app/"])))))
        self.assertIsNone(reuse(profile=dict(p,risk_paths={"app/":3})))


class MergeReceipt(unittest.TestCase):
    def test_exact_original_attempt_required_for_new_receipts(self):
        sha,base,tree="a"*40,"b"*40,"c"*40
        source=dict(run=17,attempt=2,base=base,sha=sha,tree=tree)
        row=dict(workflow="project-ci.yml",basis="MERGE_REUSED:17",source=source,status="SUCCESS")
        e=dict(base=base,published_sha=sha,tree=tree,risk=1,
               ci_runs={"project-ci.yml":dict(run_id=17,attempt=2,sha=sha,status="SUCCESS",basis="EXECUTED")},
               integration_receipt=dict(workflows=[row]))
        policy.merge_reuse_receipt(e,required=True)
        source["attempt"]=1
        with self.assertRaises(c.Block):
            policy.merge_reuse_receipt(e,required=True)
        row.pop("source")
        policy.merge_reuse_receipt(e)
        with self.assertRaises(c.Block):
            policy.merge_reuse_receipt(e,required=True)

class ImpactIdentity(unittest.TestCase):
    def test_latest_failure_or_wrong_attempt_prevents_parent_reuse(self):
        case=adaptive.Adaptive()
        case.setUp()
        self.addCleanup(case.doCleanups)
        p,_=case.ready()
        policy_ci=p["ci"]["impact"]
        policy_ci.update(enabled=True,reviewed_basis="independent docs",paths=["docs/work/"])
        parent=c.head(case.root)
        case.write_text("docs/work/summary.md","administrative update")
        case.commit()
        sha=c.head(case.root)
        now=dt.datetime.now(dt.timezone.utc)
        run=dict(id=9,run_number=9,run_attempt=1,head_sha=parent,head_branch="main",event="push",
                 path=".github/workflows/project-ci.yml",updated_at=now.isoformat(),
                 head_repository=dict(full_name=p["repository"]),status="completed",conclusion="success")
        job=dict(head_sha=parent,run_id=9,run_attempt=1,name="Full project gates",conclusion="success",
                 steps=[dict(name="Execute full project gate plan",conclusion="success")])
        def decide(runs,job_data):
            with mock.patch.object(impact,"api",side_effect=[dict(workflow_runs=runs),dict(jobs=[job_data])]):
                return impact.decide(case.root,p,sha,parent,"push","refs/heads/main",now)[0]
        self.assertEqual(decide([run],job),9)
        self.assertIsNone(decide([run],dict(job,run_attempt=2)))
        self.assertIsNone(decide([run,dict(run,id=10,run_number=10,conclusion="failure")],job))


if __name__=="__main__":
    unittest.main()
