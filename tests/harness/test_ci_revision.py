"""Real local Git histories, synthetic GitHub observations; no network or publication."""
import contextlib
import datetime as dt
import errno
import io
import json
import os
import sys
import time
import unittest
from unittest import mock

import test_adaptive as adaptive
from harness import ci, common as c, gates, impact, policy, proof
from harness.__main__ import project_ci


class ReuseProof(unittest.TestCase):
    def setUp(self):
        self.case=adaptive.Adaptive()
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)
        self.p,_=self.case.ready()
        self.root=self.case.root
        self.config=self.p["ci"]

    def merge(self,content="value = 17\n"):
        self.config.update(reuse_pr_merge=True,pr_merge_reviewed_basis="synthetic pinned runner",
                           equivalence=dict(pinned_environment=True,locked=True,event_independent=True,
                               branch_independent=True,sha_independent=True,recheck_paths=["app/lock.txt"]))
        self.case.put("project",self.p)
        self.case.commit()
        self.base=c.head(self.root)
        self.case.git("switch","-c","hh/f-001")
        self.case.write_text("app/model.py",content)
        self.case.commit()
        self.sha=c.head(self.root)
        self.case.git("switch","main")
        self.case.git("merge","--no-ff","hh/f-001","-m","synthetic integration")
        self.merged=c.head(self.root)
        self.pr=dict(number=7,merged_at="2026-12-26T11:00:00Z",merge_commit_sha=self.merged,
                     head=dict(sha=self.sha,ref="hh/f-001",repo=dict(full_name=self.p["repository"])),
                     base=dict(ref="main",sha=self.base))
        self.run,self.job=self.execution(self.sha)
        self.run.update(head_branch="hh/f-001",event="pull_request",pull_requests=[self.pr],
                        updated_at="2026-12-26T10:00:00Z")

    def execution(self,sha):
        run=dict(id=19,run_number=1,run_attempt=1,head_sha=sha,head_branch="main",event="push",
                 path=".github/workflows/project-ci.yml",head_repository=dict(full_name=self.p["repository"]),
                 status="completed",conclusion="success",updated_at=dt.datetime.now(dt.timezone.utc).isoformat())
        job=dict(run_id=19,run_attempt=1,head_sha=sha,name="Full project gates",conclusion="success",
                 steps=[dict(name="Execute full project gate plan",conclusion="success")])
        return run,job

    def product_mode(self,*,pr=None,run=None,response=None,**updates):
        env=dict(GITHUB_SHA=self.merged,GITHUB_REPOSITORY=self.p["repository"],GITHUB_OUTPUT="",GITHUB_STEP_SUMMARY="",
                 GITHUB_EVENT_NAME="push",GITHUB_REF="refs/heads/main",HH_BEFORE=self.base)
        env.update(updates)
        api=[[pr or self.pr],dict(workflow_runs=[run or self.run]),response or dict(jobs=[self.job])]
        with mock.patch.dict(os.environ,env),mock.patch.object(ci,"gh_json",side_effect=api), \
             contextlib.redirect_stdout(io.StringIO()) as output:
            ci.product_mode(self.root)
        return output.getvalue().splitlines()[-1]

    def test_merge_exact_push_and_original_pr_binding(self):
        self.merge()
        self.assertEqual(self.product_mode(),"MERGE_REUSED")
        other=dict(self.pr,head=dict(self.pr["head"],ref="hh/unrelated"))
        wrong=dict(self.pr,base=dict(self.pr["base"],sha="a"*40))
        unattached=dict(self.run)
        unattached.pop("pull_requests")
        for change in (dict(HH_BEFORE=""),dict(HH_BEFORE=self.sha),dict(GITHUB_REPOSITORY="other/project"),
                       dict(run=unattached),dict(run=dict(self.run,updated_at="2026-12-26T11:01:00Z")),
                       dict(GITHUB_SHA=self.sha),dict(run=dict(self.run,pull_requests=[])),
                       dict(run=dict(self.run,pull_requests=[wrong])),
                       dict(run=dict(self.run,pull_requests=[dict(self.pr,number=8)])),
                       dict(pr=other,run=dict(self.run,head_branch="hh/unrelated",pull_requests=[other]))):
            with self.subTest(change=change):
                self.assertEqual(self.product_mode(**change),"FULL")

    def test_post_merge_observation_cannot_credit_a_later_or_unlinked_attempt(self):
        self.merge()
        job=dict(name="Full project gates",conclusion="success",steps=[
            dict(name=step,conclusion="success") for step in ("Classify product changes","Confirm equivalent PR tree")])
        def observe(run):
            details={}
            api=[[self.pr],dict(workflow_runs=[run]),dict(jobs=[self.job])]
            with mock.patch.object(ci,"gh_json",side_effect=api):
                basis=ci.job_proof(self.root,self.p,"project-ci.yml",
                    {"run_started_at":"2026-12-26T12:00:00Z"},[job],self.merged,"main","push",details)
            return basis,details
        basis,details=observe(self.run)
        self.assertEqual(basis,"MERGE_REUSED:19")
        self.assertEqual(details["source"]["attempt"],1)
        for row in (dict(self.run,updated_at="2026-12-26T11:30:00Z"),
                    {k:v for k,v in self.run.items() if k!="pull_requests"}):
            self.assertEqual(observe(row),(None,{}))

    def test_invalid_attempt_missing_job_or_partial_response_requires_full(self):
        self.merge()
        incomplete=dict(self.job)
        incomplete.pop("run_attempt")
        for change in (dict(run=dict(self.run,run_attempt=True)),dict(run=dict(self.run,id=0)),
                       dict(response=dict(jobs=[incomplete])),dict(response=dict(jobs=[self.job],total_count=2)),
                       dict(response=dict(jobs=[dict(self.job,status="in_progress")])),
                       dict(response=dict(jobs=[dict(self.job,run_attempt=True)]))):
            with self.subTest(change=change):
                self.assertEqual(self.product_mode(**change),"FULL")

    def test_critical_content_requires_fresh_execution(self):
        self.merge("privacy_isolation = True\n")
        self.assertEqual(self.product_mode(),"FULL")

    def test_test_only_path_is_a_recheck_boundary(self):
        self.p["test_only_paths"]=["app/model.py"]
        self.merge()
        self.assertEqual(self.product_mode(),"FULL")

    def test_pr_control_mode_requires_actual_head_base_and_repository(self):
        self.config["control"].update(enabled=True,reviewed_basis="independent",paths=["docs/work/"])
        self.case.put("project",self.p)
        self.case.commit()
        base=c.head(self.root)
        self.case.write_text("docs/work/summary.md","checkpoint\n")
        self.case.commit()
        sha=c.head(self.root)
        event=self.root/".harness/.run/event.json"
        repo=self.p["repository"]
        pr=dict(head=dict(sha=sha,repo=dict(full_name=repo)),base=dict(sha=base,ref="main"))
        summary=event.with_name("summary.md")
        env=dict(GITHUB_EVENT_PATH=str(event),GITHUB_EVENT_NAME="pull_request",GITHUB_SHA="c"*40,GITHUB_STEP_SUMMARY=str(summary),
                 GITHUB_REPOSITORY=repo,GITHUB_OUTPUT="",HH_BEFORE=base)
        for payload,mode in ((None,"FULL"),(pr,"CONTROL_ONLY"),(dict(pr,head=dict(pr["head"],sha=base)),"FULL"),
                             (dict(pr,base=dict(pr["base"],sha=sha)),"FULL"),
                             (dict(pr,head=dict(pr["head"],repo=dict(full_name="other/repo"))),"FULL")):
            if payload is not None:
                event.write_text(json.dumps(dict(pull_request=payload)))
            with self.subTest(payload=payload),mock.patch.dict(os.environ,env),contextlib.redirect_stdout(io.StringIO()) as out:
                ci.product_mode(self.root)
                self.assertEqual(out.getvalue().strip(),mode)
        self.assertEqual(summary.read_text().splitlines(),[f"CONTROL_ONLY candidate={sha} product_gates=NOT_RUN"])

    def test_dispatch_proof_never_credits_product_gates(self):
        self.config["workflows"]=["project-ci.yml"]
        run,job=self.execution(self.case.base)
        job["steps"]=[dict(name=name,conclusion="success")
                      for name in ("Classify product changes","Validate control transition")]
        for allow,status in ((True,"SUCCESS"),(False,"FAILURE")):
            with mock.patch.object(ci,"profile",return_value=self.p), \
                 mock.patch.object(ci,"gh_json",side_effect=[dict(workflow_runs=[run]),dict(jobs=[job])]):
                result=ci.check(self.root,self.case.base,allow_control=allow)
                self.assertEqual(result["status"],status)
                self.assertEqual(result["workflows"][0]["product_gates"],"NOT_RUN")

    def test_wait_backs_off_until_attempt_or_state_changes(self):
        self.config["workflows"]=["project-ci.yml"]
        run,job=self.execution(self.case.base)
        queued=dict(workflow_runs=[dict(run,status="queued",conclusion=None)])
        active=dict(workflow_runs=[dict(run,status="in_progress",conclusion=None)])
        retry=dict(workflow_runs=[dict(run,status="in_progress",conclusion=None,run_attempt=2)])
        done=[dict(workflow_runs=[dict(run,run_attempt=2)]),dict(jobs=[dict(job,run_attempt=2)])]
        for timeout,api,expected,status in (
                (0,[queued],[],"PENDING"),
                (600,[queued]*9,[15,30,60,120,120,120,120,15],"PENDING"),
                (600,[queued,queued,active,active,retry,*done],[15,30,15,30,15],"SUCCESS")):
            delays=[]
            with self.subTest(delays=expected),mock.patch.object(ci,"profile",return_value=self.p), \
                 mock.patch.object(ci,"gh_json",side_effect=api) as calls,mock.patch.object(ci,"time") as clock:
                clock.monotonic.side_effect=lambda:sum(delays)
                clock.sleep.side_effect=delays.append
                result=ci.wait(self.root,self.case.base,"main","push",timeout)
                self.assertEqual((delays,result["status"],calls.call_count),(expected,status,len(api)))

    def test_contract_pending_during_upgrade_and_multi_commit_regression(self):
        q=self.case.get("packets/F-001")
        q["file_checks"]=[dict(id="G-FUTURE",path="app/future.py",operation="exists",mandatory=True)]
        self.case.put("packets/F-001",q)
        self.case.commit()
        base=c.head(self.root)
        self.case.write_text("harness/example.py","# core update\n")
        self.case.commit()
        def observe(before):
            with mock.patch.dict(os.environ,GITHUB_EVENT_NAME="pull_request",HH_BEFORE=before), \
                 contextlib.redirect_stdout(io.StringIO()) as out:
                return project_ci(self.root),out.getvalue()
        result,log=observe(base)
        self.assertEqual(result,0)
        self.assertIn("G-TEST PASS",log)
        self.assertNotIn("G-FUTURE",log)
        self.assertTrue(ci.core_changed(self.root,base,"pull_request"))
        self.case.write_text("app/model.py","new = True\n")
        self.case.commit()
        self.case.write_text("docs/work/summary.md","checkpoint\n")
        self.case.commit()
        for before in (base,"","0"*40):
            with self.subTest(before=before):
                result,log=observe(before)
                self.assertEqual(result,1)
                self.assertIn("G-FUTURE FAIL",log)
        self.case.write_text("app/future.py","done = True\n")
        self.case.commit()
        self.assertEqual(observe(base)[0],0)

    def test_missing_and_stale_runs_are_distinct_from_product_failure(self):
        self.config["workflows"]=["project-ci.yml"]
        run,job=self.execution(self.case.base)
        for runs,observation in (([],"AWAITING_RUN"),([dict(run,event="pull_request")],"NO_EXACT_MATCH"),
                                 ([dict(run,head_sha="d"*40)],"NO_EXACT_MATCH")):
            with self.subTest(runs=runs),mock.patch.object(ci,"profile",return_value=self.p), \
                 mock.patch.object(ci,"gh_json",return_value=dict(workflow_runs=runs)) as api:
                result=ci.check(self.root,self.case.base)
                self.assertEqual(result["status"],"PENDING")
                self.assertEqual(result["workflows"][0]["observation"],observation)
                api.assert_called_once()
        failed=dict(run,conclusion="failure",run_attempt=2)
        for job_state,step_state,debit in (("completed","completed",True),("in_progress","completed",False),
                                           ("completed","queued",False)):
            step=dict(job["steps"][0],status=step_state,conclusion="failure")
            current=dict(job,run_attempt=2,conclusion="failure",status=job_state,steps=[step])
            with self.subTest(job=job_state,step=step_state),mock.patch.object(ci,"profile",return_value=self.p), \
                 mock.patch.object(ci,"gh_json",side_effect=[dict(workflow_runs=[run,failed]),dict(jobs=[current])]):
                result=ci.check(self.root,self.case.base)
                self.assertEqual(result["status"],"FAILURE")
                self.assertIs(result["workflows"][0]["product_gate_failed"],debit)

    def test_resource_limit_never_passes_or_charges_a_product_failure(self):
        g=dict(id="G-TEST",mandatory=True,kind="command",argv=[sys.executable,"--version"],timeout_s=5)
        for fail in (mock.patch.object(gates.subprocess,"Popen",side_effect=BlockingIOError(errno.EAGAIN,"busy")),
                     mock.patch.object(gates,"run_command",side_effect=c.ResourceLimit("RESOURCE_LIMIT"))):
            with fail as call:
                row,tail=gates.execute(self.root,g)
                self.assertEqual(row["status"],"FAIL")
                self.assertIn("RESOURCE_LIMIT",tail)
                self.assertFalse(proof.technical_gate_failure(dict(results=[row])))
                call.assert_called_once()
        with mock.patch.object(gates,"run_command",return_value=(1,0,"EAGAIN in a fixture")):
            row,_=gates.execute(self.root,g)
            self.assertTrue(proof.technical_gate_failure(dict(results=[row])))

    def test_build_cache_cannot_substitute_original_runtime(self):
        gate=dict(id="G-BUILD",reuse=dict(exclude_paths=[],artifacts=["app/model.py"]))
        pid,rid="F-001","b"*32
        rt=dict(marker="original")
        report=dict(packet=pid,run=rid,created=time.time(),runtime=rt,
                    results=[dict(id=gate["id"],definition=gate,status="PASS",exit=0)])
        path=c.write(self.root,proof.report_path(pid,rid),report)
        saved=dict(run=rid,created=report["created"],definition=gate,runtime=rt,
                   scope=proof.scoped(self.root,pid,gate),artifacts=proof.artifacts(self.root,gate),
                   report_sha256=c.hash_file(path))
        self.assertTrue(proof.original_valid(self.root,pid,gate,saved,rt,300))
        changed=dict(marker="other")
        self.assertFalse(proof.original_valid(self.root,pid,gate,dict(saved,runtime=changed),changed,300))

    def test_push_requires_both_structural_steps(self):
        job=dict(name="Validate project contracts",conclusion="success",
                 steps=[dict(name="Validate project contracts",conclusion="success")])
        def proof():
            return ci.job_proof(self.root,self.p,"harness.yml",{},[job],self.case.base,"main","push")
        self.assertIsNone(proof())
        job["steps"].append(dict(name="Validate candidate scope",conclusion="success"))
        self.assertEqual(proof(),"EXECUTED")

    def test_control_and_impact_require_independent_regular_documents(self):
        for key in ("control","impact"):
            self.config[key].update(enabled=True,reviewed_basis="synthetic independent docs",paths=["docs/work/"])
        self.case.put("project",self.p)
        self.case.commit()
        for path,allowed in (("docs/work/summary.md",True),("docs/work/tool.py",False),
                             ("docs/work/evidence/F-001/VERIFY.json",False),
                             ("docs/work/evidence/F-001/ACCEPTANCE.json",False)):
            base=c.head(self.root)
            self.case.write_text(path,"{}\n")
            self.case.commit()
            with self.subTest(path=path):
                self.assertEqual(ci.control_only(self.root,base,"push"),allowed)
                self.assertEqual(bool(self.parent_proof(base)),allowed)
        data=self.case.get("delivery")
        data["build_inputs"].append("docs/work/used.json")
        self.case.put("delivery",data)
        self.case.commit()
        base=c.head(self.root)
        self.case.write_text("docs/work/used.json","{}\n")
        self.case.commit()
        self.assertFalse(ci.control_only(self.root,base,"push"))
        self.assertIsNone(self.parent_proof(base))

    def test_broad_control_prefix_cannot_exempt_contract_or_gate_changes(self):
        self.config["control"].update(enabled=True,reviewed_basis="synthetic",
                                      paths=["docs/project/","docs/work/",".harness/packets/"])
        self.case.put("project",self.p)
        self.case.commit()
        base=c.head(self.root)
        self.case.write_text("docs/work/note.md","dispatch\n")
        q=self.case.get("packets/F-001")
        self.case.put("packets/F-001",dict(q,title="Approved synthetic dispatch"))
        self.case.commit()
        self.assertTrue(ci.control_only(self.root,base,"push"))
        for path in ("docs/project/DOMAIN.md","docs/project/architecture/contracts/AGR-1.md",
                     ".harness/gates.json",".harness/delivery.json"):
            base=c.head(self.root)
            self.case.write_text("docs/work/note.md",path+"\n")
            if path.endswith(".json"):
                self.case.write_text(path,(self.root/path).read_text(encoding="utf-8")+"\n")
            else:
                self.case.write_text(path,"Status: APPROVED\nRevised agreement.\n")
            self.case.commit()
            with self.subTest(path=path):
                self.assertFalse(ci.control_only(self.root,base,"push"))

    def parent_proof(self,base,**kwargs):
        run,job=self.execution(base)
        with mock.patch.object(impact,"api",side_effect=[dict(workflow_runs=[run]),dict(jobs=[job])]):
            return impact.decide(self.root,self.p,c.head(self.root),base,"push","refs/heads/main",
                                 dt.datetime.now(dt.timezone.utc),**kwargs)[0]

    def test_impact_cannot_reconstruct_after_the_fact_or_omit_configured_steps(self):
        rule=self.config["impact"]
        rule.update(enabled=True,reviewed_basis="synthetic docs",paths=["docs/work/"])
        self.case.put("project",self.p)
        self.case.commit()
        base=c.head(self.root)
        self.case.write_text("docs/work/note.md","ok\n")
        self.case.commit()
        details={}
        self.assertEqual(self.parent_proof(base,details=details),19)
        self.assertEqual(details["source"],dict(run=19,attempt=1,sha=base))
        self.assertIsNone(self.parent_proof(base,completed_before="2000-01-01T00:00:00Z"))
        rule["jobs"]["Full project gates"].append("Run additional tests")
        self.assertIsNone(self.parent_proof(base))
        rule["jobs"]=None
        self.assertIsNone(self.parent_proof(base))

    def test_receipt_origin_must_be_an_executed_attempt(self):
        base,sha,tree="a"*40,"b"*40,"c"*40
        source=dict(run=1,attempt=1,base=base,sha=sha,tree=tree)
        row=dict(workflow="project-ci.yml",basis="MERGE_REUSED:1",source=source,status="SUCCESS")
        original=dict(run_id=1,attempt=1,basis="EXECUTED",sha=sha,status="SUCCESS")
        e=dict(base=base,published_sha=sha,tree=tree,risk=1,ci_runs={"project-ci.yml":original},
               integration_receipt=dict(workflows=[row]))
        policy.merge_reuse_receipt(e,required=True)
        for field in ("sha","status","basis","attempt"):
            partial={k:v for k,v in original.items() if k!=field}
            with self.subTest(field=field),self.assertRaises(c.Block):
                policy.merge_reuse_receipt(dict(e,ci_runs={"project-ci.yml":partial}),required=True)
        for change in (dict(run_id=True),dict(attempt=True),dict(basis="CONTROL_ONLY"),
                       dict(sha=base),dict(status="FAILURE")):
            with self.subTest(change=change),self.assertRaises(c.Block):
                policy.merge_reuse_receipt(dict(e,ci_runs={"project-ci.yml":dict(original,**change)}),required=True)


if __name__=="__main__":
    unittest.main()
