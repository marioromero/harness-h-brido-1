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
                 actors=dict(ARCH=["architect"],OC=["dev"]),reviewers=["qa"],critical_gates=["G-TEST"],
                 integration=dict(mode="OWNER_ONLY",evidence="fixture"),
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

    def test_batch_literal_and_extra_change(self):
        self.ready(level=0)
        self.write_text("app/label.txt","Hello world\n")
        with mock.patch.object(gates,"execute",side_effect=AssertionError):
            self.assertEqual(remote.literal_check(self.root,PID)["status"],"EDITED_ONLY")
            result=remote.stage(self.root,PID)
        self.assertEqual((result["risk"],result["objectives"],result["review_required"]),(0,2,False))
        self.assertNotIn("docs/project/ARCHITECTURE.md",context.route(self.root,"OC")["read_now"])
        self.write_text("app/label.txt","Hello world!\n")
        with self.assertRaises(c.Block):
            remote.stage(self.root,PID)

    def test_risk_cannot_be_lowered(self):
        self.ready()
        self.write_text("app/flag.py","authorize = False\n")
        r=remote.stage(self.root,PID)
        self.assertEqual(r["risk"],3)
        self.assertTrue(r["review_required"])
        p=self.get("project")
        p["critical_gates"]=[]
        self.put("project",p)
        self.commit()
        self.write_text("app/auth/flag.py","flag = 0\n")
        with self.assertRaises(c.Block):
            remote.stage(self.root,PID)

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
            with mock.patch.object(ci,"wait",return_value=dict(status="FAILURE",workflows=[dict(product_gate_failed=True)])):
                self.assertEqual(delivery.deliver(self.root,PID,"test",0)["technical_failures"],1)
            self.write_text("app/model.py","x=3\n")
            fixed=publication.publish(self.root,PID)
            self.assertNotEqual(fixed["head"],first["publication"]["head"])
            self.assertEqual(publication.remote_head(self.root,"main"),self.base)
            self.assertEqual(publication.remote_head(self.root,fixed["branch"]),fixed["head"])
            self.assertEqual(publication.publish(self.root,PID)["head"],fixed["head"])

    def test_remote_ci_and_review(self):
        p,q=self.ready(level=3)
        sha="1"*40
        branch="hh/f-001"
        row=dict(branch=branch,head=sha,base=self.base,pr=2,review_required=True)
        live=dict(state="open",user=dict(login="dev"),head=dict(ref=branch,sha=sha,repo=dict(full_name=p["repository"])),
                  base=dict(ref="main",sha=self.base))
        review=dict(id=7,state="APPROVED",user=dict(login="qa"),commit_id=sha)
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
             mock.patch.object(handoff,"gh_json",side_effect=lambda _,url:[review] if "reviews?" in url else live):
            def check():
                return remote.qualify(self.root,p,PID,row,checked)
            self.assertEqual(check()["review_ref"],7)
            for key,value in (("user",dict(login="dev")),("commit_id",self.base),("state","CHANGES_REQUESTED")):
                with mock.patch.dict(review,{key:value}),self.assertRaises(c.Block):
                    check()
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
        e=dict(packet_id=PID,ci="SUCCESS",published_sha=self.base,integrated_sha="2"*40,tree="3"*40,base="4"*40,
               gates="REMOTE",qa="NOT_REQUIRED",risk=1,pr=7,verify_ref="fixture",integration_receipt="checked",
               ci_runs={k:dict(sha=self.base,basis="EXECUTED",status="SUCCESS",run_id=7) for k in p["ci"]["workflows"]})
        row=groups[PID]
        row.update(status="VERIFIED",evidence=e)
        project.verified_group(row,self.root)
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
