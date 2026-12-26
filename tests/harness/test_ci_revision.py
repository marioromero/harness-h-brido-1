"""Real local Git histories, synthetic GitHub observations; no network or publication."""
import contextlib
import datetime as dt
import io
import os
import unittest
from unittest import mock

import test_adaptive as adaptive
from harness import ci, common as c, impact, policy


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
        env=dict(GITHUB_SHA=self.merged,GITHUB_REPOSITORY=self.p["repository"],GITHUB_OUTPUT="",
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
                             ("docs/work/evidence/F-001/VERIFY.json",False)):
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
