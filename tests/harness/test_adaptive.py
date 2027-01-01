"""Real disposable repositories. GitHub, terminal and MCP observations are synthetic."""
import contextlib
import io
import os
import shutil
import subprocess
import sys
import unittest
from unittest import mock
import test_harness as old
from harness import audit, ci, common as c, context, delivery, design, doctor, gates, handoff
from harness import policy, project, publication, remote, vault
from harness.__main__ import project_ci, main

PID="F-001"
DB=dict(engine="fixture",server="test-mcp",connection_receipt="sandbox",permissions_receipt="grants",
        target="db-test",environment="TEST",synthetic=True,read_only=True,ddl=False,
        owned=["test.posts"],external=["legacy.posts"])


class CorrectionBudget(unittest.TestCase):
    def test_only_unambiguous_product_failure_on_exact_attempt_counts(self):
        sha="a"*40
        p=dict(schema=2,repository="example/project",ci=dict(workflows=["project-ci.yml"]))
        run=dict(id=17,run_attempt=2,head_sha=sha,head_branch="hh/f-001",event="pull_request",
                 head_repository=dict(full_name=p["repository"]),status="completed",conclusion="failure",
                 path=".github/workflows/project-ci.yml")
        step=dict(name="Execute full project gate plan",conclusion="failure")
        job=dict(name="Full project gates",run_id=17,run_attempt=2,head_sha=sha,conclusion="failure",steps=[step])
        for jobs,counts in (([job],True),([dict(job,run_attempt=1)],False),([dict(job,head_sha="b"*40)],False),
                            ([dict(job,run_id=18)],False),([dict(job,name="Other job")],False),
                            ([dict(job,steps=[dict(step,conclusion="skipped")])],False),
                            ([job,job],False),([dict(job,steps=[step,step])],False)):
            with self.subTest(jobs=jobs), mock.patch.object(ci,"profile",return_value=p), \
                 mock.patch.object(ci,"gh_json",side_effect=[dict(workflow_runs=[run]),dict(jobs=jobs)]) as api:
                result=ci.check(None,sha,run["head_branch"],run["event"])
                self.assertIn("/runs/17/attempts/2/jobs?",api.call_args.args[-1])
                self.assertEqual(result["status"],"FAILURE")
                self.assertIs(result["workflows"][0]["product_gate_failed"],counts)


class Adaptive(unittest.TestCase):
    setUp=old.Fixture.setUp
    git=old.Fixture.git
    write_text=old.Fixture.write_text
    get=old.Fixture.get
    put=old.Fixture.put
    init=old.Fixture.init
    commit=old.Fixture.commit
    gate=old.Fixture.gate

    def ready(self,web=False,level=1):
        old.Fixture.ready(self,"web" if web else "none")
        p=self.get("project")
        p.update(schema=2,publication="PR",database=web,risk_paths={"app/":0,"app/auth/":3},
                 actors=dict(ARCH=["architect"],OC=["dev"]),reviewers=[],critical_gates=["G-TEST"],
                 integration=dict(mode="ARCH_AUTHORIZED",evidence="fixture owner authorization"),
                 model_policy=dict(free=[dict(name="local",roles=["primary","reviewer"],availability_receipt="fixture")],paid=[]))
        self.put("project",p)
        q=self.get("packets/"+PID)
        q.update(publication="PR",risk_floor=level,risks=[],review_required=False,replacements=[])
        self.write_text("app/label.txt","Helo wrld\n")
        if level==0:
            q["replacements"]=[dict(path="app/label.txt",old=a,new=b) for a,b in [("Helo","Hello"),("wrld","world")]]
        self.put("packets/"+PID,q)
        self.put("delivery",dict(build_inputs=["app/"],services={},database=DB if web else None))
        self.put("milestones",dict(plans=[dict(version=1,pmv=[PID],total=[g["id"] for g in self.get("roadmap")["groups"]],
                                                reason="first plan",owner_receipt="fixture")]))
        reg=self.get("gates")
        for g in reg["gates"]:
            g.update(purpose="fixture test",environment="synthetic",dependencies=[],local=True)
        self.put("gates",reg)
        if web:
            d=self.get("design")
            stack=dict(framework="ExampleUI",version="3.4",language="TS",runtime="Example 20",
                       components="single file",imports_props="typed",build="example build")
            d["triage"]["stack"]=stack
            d["triage"]["frontend_target"]="ExampleUI 3.4"
            d["export"]=dict(observed_stack=stack,dependencies=[],day="receipt",night="receipt",
                             build_receipt="fixture",keyboard_receipt="fixture")
            self.put("design",d)
        self.commit()
        self.git("branch","-M","main")
        self.base=c.head(self.root)
        self.put(".run/"+PID+"/handoff",dict(base=self.base))
        project.validate(self.root)
        return p,q

    @mock.patch.object(publication,"recover",new=lambda *a,**kw: {"status":"READY_TO_CLAIM"})
    def test_first_claim_routes_target_and_test_without_source(self):
        _,q=self.ready(level=2)
        q["start_files"]=["app/label.txt","tests/label.py"]
        self.put("packets/"+PID,q)
        self.commit()
        task={"id":1,"body":handoff.dispatch_header(PID,c.head(self.root))}
        with mock.patch.object(handoff,"live_comments",return_value=(self.get("state"),[task])) as live:
            result=handoff.live(self.root,"OC",True)
            live.assert_called_once()
        work=result["work"]
        for key in ("stage","requirements","acceptance","start_files","allowed_paths"):
            self.assertEqual(work[key],q[key])
        self.assertNotIn("Helo wrld",str(work))
        self.assertEqual(work["effective_floor"],2)
        self.assertNotIn("start_files",handoff.claim_work({k:v for k,v in q.items() if k!="start_files"}))

    def test_route_cannot_widen_scope_or_hide_risk(self):
        _,q=self.ready(level=2)
        for paths in ("app/a",["docs/project/other.md"],["app/../x"],["app/.env"]):
            self.put("packets/"+PID,dict(q,start_files=paths))
            with self.assertRaises(c.Block):
                project.packet(self.root,PID,execution=False)
        work=handoff.claim_work(dict(q,risks=["privacy"],file_checks=[{}],new_components=[{}]))
        self.assertEqual(work["effective_floor"],3)
        self.assertEqual(work["file_checks"],[{}])
        self.assertEqual(work["new_components"],[{}])

    @mock.patch.object(publication,"recover",new=lambda *a,**kw: {"status":"READY_TO_CLAIM"})
    def test_restoring_work_reuses_claim_without_replaying_or_widening_scope(self):
        self.ready(level=2)
        task={"id":1,"body":handoff.dispatch_header(PID,c.head(self.root))}
        claim_path=self.root/".harness"/".run"/PID/"handoff.json"
        with mock.patch.object(handoff,"live_comments",return_value=(self.get("state"),[task])):
            first=handoff.live(self.root,"OC",True)
            checkpoint=claim_path.read_bytes()
            self.write_text("app/label.txt","In-progress scoped change\n")
            normal=handoff.live(self.root,"OC",True)
            self.assertEqual(normal["status"],"RESUME_PENDING")
            self.assertNotIn("work",normal)
            with mock.patch.object(gates,"execute",side_effect=AssertionError("must not rerun a gate")):
                recovered=handoff.live(self.root,"OC",True,restore_work=True)
            self.assertEqual(recovered,{**normal,"work":first["work"]})
            self.assertEqual(claim_path.read_bytes(),checkpoint)
            self.assertEqual((self.root/"app/label.txt").read_text(),"In-progress scoped change\n")
            self.write_text("elsewhere.txt","Unrelated owner change\n")
            with self.assertRaisesRegex(c.Block,"outside packet scope"):
                handoff.live(self.root,"OC",True,restore_work=True)

    def test_batch_literal_and_extra_change(self):
        _,q=self.ready(level=0)
        self.assertNotIn("requirements",handoff.claim_work(q))
        self.write_text("app/label.txt","Hello world\n")
        with mock.patch.object(gates,"execute",side_effect=AssertionError):
            self.assertEqual(remote.literal_check(self.root,PID)["status"],"EDITED_ONLY")
            result=remote.stage(self.root,PID)
        self.assertEqual((result["risk"],result["objectives"],result["review_focus"]),(0,2,False))
        self.assertNotIn("docs/project/ARCHITECTURE.md",context.route(self.root,"OC")["read_now"])
        self.write_text("app/label.txt","Hello world!\n")
        with self.assertRaises(c.Block):
            remote.stage(self.root,PID)

    def test_risk_cannot_be_lowered(self):
        self.ready()
        self.write_text("app/flag.py","authorize = False\n")
        r=remote.stage(self.root,PID)
        self.assertEqual(r["risk"],3)
        self.assertTrue(r["review_focus"])
        p=self.get("project")
        p["critical_gates"]=[]
        self.put("project",p)
        self.commit()
        self.write_text("app/auth/flag.py","flag = 0\n")
        with self.assertRaises(c.Block):
            remote.stage(self.root,PID)

    @mock.patch.object(handoff,"gh_json",new=lambda *args: [])
    def test_topic_and_retry_real_git(self):
        self.ready()
        origin=self.root.parent/("topic-"+self.root.name+".git")
        self.addCleanup(lambda:shutil.rmtree(origin,ignore_errors=True))
        subprocess.run(["git","init","--bare",str(origin)],capture_output=True,check=True)
        self.git("remote","add","origin",str(origin))
        self.git("push","origin","main")
        task={"id":1,"body":handoff.dispatch_header(PID,self.base)}
        with mock.patch.object(publication,"origin_check"),mock.patch.object(publication,"ensure_pr",return_value=2), \
             mock.patch.object(handoff,"live_comments",return_value=(self.get("state"),[task])), \
             mock.patch.object(gates,"execute",side_effect=AssertionError):
            handoff.live(self.root,"OC",True)
            self.write_text("app/model.py","x=2\n")
            with mock.patch.object(ci,"wait",return_value=dict(status="PENDING")):
                first=delivery.deliver(self.root,PID,"test",0)
            self.assertEqual(first["status"],"CI_PENDING")
            self.assertEqual(self.get(".run/"+PID+"/remote")["candidate"]["head"],c.head(self.root))
            self.assertEqual(publication.recover(self.root,PID)["status"],"PUBLISHED")
            with mock.patch.object(ci,"wait",return_value=dict(status="FAILURE",sha=first["publication"]["head"],
                    branch=first["publication"]["branch"],event=first["publication"]["ci_event"],
                    workflows=[dict(product_gate_failed=True)])):
                self.assertEqual(delivery.deliver(self.root,PID,"test",0)["technical_failures"],1)
            self.write_text("app/model.py","x=3\n")
            fixed=publication.publish(self.root,PID)
            self.assertNotEqual(fixed["head"],first["publication"]["head"])
            self.assertEqual(publication.remote_head(self.root,"main"),self.base)
            self.assertEqual(publication.remote_head(self.root,fixed["branch"]),fixed["head"])
            self.assertEqual(publication.publish(self.root,PID)["head"],fixed["head"])

    def test_critical_remote_ci_without_external_review(self):
        p,q=self.ready(level=3)
        sha="1"*40
        branch="hh/f-001"
        row=dict(branch=branch,head=sha,base=self.base,pr=2,review_focus=True)
        live=dict(state="open",user=dict(login="dev"),head=dict(ref=branch,sha=sha,repo=dict(full_name=p["repository"])),
                  base=dict(ref="main",sha=self.base))
        p["reviewers"]=[]
        def service(_,path):
            if "/runs?" in path:
                return dict(workflow_runs=[dict(id=i,run_attempt=1,head_sha=ref,head_branch=branch,event="pull_request",
                    head_repository=dict(full_name=p["repository"]),status="completed",conclusion="success",
                    path=".github/workflows/"+path.split("/workflows/")[1].split("/")[0]) for i,ref in [(1,sha),(2,self.base)]])
            return dict(jobs=[dict(name=n,head_sha=sha,run_id=1,run_attempt=1,conclusion="success",steps=[dict(name=s,conclusion="success") for s in steps])
                       for n,steps in [("Validate project contracts",["Validate project contracts","Validate candidate scope"]),
                                       ("Full project gates",["Execute full project gate plan"])]])
        with mock.patch.object(ci,"gh_json",side_effect=service):
            checked=ci.check(self.root,sha,branch,"pull_request")
        self.assertEqual(checked["status"],"SUCCESS")
        with mock.patch.object(publication,"remote_head",return_value=self.base) as main_head, \
             mock.patch.object(handoff,"gh_json",return_value=live) as api:
            def check():
                return remote.qualify(self.root,p,PID,row,checked)
            result=check()
            self.assertEqual(result["qa"],"NOT_REQUIRED")
            self.assertIsNone(result["review_ref"])
            api.assert_called_once_with("api",f"repos/{p['repository']}/pulls/2")
            main_head.return_value=sha
            with self.assertRaises(c.Block):
                check()
            main_head.return_value=self.base
            for key,value in (("sha",self.base),("status","FAILURE"),("workflows",[])):
                with mock.patch.dict(checked,{key:value}),self.assertRaises(c.Block):
                    check()
            checked["workflows"][0]["basis"]="CONTROL_ONLY"
            with self.assertRaises(c.Block):
                check()

    def test_design_copy_guidance(self):
        self.ready(True)
        for language, omission, safeguard, settings in (
            ("es-CL", "Omite subtítulos", "nombres accesibles", "configurar los estados iniciales"),
            ("en", "Omit redundant subtitles", "accessible names", "configurable initial states"),
        ):
            with self.subTest(language=language), mock.patch.object(
                design, "profile", return_value=dict(design.profile(self.root), owner_language=language)
            ):
                prompt = design.prompt(self.root)
                self.assertIn("4.5:1", prompt)
                self.assertIn("decisiones internas" if language == "es-CL" else "internal decisions", prompt)
                self.assertIn(omission, prompt)
                self.assertIn(safeguard, prompt)
                self.assertIn(settings, prompt)
                self.assertIn("movimiento reducido" if language == "es-CL" else "reduced motion", prompt)
                self.assertIn("retorno del foco" if language == "es-CL" else "return focus", prompt)
                self.assertNotIn("ux-knowledge", prompt)

    def test_ui_db_export(self):
        self.ready(True)
        prompt=design.prompt(self.root)
        for word in ("ExampleUI","3.4","night","Day","typed","build"):
            self.assertIn(word,prompt)
        d=self.get("design")
        d["export"]["observed_stack"]["version"]="2"
        self.put("design",d)
        with self.assertRaises(c.Block):
            project.validate(self.root)

    def test_db_isolation(self):
        observation=dict(target="db-test",environment="TEST",disposable=True,separate_writer=True,
                         authorization="fixture",ownership_receipt="synthetic")
        for action in ("migrate","seed"):
            self.assertTrue(policy.operation(DB,observation,action,["test.posts"]))
            for tables in ([],["legacy.posts"],["unknown"]):
                with self.assertRaises(c.Block):
                    policy.operation(DB,observation,action,tables)
            with self.assertRaises(c.Block):
                policy.operation(DB,dict(observation,target="shared"),action,["test.posts"])
        with self.assertRaises(c.Block):
            policy.database(dict(DB,read_only=False))

    def test_private_console(self):
        self.init()
        self.put("delivery",{"services":{"SQL.TEST":{"fields":["USER","PASS"]},"SQL.LOCAL":{"fields":["USER"]}}})
        out=io.StringIO()
        with contextlib.redirect_stdout(out),mock.patch.object(sys.stdin,"isatty",return_value=True), \
             mock.patch.object(sys.stderr,"isatty",return_value=True), \
             mock.patch("getpass.getpass",side_effect=["synthetic","synthetic",KeyboardInterrupt,"","sample","sample"]):
            with self.assertRaises(c.Block):
                vault.wizard(self.root,"SQL.TEST",True)
            vault.wizard(self.root,"SQL.TEST",True)
        self.assertNotIn("synthetic",out.getvalue())
        self.assertEqual(vault.selected(self.root,"SQL.TEST"),dict(USER="synthetic",PASS="sample"))
        with self.assertRaises(KeyError):
            vault.selected(self.root,"SQL.LOCAL")
        with vault.locked(self.root),self.assertRaises(FileExistsError):
            with vault.locked(self.root):
                pass
        with self.assertRaises(c.Block):
            vault.valid("x\nINJECT=y")
        self.commit()
        self.git("add","-f","scr.env")
        for fn in (vault.guard,lambda r:c.fingerprint(r,PID),lambda r:remote.stage(r,PID)):
            with self.assertRaises(c.Block):
                fn(self.root)

    @unittest.skipIf(os.name=="nt","symlink privilege varies")
    def test_symlink(self):
        (self.root/"scr.env").symlink_to(self.root/".gitignore")
        with self.assertRaises(c.Block):
            self.init()

    def test_roles_versions(self):
        self.init()
        cfg=c.read(self.root,"opencode.json")
        self.assertEqual(cfg["default_agent"],"hh-orchestrator")
        for actor,agent in cfg["agents"].items():
            self.assertNotIn("model",agent)
            rules=cfg["permissions"]+agent["permissions"]
            self.assertTrue(any(r==dict(action="read",resource="scr.env*",effect="deny") for r in rules))
        with mock.patch("shutil.which",return_value="C:/Program Files/oc.cmd"), \
             mock.patch("subprocess.run",return_value=mock.Mock(returncode=0,stdout=b"v2.5.1\r\n",stderr=b"")) as call:
            self.assertEqual(doctor.probe(["opencode","--version"],r"\bv?[0-9]+\.[0-9]+\.[0-9]+\b",self.root)["observed"],"v2.5.1")
            self.assertNotIn("shell",call.call_args.kwargs)
            with self.assertRaises(c.Block):
                doctor.probe(["opencode","--version & extra"],"x",self.root)

    def test_economic_selection(self):
        p,q=self.ready()
        p["model_policy"]["paid"]=[dict(name="paid",roles=["reviewer"],authorization="explicit",budget_confirmed=True)]
        args=(p,"reviewer",["local","paid"])
        self.assertEqual(policy.model(*args)["tier"],"free")
        self.assertEqual(policy.model(*args,"QUOTA","local")["tier"],"paid")
        with self.assertRaises(c.Block):
            policy.model(*args,"NETWORK","local")
        p["model_policy"]["paid"][0]["authorization"]=None
        with self.assertRaises(c.Block):
            policy.model(*args,"QUOTA","local")
        self.assertEqual(policy.model(*args)["tier"],"free")

    def test_progress_and_rejection(self):
        p,q=self.ready()
        groups={g["id"]:g for g in self.get("roadmap")["groups"]}
        self.assertEqual(policy.progress(self.root,groups)["pmv"]["percent"],0)
        e=dict(packet_id=PID,packet_blob=self.git("rev-parse","HEAD:.harness/packets/"+PID+".json").decode().strip(),ci="SUCCESS",published_sha=self.base,integrated_sha="2"*40,tree="3"*40,base="4"*40,
               gates="REMOTE",qa="NOT_REQUIRED",risk=1,pr=7,verify_ref="fixture",integration_receipt=dict(
                   sha="2"*40,status="SUCCESS",event="push",branch="main",workflows=[
                       dict(workflow=k,status="SUCCESS",run_id=8,basis="EXECUTED") for k in p["ci"]["workflows"]]),
               ci_runs={k:dict(sha=self.base,basis="EXECUTED",status="SUCCESS",run_id=7) for k in p["ci"]["workflows"]})
        row=groups[PID]
        row.update(status="VERIFIED",evidence=e)
        project.verified_group(row,self.root)
        for key in ("requirements","depends_on"):
            with self.assertRaisesRegex(c.Block,"receipt does not cover"):
                project.verified_group(dict(row,**{key:row[key]+["EXTRA"]}),self.root)
        self.assertEqual(policy.progress(self.root,groups)["pmv"]["percent"],100)
        groups["G-002"]=dict(row,status="APPROVED",id="G-002")
        plans=self.get("milestones")
        plans["plans"].append(dict(version=2,reason="new feature",decision="D-002",owner_receipt="yes",pmv=[PID],total=list(groups)))
        self.put("milestones",plans)
        self.assertEqual(policy.progress(self.root,groups)["total"]["percent"],50)
        e["owner_acceptance"]=dict(decision="REJECTED",sha=self.base)
        with self.assertRaises(c.Block):
            project.verified_group(row,self.root)

    def test_two_adapters(self):
        self.ready()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(project_ci(self.root,True),0)
        node=shutil.which("node")
        if not node:
            self.skipTest("Node unavailable")
        self.write_text("app/check.js","require('node:assert').strictEqual(2+2,4);\n")
        reg=self.get("gates")
        reg["gates"][0]["argv"]=[node,"app/check.js"]
        self.put("gates",reg)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(project_ci(self.root,True),0)
            self.write_text("app/check.js","require('node:assert').strictEqual(2+2,5);\n")
            self.assertEqual(project_ci(self.root,True),1)

    def test_observation_and_bootstrap(self):
        self.assertEqual(context.route(self.root)["status"],"BASE_TEMPLATE")
        self.assertFalse((self.root/".harness/.run/audit.json").exists())
        audit.mark(self.root,"warm")
        audit.mark(self.root,"checked")
        self.assertFalse(audit.mark(self.root,"off")["active"])
        with self.assertRaises(c.Block):
            audit.mark(self.root,"review")

    def test_merge_receipt_and_wrong_parent(self):
        p,q=self.ready(level=3)
        self.git("switch","-c","hh/f-001")
        self.write_text("app/label.txt","Hello world\n")
        self.commit()
        sha=c.head(self.root)
        self.git("switch","main")
        self.git("merge","--no-ff","-m","merge","hh/f-001")
        merged=c.head(self.root)
        live=dict(merged=True,merge_commit_sha=merged,user=dict(login="dev"),
                  head=dict(ref="hh/f-001",sha=sha,repo=dict(full_name=p["repository"])),base=dict(ref="main"))
        def checked(root,ref,branch,event):
            return dict(status="SUCCESS",branch=branch,event=event,sha=ref,workflows=[
                dict(workflow=k,run_id=i+1,attempt=1,status="SUCCESS",basis="EXECUTED")
                for i,k in enumerate(p["ci"]["workflows"])])
        with mock.patch.object(ci,"check",side_effect=checked),mock.patch.object(publication,"remote_head",return_value=merged), \
             mock.patch.object(handoff,"gh_json",side_effect=lambda _,url:[] if "reviews?" in url else live):
            e=remote.integration(self.root,PID,7,self.base,sha)
            self.assertEqual(e["integrated_sha"],merged)
            row=dict(self.get("roadmap")["groups"][0],status="VERIFIED",evidence=e)
            project.verified_group(row,self.root)
            with self.assertRaises(c.Block):
                remote.integration(self.root,PID,7,sha,self.base)
            e["integration_receipt"]["workflows"][0]["basis"]="CONTROL_ONLY"
            with self.assertRaises(c.Block):
                project.verified_group(row,self.root)

    def test_control_mixed_unknown_and_overlap(self):
        p,q=self.ready()
        p["ci"]["control"]=dict(enabled=True,reviewed_basis="artifact comparison",paths=["docs/work/"])
        self.put("project",p)
        self.commit()
        base=c.head(self.root)
        self.write_text("docs/work/step.md","ready\n")
        self.commit()
        self.assertTrue(ci.control_only(self.root,base,"push"))
        self.assertFalse(ci.core_changed(self.root,base,"push"))
        self.write_text("app/label.txt","revision\n")
        self.commit()
        self.assertFalse(ci.control_only(self.root,base,"push"))
        self.write_text("unknown.cfg","x\n")
        self.commit()
        self.assertTrue(ci.core_changed(self.root,base,"push"))
        data=self.get("delivery")
        data["build_inputs"].append("docs/")
        self.put("delivery",data)
        with self.assertRaises(c.Block):
            project.validate(self.root)

    def test_bundle_covers_add_delete_and_dirty(self):
        self.ready()
        self.git("rm","app/model.py")
        self.write_text("app/new.py","value=3\n")
        self.commit()
        data=remote.bundle(self.root,self.base)
        self.assertEqual(data["changes"],["D\tapp/model.py","A\tapp/new.py"])
        self.write_text("app/label.txt","pending\n")
        self.assertTrue(remote.bundle(self.root,self.base)["dirty_excluded"])

    def test_no_direct_publication_or_false_suite(self):
        p,q=self.ready()
        self.put("project",dict(p,publication="AUTO_GIT"))
        with self.assertRaises(c.Block):
            c.profile(self.root)
        reg=self.get("gates")
        for args in (["echo","pass"],["test","--filter=X"]):
            reg["gates"][0]["argv"]=args
            self.put("gates",reg)
            with self.assertRaises(c.Block):
                gates.registry(self.root,p)

    def test_generated_entries_and_sharded_project(self):
        p,q=self.ready()
        for kind,index,key in (("requirements","requirements","items"),("groups","roadmap","groups")):
            rows=self.get(index)[key]
            for row in rows:
                self.put(kind+"/"+row["id"],row)
            self.put(index,{"schema":2,key:[row["id"] for row in rows]})
        self.commit()
        self.assertEqual(project.validate(self.root),"PROJECT_CONTRACTS_VALID")
        for file in ("opencode.json",".harness/delivery.json",".harness/milestones.json",
                     "docs/project/ARCHITECTURE.md","scr.env"):
            self.assertTrue((self.root/file).is_file())
        self.assertNotIn("scr.env",c.source_names(self.root))
        packet=self.get("packets/"+PID)
        packet["status"]="DRAFT"
        self.put("packets/"+PID,packet)
        with self.assertRaises(c.Block):
            project.validate(self.root)

    def test_v1_generated_adapter_and_pr_default(self):
        self.assertEqual(context.route(self.root)["status"],"BASE_TEMPLATE")
        project.init(self.root,name="fixture",repository="example/product",branch="main",
                     ui="none",database=False,opencode_major=1)
        v1=c.read(self.root,"opencode.json")
        self.assertEqual(v1["permission"]["read"]["scr.env*"],"deny")
        self.assertEqual(v1["agent"]["hh-orchestrator"]["permission"]["edit"]["harness/**"],"deny")
        self.assertEqual(self.get("project")["publication"],"PR")

    def test_explicit_retirement_preserves_old_packet(self):
        _,q=self.ready()
        row=self.get("roadmap")["groups"][0]
        prior=dict(q,requirements=["R-001","R-002"])
        req=self.get("requirements")
        req["items"].append(dict(id="R-002",status="DEFERRED",scope_decision="D-001"))
        self.put("requirements",req)
        self.put("decisions",dict(schema=1,items=[dict(id="D-001",status="APPROVED",actor="OWNER",
                 receipt="fixture",observed_at="today",reason="later",affected_requirements=["R-002"],
                 changes={"R-002":"DEFERRED"})]))
        policy.accepted_scope(self.root,row,prior)
        req["items"][-1]["status"]="CANCELLED"
        self.put("requirements",req)
        with self.assertRaisesRegex(c.Block,"does not authorize"):
            policy.accepted_scope(self.root,row,prior)

    def test_backend_discovery_and_persisted_effect(self):
        p,_=self.ready()
        registry=gates.registry(self.root,p)
        server=registry["G-TEST"]
        server["covers"]=["test","contract"]
        with self.assertRaisesRegex(c.Block,"server test suite"):
            gates.applicable(registry,p,"BACKEND",ci=True)
        server["covers"].append("backend")
        plan=gates.applicable(registry,p,"BACKEND",ci=True)
        self.assertEqual(len(plan),1)
        case="""import unittest, sqlite3
class Reserve(unittest.TestCase):
    def test_final_place(self):
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.execute('create table seat (id integer unique)')
        db.execute('insert into seat values (1)')
        with self.assertRaises(sqlite3.IntegrityError):
            db.execute('insert into seat values (1)')
        db.commit()
        self.assertEqual(db.execute('select count(*) from seat').fetchone()[0], 1)
"""
        for expected,source in [("FAIL",case.replace("unique","")),("PASS",case)]:
            self.write_text("app/tests/test_reserve.py",source)
            result,tail=gates.execute(self.root,plan[0])
            self.assertEqual(result["status"],expected,tail)
            if expected=="FAIL":
                self.assertIn("test_final_place",tail)

    def test_closed_or_ambiguous_topic_never_reopens(self):
        p,_=self.ready()
        for rows in ([dict(state="closed")],[{},{}]):
            with mock.patch.object(handoff,"gh_json",return_value=rows) as api,self.assertRaises(c.Block):
                publication.ensure_pr(self.root,p,PID,self.base,"hh/f-001")
            api.assert_called_once()
            self.assertIn("state=all",api.call_args.args[-1])

    def test_complete_successful_relay_without_local_proof(self):
        p,q=self.ready()
        origin=self.root.parent/("relay-"+self.root.name+".git")
        self.addCleanup(lambda:shutil.rmtree(origin,ignore_errors=True))
        subprocess.run(["git","init","--bare",str(origin)],capture_output=True,check=True)
        self.git("remote","add","origin",str(origin))
        self.git("push","origin","main")
        comments=[{"id":1,"body":handoff.dispatch_header(PID,self.base)}]
        prs=[]
        def github(*args):
            if "pulls?" in args[-1]:
                return prs
            if "POST" in args and args[3].endswith("/pulls"):
                prs.append(dict(number=3,state="open",head=dict(sha=publication.remote_head(self.root,"hh/f-001"),
                    ref="hh/f-001",repo=dict(full_name=p["repository"])),base=dict(ref="main",sha=self.base)))
                return prs[-1]
            if "POST" in args:
                data=dict(id=2,body=args[-1][5:])
                comments.append(data)
                return data
            if "reviews?" in args[-1]:
                return []
            return prs[0]
        def success(root,sha,branch,event,timeout):
            return dict(status="SUCCESS",sha=sha,branch=branch,event=event,workflows=[
                dict(workflow=k,run_id=i+1,attempt=1,status="SUCCESS",basis="EXECUTED")
                for i,k in enumerate(p["ci"]["workflows"])])
        with mock.patch.object(publication,"origin_check"), \
             mock.patch.object(handoff,"live_comments",return_value=(self.get("state"),comments)), \
             mock.patch.object(handoff,"gh_json",side_effect=github),mock.patch.object(ci,"wait",side_effect=success), \
             mock.patch.object(gates,"execute",side_effect=AssertionError):
            handoff.live(self.root,"OC",True)
            self.write_text("app/label.txt","Hello world\n")
            with mock.patch.object(publication,"ensure_pr",side_effect=RuntimeError("interrupted")):
                with self.assertRaisesRegex(RuntimeError,"interrupted"):
                    publication.publish(self.root,PID)
            published=c.head(self.root)
            clone=self.root.parent/("clone-"+self.root.name)
            self.addCleanup(lambda:shutil.rmtree(clone,ignore_errors=True))
            subprocess.run(["git","clone","--branch","main","--single-branch",str(origin),str(clone)],
                           check=True,capture_output=True)
            self.assertEqual(handoff.live(clone,"OC",True)["head"],published)
            note="Backend findings — R-001 / last place / one persisted allocation"
            with mock.patch.object(ci,"wait",return_value=dict(status="PENDING")):
                with mock.patch.object(sys,"stdin",io.StringIO(note)),contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(main(["deliver",PID,"--body-file","-"],root=clone),2)
            self.assertEqual(handoff.live(clone,"OC",True)["pr"],3)
            self.assertEqual(delivery.deliver(clone,PID,None)["status"],"POSTED")
            self.assertEqual(len(prs),1)
            self.assertEqual(c.head(clone),self.base)
            self.assertFalse(c.changed_names(clone))
            self.assertIn(note,comments[-1]["body"])
            self.assertEqual(handoff.latest_record(comments)["head"],published)
            self.assertEqual(delivery.deliver(clone,PID,None)["status"],"ALREADY_POSTED")
            self.assertEqual(delivery.deliver(self.root,PID,"done")["status"],"ALREADY_POSTED")
        # ARCH records the approved criterion once, leaving an open question out of acceptance.
        ref="docs/project/architecture/backend/"+PID+".md"
        finding=comments[-1]["body"].splitlines()[-1]
        self.assertIn("one persisted allocation",finding)
        self.write_text(ref,"Status: APPROVED\nReady: "+finding+"\nPending decision: waitlist?\n")
        q.update(architecture_refs=[ref],acceptance=["one persisted allocation"])
        self.put("packets/"+PID,q)
        self.commit()
        _,approved,_=project.packet(self.root,PID,execution=False)
        work=handoff.claim_work(approved)
        self.assertEqual(work["architecture_refs"],[ref])
        self.assertNotIn("waitlist",str(work))
        self.assertIn(ref,context.route(self.root,"OC")["read_now"])
        self.assertEqual(len(comments),2)
        self.assertIn("NOT_REQUIRED",comments[-1]["body"])
        self.assertNotIn("GATES_PASS",comments[-1]["body"])
        self.assertEqual(publication.remote_head(self.root,"main"),self.base)
