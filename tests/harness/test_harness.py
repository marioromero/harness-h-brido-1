from __future__ import annotations

import contextlib
import datetime as dt
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from harness import common as c, project as p, gates as g, proof, impact, handoff, design as ds, context as ctx, ci, publication
from harness.__main__ import main

ROOT=Path(__file__).resolve().parents[2]
SHA="a"*40


class Fixture(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        shutil.copytree(ROOT/"templates",self.root/"templates")
        self.write_text(".gitignore","scr.env*\n.harness/.run/\n__pycache__/\n*.pyc\n")
        shutil.copyfile(ROOT/".gitattributes", self.root/".gitattributes")
        self.git("init","-q")
        self.git("config","core.autocrlf","false")
        self.git("config","user.name","Synthetic QA")
        self.git("config","user.email","qa@example.invalid")

    def git(self,*args):
        return subprocess.run(["git","-C",str(self.root),*args],check=True,capture_output=True).stdout

    def write_text(self,name,text):
        path=self.root/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(text,encoding="utf-8")
        return path

    def put(self,name,value):
        return c.write(self.root,".harness/"+name+".json",value)

    def get(self,name):
        return c.read(self.root,".harness/"+name+".json")

    def init(self,ui="none"):
        p.init(self.root,name="Synthetic product",repository="example/product",branch="main",
               ui=ui,database=False,opencode_major=2)

    def commit(self):
        self.git("add",".")
        self.git("commit","-qm","synthetic fixture")

    def gate(self,gid="G-TEST",argv=None,covers=("test",),stages=("FRONTEND","BACKEND","INTEGRATION")):
        return {"id":gid,"argv":argv or [sys.executable,"-m","unittest","discover","-s","app/tests"],
                "covers":list(covers),"stages":list(stages),"mandatory":True,
                "full_suite":"test" in covers,"ci":True,"timeout_s":60,"cwd":".","env":{}}

    def ready(self,ui="none"):
        self.init(ui)
        profile=self.get("project")
        # Original 1.2 publication and evidence compatibility fixtures.
        profile.pop("frontend_mode", None)  # also the basis of pre-3.3 upgrades
        profile.update(schema=1,publication="AUTO_GIT")
        profile["phase_paths"]={x:["app/","tests/"] for x in c.PHASES}
        profile["runtime_probes"]=[{"id":"PYTHON","argv":[sys.executable,"--version"],"pattern":"Python [0-9.]+"}]
        if ui!="none":
            profile["required_categories"]["FRONTEND"]=["contract"]
            profile["phase_forbidden_paths"]["FRONTEND"]=["app/backend/"]
            profile["shared_phase_paths_basis"]="Synthetic shared app directory; real backend excluded."
        self.put("project",profile)
        for name in c.DOCS:
            self.write_text("docs/project/"+name+".md","# Synthetic\nStatus: APPROVED\n\nApproved fixture.\n")
        readiness=self.get("readiness")
        for key in c.CHECKS:
            readiness["checks"][key]={"status":"PASS","actor":"ARCH","evidence":"synthetic fixture","observed_at":"2026-12-09"}
        self.put("readiness",readiness)
        self.put("requirements",{"schema":1,"items":[{"id":"R-001","description":"Synthetic workflow","status":"APPROVED",
                    "source":"fixture","acceptance":["one complete scenario"],"ui":ui!="none","backend":True}]})
        group={"id":"F-001","title":"First group","stage":"FRONTEND" if ui!="none" else "BACKEND",
               "requirements":["R-001"],"depends_on":[],"visual_required":ui!="none","status":"APPROVED"}
        groups=[group]
        commands=[self.gate(covers=("test","contract","backend") if ui!="none" else ("test","backend"))]
        if ui!="none":
            groups.append(dict(group,id="B-001",stage="BACKEND",depends_on=["F-001"],visual_required=False,status="PLANNED"))
            groups.append(dict(group,id="I-001",stage="INTEGRATION",depends_on=["B-001"],visual_required=True,status="PLANNED"))
            commands.append(self.gate("G-BUILD",[sys.executable,"-m","compileall","-q","app"],("build",)))
            src=self.write_text("app/kit.css","body { color: #123; }\n")
            self.put("design",{"status":"APPROVED","triage":{"status":"APPROVED","actor":"OWNER","receipt":"fixture","observed_at":"2026-12-09",
                "visual_direction":"minimal","audience_devices":"desktop","interaction_density":"simple","accessibility":"keyboard",
                "styling":"plain CSS","frontend_target":"HTML","rationale":"few controls","controls":["button"],"gallery_structure":"one page",
                "tokens_direction":"neutral, readable, accessible focus",
                "branding":{"display_name":"Synthetic UI","identity_direction":"quiet minimal","typography":"system sans",
                    "palette":{"primary":"#123456","background":"#FFFFFF","text":"#111111"},
                    "logo":{"mode":"WORDMARK","text":"Synthetic UI","usage":"header text","rationale":"simple product"}}, "control_details":{"button":{"description":"semantic button","states":["default","focus","disabled"]}},
                "dependencies":[],"export_strategy":"portable CSS"},"approval":{"actor":"OWNER","sha":SHA,"receipt":"fixture",
                "observed_at":"2026-12-09"},"gallery":"/kit","required_controls":["button"],"tokens":["app/kit.css"],
                "sources":[{"path":"app/kit.css","sha256":ds.source_digest(src)}],
                "components":[{"id":"button","source":"app/kit.css","variants":["default"],"gallery_locator":"button"}]})
        self.put("roadmap",{"schema":1,"groups":groups})
        self.put("gates",{"schema":1,"status":"APPROVED","gates":commands})
        self.put("state",{"schema":1,"status":"ACTIVE","phase":group["stage"],"active_packet":"F-001","issue":1,
                          "next_actor":"OC","last_consumed":None})
        packet={"id":"F-001","title":"Synthetic","status":"APPROVED","stage":group["stage"],"approval_basis":"fixture",
                "requirements":["R-001"],"depends_on":[],"allowed_paths":["app/","tests/"],"acceptance":["workflow"],
                "gate_ids":[],"file_checks":[],"visual_scenarios":["complete workflow"] if ui!="none" else [],
                "publication":"AUTO_GIT","ui_scope":"PRESERVE" if ui!="none" else "NONE"}
        self.put("packets/F-001",packet)
        self.write_text(".github/workflows/project-ci.yml","name: fixture\n")
        self.write_text("app/tests/test_example.py","import unittest\nclass TestExample(unittest.TestCase):\n    def test_real(self): self.assertEqual(2+2,4)\n")
        self.write_text("app/model.py","value = 1\n")
        self.commit()

    def verified(self,row,visual=False):
        evidence={"published_sha":SHA,"gates":"GATES_PASS","qa":"APROBADO","ci":"SUCCESS",
                  "ci_runs":[1,2],"review_ref":"review","verify_ref":"verify"}
        if visual:
            evidence["packet_id"]=row["id"]
            evidence["packet_blob"]=self.git("rev-parse","HEAD:.harness/packets/"+row["id"]+".json").decode().strip()
            evidence["published_sha"]=c.head(self.root)
            evidence["owner_acceptance"]={"actor":"OWNER","decision":"ACCEPTED","sha":evidence["published_sha"],
                   "receipt":"owner said yes","observed_at":"2026-12-09","scenarios":["complete workflow"]}
        return dict(row,status="VERIFIED",evidence=evidence)

    def test_scaffold_is_draft_and_never_overwrites(self):
        self.init()
        self.assertEqual(self.get("state")["phase"],"ONBOARDING")
        self.assertEqual(self.get("design")["status"],"NOT_APPLICABLE")
        self.init()
        with self.assertRaises(c.Block):
            p.readiness(self.root)
        (self.root/"docs/project/PRODUCT.md").write_text("preserve",encoding="utf-8")
        with self.assertRaises(c.Block):
            self.init()
        self.assertEqual((self.root/"docs/project/PRODUCT.md").read_text(),"preserve")

    def test_headless_and_scope(self):
        self.ready()
        profile,packet,registry=p.packet(self.root,"F-001")
        self.assertEqual(packet["stage"],"BACKEND")
        self.write_text("app/model.py","value = 2\n")
        self.assertEqual(p.scope(self.root,"F-001",packet),["app/model.py"])
        self.write_text("unrelated.txt","not approved")
        with self.assertRaises(c.Block):
            p.packet(self.root,"F-001")
        (self.root/"unrelated.txt").unlink()
        self.write_text("AGENTS.md","modified")
        with self.assertRaises(c.Block):
            p.packet(self.root,"F-001")

    def test_front_first_and_owner_barrier(self):
        self.ready("web")
        profile,req,groups,registry=p.readiness(self.root)
        with self.assertRaises(c.Block):
            p.phase_barrier(groups,"BACKEND")
        with self.assertRaises(c.Block):
            p.verified_group(self.verified(groups["F-001"]))
        groups["F-001"]=self.verified(groups["F-001"],True)
        p.phase_barrier(groups,"BACKEND")
        with self.assertRaises(c.Block):
            p.phase_barrier(groups,"INTEGRATION")
        groups["B-001"]=self.verified(groups["B-001"])
        p.phase_barrier(groups,"INTEGRATION")
        self.root.joinpath("app/kit.css").write_bytes(b"body { color: #123; }\r\n")
        p.readiness(self.root)
        self.write_text("app/kit.css","changed kit")
        with self.assertRaises(c.Block):
            p.readiness(self.root)

    def test_design_triage_and_frontend_exclusion_are_blocking(self):
        self.ready("web")
        design=self.get("design")
        original=design["triage"]
        self.assertIn("PLANTILLA MAESTRA",ds.prompt(self.root))
        self.assertIn("Ninguna librería adicional",ds.prompt(self.root))
        self.assertIn("plain CSS",ds.prompt(self.root))
        design["triage"]=None
        self.put("design",design)
        with self.assertRaisesRegex(c.Block,"design triage"):
            ds.prompt(self.root)
        with self.assertRaisesRegex(c.Block,"design triage"):
            p.readiness(self.root)
        design["triage"]=original
        self.put("design",design)
        profile=self.get("project")
        profile["phase_forbidden_paths"]["FRONTEND"]=["app/backend/","app/persistence/"]
        self.put("project",profile)
        self.commit()
        self.write_text("app/backend/real.py","not approved in frontend")
        with self.assertRaisesRegex(c.Block,"forbidden in FRONTEND"):
            p.packet(self.root,"F-001")

    def test_design_brief_checks_base_pair_without_rounding(self):
        self.ready("web")
        design = self.get("design")
        palette = design["triage"]["branding"]["palette"]
        for bg, fg, valid in (("#FFFFFF", "#FFFFFF", False), ("#FFFFFF", "#777777", False),
                              ("#767676", "#FFFFFF", True), ("#000000", "#FFFFFF", True)):
            palette.update(background=bg, text=fg)
            self.put("design", design)
            if valid:
                self.assertIn(fg, ds.prompt(self.root))
            else:
                with self.assertRaisesRegex(c.Block, "contrast"):
                    ds.prompt(self.root)

    def test_branding_must_precede_figma_and_logo_asset_is_bound(self):
        self.ready("web")
        design=self.get("design")
        brand=design["triage"]["branding"]
        self.assertIn("#123456",ds.prompt(self.root))
        self.assertIn("marca tipográfica aprobada: Synthetic UI",ds.prompt(self.root))
        saved=design["triage"].pop("branding")
        self.put("design",design)
        with self.assertRaisesRegex(c.Block,"brand identity"):
            ds.prompt(self.root)
        design["triage"]["branding"]=saved
        saved["palette"]["primary"]="blue"
        self.put("design",design)
        with self.assertRaisesRegex(c.Block,"palette"):
            ds.prompt(self.root)
        saved["palette"]["primary"]="#123456"
        logo=self.write_text("app/logo.svg",'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><rect width="10" height="10"/></svg>')
        asset={"path":"app/logo.svg","sha256":ds.source_digest(logo),"provenance":"synthetic fixture, owner approved"}
        saved["logo"]={"mode":"ASSET","rationale":"approved brand mark","usage":"header, preserve proportions","assets":[asset]}
        self.put("design",design)
        self.assertIn("app/logo.svg",ds.prompt(self.root))
        with self.assertRaisesRegex(c.Block,"logo not included"):
            p.readiness(self.root)
        design["sources"].append({"path":asset["path"],"sha256":asset["sha256"]})
        self.put("design",design)
        p.readiness(self.root)
        logo.write_text("changed",encoding="utf-8")
        with self.assertRaisesRegex(c.Block,"logo asset missing or changed"):
            ds.prompt(self.root)
        saved["logo"]={"mode":"NONE","rationale":"no visual mark needed"}
        self.put("design",design)
        self.assertIn("No generes logotipo",ds.prompt(self.root))

    def test_context_routing_uses_current_state_and_only_changed_instructions(self):
        self.init()
        route=ctx.route(self.root)
        self.assertEqual(route["first_incomplete"],"repository")
        self.assertIn("docs/harness/BOOTSTRAP.md",route["read_now"])
        # Use a separate temporary fixture for an initialized active project.
        # The scaffold is idempotent and ready() populates the DRAFT records.
        self.ready()
        self.write_text("AGENTS.md","binding contract")
        self.write_text("docs/harness/EXECUTION.md","execution instructions")
        self.write_text("docs/harness/QUALITY.md","quality instructions")
        self.write_text("docs/harness/HANDOFF.md","handoff protocol")
        self.commit()
        sha=c.head(self.root)
        first=ctx.route(self.root,"OC")
        self.assertIn("AGENTS.md",first["read_now"])
        self.assertNotIn("docs/harness/BOOTSTRAP.md",first["read_now"])
        self.assertEqual(first["requirements"],["R-001"])
        second=ctx.route(self.root,"OC",sha,first["read_now"])
        self.assertIn("AGENTS.md",second["reuse_if_retained"])
        self.assertIn(".harness/state.json",second["read_now"])
        self.assertIn(".harness/packets/F-001.json",second["read_now"])
        self.assertNotIn("docs/harness/QUALITY.md",first["read_now"])
        self.write_text("docs/harness/EXECUTION.md","updated instructions")
        self.commit()
        third=ctx.route(self.root,"OC",sha,first["read_now"])
        self.assertIn("docs/harness/EXECUTION.md",third["read_now"])
        self.assertIn("AGENTS.md",third["reuse_if_retained"])
        self.assertEqual(ctx.lookup(self.root,"requirement","R-001")["id"],"R-001")
        with self.assertRaises(c.Block):
            ctx.lookup(self.root,"requirement","R-999")
        fallback=ctx.route(self.root,"OC","f"*40)
        self.assertFalse(fallback["reuse_if_retained"])
        self.assertFalse(ctx.route(self.root,"OC",sha)["reuse_if_retained"])

    def test_validate_blocks_malformed_active_state_and_packet(self):
        self.ready()
        self.assertEqual(p.validate(self.root),"PROJECT_CONTRACTS_VALID")
        state=self.get("state")
        for field,bad in (("phase","BACKNED"),("status","ACTIVO"),("next_actor","NADIE")):
            invalid=dict(state,**{field:bad})
            self.put("state",invalid)
            with self.assertRaises(c.Block):
                p.validate(self.root)
        self.put("state",state)
        path=self.root/".harness/packets/F-001.json"
        path.unlink()
        with self.assertRaises(c.Block):
            p.validate(self.root)

    def test_adapter_does_not_inherit_application_environment(self):
        env={"PATH":"toolchain","DATABASE_URL":"production-marker","APP_ENV":"production","JAVA_HOME":"sdk"}
        actual=g.adapter_env({"inherit_env":["JAVA_HOME"],"env":{"APP_ENV":"testing"}},env)
        self.assertEqual(actual,{"PATH":"toolchain","JAVA_HOME":"sdk","APP_ENV":"testing","CI":"true"})

    def test_generated_output_diagnostic_and_disabled_reuse(self):
        self.ready()
        original=proof.execute
        def generate(root,gate,**kwargs):
            result=original(root,gate,**kwargs)
            if gate["id"]=="G-TEST":
                self.write_text("coverage/lcov.info","generated")
            return result
        with mock.patch.object(proof,"execute",side_effect=generate),contextlib.redirect_stdout(io.StringIO()) as output:
            report=proof.verify(self.root,"F-001",True)
        self.assertEqual(report["verdict"],"GATES_FAIL")
        self.assertIn("coverage/lcov.info",report["reason"])
        self.assertIn("REUSE_OFF",output.getvalue())

    def test_sharded_records_and_scope_change_without_bypassing_front_first(self):
        from harness.records import records
        self.ready("web")
        req=self.get("requirements")["items"][0]
        groups=self.get("roadmap")["groups"]
        self.put("requirements",{"schema":2,"items":["R-001"]})
        self.put("requirements/R-001",req)
        self.put("roadmap",{"schema":2,"groups":[r["id"] for r in groups]})
        for row in groups:
            self.put("groups/"+row["id"],row)
        p.readiness(self.root)
        self.assertEqual(ctx.lookup(self.root,"group","F-001")["status"],"APPROVED")
        roadmap_hash=c.hash_file(self.root/".harness/roadmap.json")
        row=self.verified(groups[0],True)
        evidence=row.pop("evidence")
        evidence["group_id"]="F-001"
        ref="docs/work/evidence/F-001/ACCEPTANCE.json"
        c.write(self.root,ref,evidence)
        row["evidence_ref"]=ref
        self.put("groups/F-001",row)
        self.assertEqual(roadmap_hash,c.hash_file(self.root/".harness/roadmap.json"))
        profile,requirements,updated,gates=p.readiness(self.root)
        p.phase_barrier(updated,"BACKEND",self.root)
        # Retirement cannot silently bypass dependency or owner approval.
        self.put("groups/F-001",dict(row,status="DEFERRED",scope_decision="D-001"))
        with self.assertRaises((c.Block,OSError)):
            p.readiness(self.root)
        self.put("decisions",{"schema":2,"items":["D-001"]})
        self.put("decisions/D-001",{"id":"D-001","status":"APPROVED","actor":"OWNER","receipt":"owner changed scope",
                 "observed_at":"2026-12-09","reason":"defer all affected work","affected_requirements":["R-001"],
                 "affected_groups":["F-001","B-001","I-001"],
                 "changes":{"R-001":"DEFERRED","F-001":"DEFERRED","B-001":"DEFERRED","I-001":"DEFERRED"}})
        with self.assertRaises(c.Block):
            p.readiness(self.root)
        self.put("requirements/R-001",dict(req,status="DEFERRED",scope_decision="D-001"))
        for old in groups[1:]:
            self.put("groups/"+old["id"],dict(old,status="DEFERRED",scope_decision="D-001"))
        profile,requirements,updated,gates=p.readiness(self.root)
        p.phase_barrier(updated,"BACKEND",self.root)
        self.assertEqual(ctx.lookup(self.root,"decision","D-001")["actor"],"OWNER")
        self.assertTrue((self.root/ref).is_file())

    def test_design_extension_does_not_repeat_brand_triage(self):
        self.ready("web")
        design=self.get("design")
        original=json.dumps(design["triage"],sort_keys=True)
        source=self.write_text("app/dialog.css",".dialog { padding: 1rem; }")
        design["required_controls"].append("dialog")
        design["components"].append({"id":"dialog","source":"app/dialog.css","variants":["default"],"gallery_locator":"dialog"})
        design["sources"].append({"path":"app/dialog.css","sha256":ds.source_digest(source)})
        self.put("design",design)
        with self.assertRaisesRegex(c.Block,"design extension"):
            p.readiness(self.root)
        design["extensions"]=[{"status":"APPROVED","actor":"ARCH","receipt":"reviewed extension",
                               "observed_at":"2026-12-09","reason":"needed reusable control",
                               "preserves_brand":True,"preserves_existing_controls":True,"controls":["dialog"]}]
        self.put("design",design)
        p.readiness(self.root)
        self.assertEqual(original,json.dumps(self.get("design")["triage"],sort_keys=True))

    def test_permissions_preserve_global_workflow_rules(self):
        import fnmatch
        config=c.read(self.root,"templates/opencode-v2.json")
        def effect(actor,action,resource):
            rules=config["permissions"]+config["agents"][actor]["permissions"]
            matches=[r["effect"] for r in rules if r["action"]==action and fnmatch.fnmatchcase(resource,r["resource"])]
            return matches[-1] if matches else None
        for actor in ("hh-implementer","hh-orchestrator"):
            self.assertEqual(effect(actor,"shell","git reset --hard"),"deny")
            self.assertEqual(effect(actor,"shell","git clean -fd"),"deny")
            self.assertEqual(effect(actor,"shell","git stash"),"deny")
            self.assertEqual(effect(actor,"shell","git push origin main"),"deny")
            self.assertEqual(effect(actor,"shell","npm test"),"allow")
        self.assertEqual(effect("hh-implementer","read",".env"),"deny")
        self.assertEqual(effect("hh-implementer","read",".env.example"),"allow")
        for path in ("START-HERE.md",".gitignore",".gitattributes","tests/harness/test.py","docs/work/evidence/A/x.json"):
            self.assertEqual(effect("hh-implementer","edit",path),"deny")
        self.assertEqual(effect("hh-reviewer","shell","python -m harness proof F-001"),"allow")

    def test_review_binding_and_deterministic_staging(self):
        self.ready()
        self.write_text("app/model.py","value = 2\n")
        with contextlib.redirect_stdout(io.StringIO()):
            report=proof.verify(self.root,"F-001")
        response={"packet":"F-001","run":report["run"],"reviewer":"hh-reviewer",
                  "verdict":"APPROVED","checked":["workflow"],"observed_at":"2026-12-09"}
        with self.assertRaises(c.Block):
            proof.bind_review(self.root,"F-001",dict(response,run="other"))
        self.assertEqual(proof.bind_review(self.root,"F-001",response)["status"],"APPROVED")
        result=proof.stage_publication(self.root,"F-001")
        self.assertEqual(result["status"],"PUBLISH_READY")
        self.assertIn("app/model.py",result["paths"])

    def test_real_git_publication_recovers_after_commit_without_reexecution(self):
        self.ready()
        self.git("branch","-M","main")
        remote=self.root.parent/("hh-remote-"+self.root.name+".git")
        self.addCleanup(lambda: shutil.rmtree(remote,ignore_errors=True))
        subprocess.run(["git","init","--bare",str(remote)],check=True,capture_output=True)
        self.git("remote","add","origin",str(remote))
        self.git("push","origin","main")
        base=c.head(self.root)
        task={"id":123,"body":f"HH1|i=001|src=ARCH|dst=OC|kind=TASK|re=-|id=F-001|base={base}|ref=.harness/packets/F-001.json"}
        with mock.patch.object(handoff,"live_comments",return_value=(self.get("state"),[task])), \
             mock.patch.object(publication,"origin_check"):
            self.assertEqual(handoff.live(self.root,"OC",True)["status"],"PENDING")
            self.assertEqual(handoff.live(self.root,"OC",True)["status"],"RESUME_PENDING")
            self.write_text("app/model.py","value = 2\n")
            self.assertEqual(publication.recover(self.root,"F-001")["status"],"RESUME_WORKTREE")
            with contextlib.redirect_stdout(io.StringIO()):
                report=proof.verify(self.root,"F-001")
            proof.bind_review(self.root,"F-001",{"packet":"F-001","run":report["run"],"reviewer":"hh-reviewer",
                "verdict":"APPROVED","checked":["workflow"],"observed_at":"2026-12-09"})
            original=publication.git
            def interrupt(root,*args,**kwargs):
                if args[0]=="push":
                    raise c.Block("simulated connection interruption")
                return original(root,*args,**kwargs)
            with mock.patch.object(publication,"git",side_effect=interrupt):
                with self.assertRaisesRegex(c.Block,"simulated connection"):
                    publication.publish(self.root,"F-001")
            committed=c.head(self.root)
            self.assertNotEqual(committed,base)
            self.assertEqual(publication.recover(self.root,"F-001")["status"],"COMMITTED_LOCAL")
            result=publication.publish(self.root,"F-001")
            self.assertEqual(result["status"],"PUBLISHED")
            self.assertEqual(result["head"],committed)
            self.assertEqual(publication.remote_head(self.root,"main"),committed)
            self.assertEqual(publication.publish(self.root,"F-001")["head"],committed)
            self.assertEqual(self.git("rev-list","--count",base+"..HEAD").decode().strip(),"1")

    def test_exact_ci_and_core_classification(self):
        self.ready()
        sha=c.head(self.root)
        self.write_text("app/model.py","value = 9\n")
        self.commit()
        newer=c.head(self.root)
        self.assertFalse(ci.core_changed(self.root,sha,"push"))
        self.assertTrue(ci.core_changed(self.root,"0"*40,"push"))
        self.write_text("AGENTS.md","changed core")
        self.commit()
        self.assertTrue(ci.core_changed(self.root,newer,"push"))
        exact=c.head(self.root)
        def api(*args):
            endpoint=args[-1]
            if "/workflows/" in endpoint:
                workflow=endpoint.split("/workflows/")[1].split("/runs?")[0]
                rid=1 if workflow=="harness.yml" else 2
                return {"workflow_runs":[{"id":rid,"head_sha":exact,"head_branch":"main","event":"push",
                    "path":".github/workflows/"+workflow,"run_number":1,"status":"completed","conclusion":"success"},
                    {"id":rid+10,"head_sha":"c"*40,"head_branch":"main","event":"push","path":".github/workflows/"+workflow,
                    "run_number":9,"status":"completed","conclusion":"success"}]}
            job="Validate project contracts" if "/runs/1/" in endpoint else "Full project gates"
            step=job if job=="Validate project contracts" else "Execute full project gate plan"
            return {"jobs":[{"name":job,"conclusion":"success","steps":[{"name":step,"conclusion":"success"}]}]}
        with mock.patch.object(ci,"gh_json",side_effect=api):
            result=ci.check(self.root,exact)
            self.assertEqual(result["status"],"SUCCESS")
            self.assertEqual([r["run_id"] for r in result["workflows"]],[1,2])
            self.assertEqual(ci.check(self.root,"d"*40)["status"],"PENDING")

    def test_ci_executes_packet_specific_typed_checks(self):
        from harness.__main__ import project_ci
        self.ready()
        q=self.get("packets/F-001")
        q["file_checks"]=[{"id":"G-EXTRA","path":"app/model.py","operation":"contains",
                           "literals":["not present"],"mandatory":True}]
        self.put("packets/F-001",q)
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(project_ci(self.root,packet_specific=True),1)
        self.assertIn("G-EXTRA FAIL",output.getvalue())
        self.assertIn("G-TEST NOT_RUN",output.getvalue())

    def test_template_marker_and_language_are_data_not_fixed_project(self):
        c.write(self.root,".harness-base",{"kind":"TEMPLATE","repository":"example/renamed-base"})
        with self.assertRaises(c.Block):
            p.init(self.root,name="No",repository="example/renamed-base",branch="main",ui="none",database=False,opencode_major=2)
        p.init(self.root,name="New",repository="example/new-project",branch="main",ui="none",
               database=False,opencode_major=2,owner_language="en")
        self.assertEqual(self.get("project")["owner_language"],"en")

    def test_control_dispatch_is_not_product_ci(self):
        self.ready()
        profile=self.get("project")
        profile["ci"]["control"]={"enabled":True,"reviewed_basis":"fixture has no control-file dependencies","paths":[".harness/packets/"]}
        self.put("project",profile)
        self.commit()
        base=c.head(self.root)
        packet=self.get("packets/F-001")
        packet["file_checks"]=[{"id":"G-NEW","path":"app/future.astro","operation":"exists","mandatory":True}]
        self.put("packets/F-001",packet)
        self.commit()
        self.assertTrue(ci.control_only(self.root,base,"push"))
        self.assertFalse(ci.control_only(self.root,base,"workflow_dispatch"))
        base=c.head(self.root)
        self.write_text("app/future.astro","created")
        self.commit()
        self.assertFalse(ci.control_only(self.root,base,"push"))
        base=c.head(self.root)
        profile=self.get("project")
        profile["toolchain_env"]=["TZ"]
        self.put("project",profile)
        self.commit()
        self.assertFalse(ci.control_only(self.root,base,"push"))

    def test_gate_diagnostics_and_timeout(self):
        self.ready()
        gate=self.gate(argv=[sys.executable,"-c","import sys; print('SyntaxError: Unexpected token'); sys.exit(1)"])
        code,_,tail=g.run_command(self.root,gate)
        self.assertEqual(code,1)
        self.assertIn("Unexpected token",tail)
        self.assertEqual(c.diagnostic("https://user:pass@example.com/x"),"https://[redacted]@example.com/x")
        gate["argv"]=[sys.executable,"-c","import sys; assert sys.stdin.read() == ''"]
        self.assertEqual(g.run_command(self.root,gate)[0],0)
        gate["argv"]=[sys.executable,"-c","import time; time.sleep(10)"]
        gate["timeout_s"]=1
        self.assertEqual(g.run_command(self.root,gate)[0],124)

    def test_kit_change_allowed_only_for_visual_packet(self):
        self.ready("web")
        q=self.get("packets/F-001")
        q["design_changes"]=["app/kit.css"]
        q["components"]=["button"]
        self.put("packets/F-001",q)
        self.commit()
        self.write_text("app/kit.css","new visual variant")
        p.packet(self.root,"F-001")
        with self.assertRaises(c.Block):
            p.readiness(self.root)

    def test_correction_limit_survives_new_packet(self):
        self.ready()
        for i in range(3):
            proof.record_failure(self.root,"F-001",str(i),"QA")
        with self.assertRaisesRegex(c.Block,"three technical failures"):
            proof.verify(self.root,"F-001")

    def test_hh1_bad_comment_does_not_poison_chain(self):
        task=handoff.dispatch_header("F-001",SHA)
        rows=[{"id":1,"body":task},{"id":2,"body":"HH1|bad"},
              {"id":3,"body":task}]
        rec=handoff.latest_record(rows)
        reply=handoff.header(rec,"BLOCK")
        rows.append({"id":4,"body":reply})
        self.assertEqual(handoff.latest_record(rows)["i"],"002")
        self.assertIn("i=003",handoff.dispatch_header("F-002",SHA,handoff.latest_record(rows)))

    def test_setup_baseline_and_real_publication_without_ready(self):
        from harness import setup
        self.ready()
        self.put("state",{"schema":1,"phase":"ONBOARDING","status":"ONBOARDING","active_packet":None,
                 "issue":None,"next_actor":"ARCH","last_consumed":None})
        self.put("setup",{"id":"SETUP-001","status":"APPROVED","approval_basis":"fixture setup","issue":7,
                 "allowed_paths":["app/"," .gitignore".strip()],"commands":[],"publication":"AUTO_GIT"})
        self.commit()
        self.git("branch","-M","main")
        remote=self.root.parent/("setup-"+self.root.name+".git")
        self.addCleanup(lambda: shutil.rmtree(remote,ignore_errors=True))
        subprocess.run(["git","init","--bare",str(remote)],check=True,capture_output=True)
        self.git("remote","add","origin",str(remote))
        self.git("push","origin","main")
        self.write_text("app/setup.txt","synthetic setup")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(setup.verify(self.root)["status"],"SETUP_BASELINE_PASS")
        with mock.patch.object(publication,"origin_check"):
            result=setup.publish(self.root)
            self.assertEqual(result["status"],"SETUP_PUBLISHED")
            self.assertEqual(setup.publish(self.root)["head"],result["head"])
        self.assertEqual(self.get("state")["phase"],"ONBOARDING")

    def test_legitimate_credentials_module_and_generic_source(self):
        self.ready()
        path=self.write_text("app/credentials/login.astro","synthetic component")
        self.write_text("app/credentials/public.key","public test fixture")
        p.packet(self.root,"F-001")
        self.assertTrue(c.fingerprint(self.root,"F-001")["digest"])
        gate=g.typed_check({"id":"G-GENERIC","path":"app/credentials/login.astro","operation":"contains",
                           "literals":["synthetic"],"mandatory":True})
        self.assertTrue(g.file_check(self.root,gate))
        self.assertEqual(ds.source_digest(path),c.hash_bytes(b"synthetic component"))

    def test_git_symlink_identity_without_following_target(self):
        self.ready()
        link=self.root/"app"/"alias"
        try:
            link.symlink_to("model.py")
        except (OSError,NotImplementedError):
            self.skipTest("symlink unavailable on runner")
        before=c.fingerprint(self.root,"F-001")
        blob=c.changed_blobs(self.root,["app/alias"])["app/alias"]
        self.assertEqual(blob["mode"],"120000")
        self.git("add","app/alias")
        self.assertEqual(c.index_entries(self.root)["app/alias"],blob)
        self.assertEqual(c.fingerprint(self.root,"F-001"),before)

    def test_planned_component_must_exist_at_verify_not_dispatch(self):
        self.ready("web")
        q=self.get("packets/F-001")
        q["design_changes"]=["app/new-control.astro"]
        q["components"]=["button","select"]
        q["new_components"]=[{"id":"select","source":"app/new-control.astro","variants":["default"],"gallery_locator":"select"}]
        self.put("packets/F-001",q)
        self.commit()
        profile,q,registry=p.packet(self.root,"F-001")
        gate=next(x for x in g.plan_for_packet(self.root,profile,q,registry) if x["id"]=="HH-DESIGN-1")
        self.assertFalse(g.file_check(self.root,gate))
        self.write_text("app/new-control.astro","select")
        self.assertTrue(g.file_check(self.root,gate))

    def test_disjoint_carry_preserves_work_and_requires_new_proof(self):
        from harness import doctor
        self.ready()
        self.git("branch","-M","main")
        base=c.head(self.root)
        remote=self.root.parent/("carry-"+self.root.name+".git")
        other=self.root.parent/("arch-"+self.root.name)
        self.addCleanup(lambda: shutil.rmtree(remote,ignore_errors=True))
        self.addCleanup(lambda: shutil.rmtree(other,ignore_errors=True))
        subprocess.run(["git","init","--bare",str(remote)],check=True,capture_output=True)
        self.git("remote","add","origin",str(remote))
        self.git("push","origin","main")
        subprocess.run(["git","clone","-b","main",str(remote),str(other)],check=True,capture_output=True)
        c.git(other,"config","user.name","ARCH")
        c.git(other,"config","user.email","arch@example.invalid")
        task={"id":11,"body":handoff.dispatch_header("F-001",base)}
        with mock.patch.object(handoff,"live_comments",return_value=(self.get("state"),[task])):
            handoff.live(self.root,"OC",True)
        self.write_text("app/model.py","value = 77\n")
        q=self.get("packets/F-001")
        c.write(other,".harness/packets/F-002.json",dict(q,id="F-002",group_id="F-001"))
        c.write(other,".harness/state.json",dict(self.get("state"),active_packet="F-002",last_consumed="002"))
        (other/".gitignore").write_text("scr.env*\n.harness/.run/\n__pycache__/\n*.pyc\n/coverage/\n",encoding="utf-8")
        c.git(other,"add",".")
        c.git(other,"commit","-m","approved setup correction")
        c.git(other,"push","origin","main")
        new=c.head(other)
        reply={"id":12,"body":handoff.header(handoff.parse(task["body"]),"BLOCK")}
        correction={"id":13,"body":handoff.dispatch_header("F-002",new,handoff.parse(reply["body"]))}
        comments=[task,reply,correction]
        with mock.patch.object(publication,"origin_check"),mock.patch.object(handoff,"live_comments",return_value=(self.get("state"),comments)):
            result=doctor.sync(self.root,carry=True)
        self.assertTrue(result["carried"])
        self.assertEqual(c.head(self.root),new)
        self.assertIn("77",(self.root/"app/model.py").read_text())
        with mock.patch.object(handoff,"live_comments",return_value=(self.get("state"),comments)):
            self.assertEqual(handoff.live(self.root,"OC",True)["status"],"PENDING")
        with contextlib.redirect_stdout(io.StringIO()):
            report=proof.verify(self.root,"F-002")
        self.assertEqual(report["candidate"]["head"],new)

    def test_pr_branch_continues_corrected_packet_before_merge(self):
        from harness import doctor
        self.ready()
        profile=self.get("project")
        profile["publication"]="PR"
        self.put("project",profile)
        q=self.get("packets/F-001")
        q["publication"]="PR"
        self.put("packets/F-001",q)
        self.commit()
        self.git("branch","-M","main")
        base=c.head(self.root)
        remote=self.root.parent/("pr-"+self.root.name+".git")
        other=self.root.parent/("pr-arch-"+self.root.name)
        self.addCleanup(lambda: shutil.rmtree(remote,ignore_errors=True))
        self.addCleanup(lambda: shutil.rmtree(other,ignore_errors=True))
        subprocess.run(["git","init","--bare",str(remote)],check=True,capture_output=True)
        self.git("remote","add","origin",str(remote))
        self.git("push","origin","main")
        task={"id":1,"body":handoff.dispatch_header("F-001",base)}
        def reviewed(pid):
            with contextlib.redirect_stdout(io.StringIO()):
                report=proof.verify(self.root,pid)
            proof.bind_review(self.root,pid,{"packet":pid,"run":report["run"],"reviewer":"hh-reviewer",
                "verdict":"APPROVED","checked":["workflow"],"observed_at":"2026-12-09"})
        with mock.patch.object(publication,"origin_check"),mock.patch.object(publication,"ensure_pr",return_value=7),mock.patch.object(handoff,"live_comments",return_value=(self.get("state"),[task])):
            handoff.live(self.root,"OC",True)
            self.write_text("app/model.py","value = 2\n")
            reviewed("F-001")
            first=publication.publish(self.root,"F-001")
            self.assertEqual(first["branch"],"hh/f-001")
            self.assertEqual(handoff.live(self.root,"OC",True)["status"],"PUBLISHED")
        subprocess.run(["git","clone","-b","hh/f-001",str(remote),str(other)],check=True,capture_output=True)
        c.git(other,"config","user.name","ARCH")
        c.git(other,"config","user.email","arch@example.invalid")
        c.write(other,".harness/packets/F-002.json",dict(q,id="F-002",group_id="F-001"))
        c.write(other,".harness/state.json",dict(self.get("state"),active_packet="F-002",last_consumed="002"))
        c.git(other,"add",".")
        c.git(other,"commit","-m","correct CI on same PR")
        c.git(other,"push","origin","hh/f-001")
        new=c.head(other)
        reply={"id":2,"body":handoff.header(handoff.parse(task["body"]),"BLOCK")}
        correction={"id":3,"body":handoff.dispatch_header("F-002",new,handoff.parse(reply["body"]))}
        with mock.patch.object(publication,"origin_check"),mock.patch.object(publication,"ensure_pr",return_value=7):
            self.assertEqual(doctor.sync(self.root)["head"],new)
            with mock.patch.object(handoff,"live_comments",return_value=(self.get("state"),[task,reply,correction])):
                handoff.live(self.root,"OC",True)
                self.write_text("app/model.py","value = 3\n")
                reviewed("F-002")
                second=publication.publish(self.root,"F-002")
        self.assertEqual(second["branch"],first["branch"])
        self.assertEqual(second["pr"],first["pr"])
        self.assertEqual(publication.remote_head(self.root,"main"),base)
        self.assertEqual(publication.remote_head(self.root,"hh/f-001"),second["head"])

    def test_config_dispatch_full_baseline_not_future_file_check(self):
        from harness.__main__ import project_ci
        import os
        self.ready()
        base=c.head(self.root)
        q=self.get("packets/F-001")
        q["file_checks"]=[{"id":"G-FUTURE","path":"app/new.astro","operation":"exists","mandatory":True}]
        self.put("packets/F-001",q)
        self.commit()
        with contextlib.redirect_stdout(io.StringIO()):
            # Use the temporary repository's base, independent of the hosting workflow.
            for event in ("pull_request","push"):
                with self.subTest(event=event), mock.patch.dict(os.environ,GITHUB_EVENT_NAME=event,HH_BEFORE=base):
                    self.assertEqual(project_ci(self.root),0)
                    os.environ["HH_BEFORE"]=""
                    self.assertEqual(project_ci(self.root),1)
            with mock.patch.dict(os.environ,GITHUB_EVENT_NAME="workflow_dispatch",HH_BEFORE=""):
                self.assertEqual(project_ci(self.root),0)
            self.assertEqual(project_ci(self.root,packet_specific=True),1)

    def test_merge_reuse_requires_equal_tree_and_original_full_execution(self):
        self.ready()
        profile=self.get("project")
        profile["publication"]="PR"
        self.assertFalse(profile["ci"]["reuse_pr_merge"])
        profile["ci"]["reuse_pr_merge"]=True
        profile["ci"]["pr_merge_reviewed_basis"]="fixture is independent of commit, branch, event and runtime inputs"
        self.put("project",profile)
        self.commit()
        self.git("branch","-M","main")
        base=c.head(self.root)
        self.git("switch","-c","hh/f-001")
        self.write_text("app/model.py","value = 20\n")
        self.commit()
        candidate=c.head(self.root)
        self.git("switch","main")
        self.git("merge","--no-ff","hh/f-001","-m","exact tree merge")
        merged=c.head(self.root)
        def api(*args):
            endpoint=args[-1]
            if "/commits/" in endpoint:
                return [{"merged_at":"2026-12-09T00:00:00Z","merge_commit_sha":merged,
                         "head":{"sha":candidate,"ref":"hh/f-001","repo":{"full_name":"example/product"}},
                         "base":{"ref":"main"}}]
            if "/workflows/" in endpoint:
                return {"workflow_runs":[{"id":7,"head_sha":candidate,"head_branch":"hh/f-001","event":"pull_request",
                    "path":".github/workflows/project-ci.yml","status":"completed","conclusion":"success"}]}
            return {"jobs":[{"name":"Full project gates","conclusion":"success",
                     "steps":[{"name":"Execute full project gate plan","conclusion":"success"}]}]}
        with mock.patch.object(ci,"gh_json",side_effect=api):
            disabled=dict(profile,ci=dict(profile["ci"],reuse_pr_merge=False))
            unreviewed=dict(profile,ci=dict(profile["ci"],pr_merge_reviewed_basis=""))
            self.assertIsNone(ci.merge_source(self.root,disabled,merged,"push","refs/heads/main"))
            self.assertIsNone(ci.merge_source(self.root,unreviewed,merged,"push","refs/heads/main"))
            result=ci.merge_source(self.root,profile,merged,"push","refs/heads/main")
            self.assertEqual(result["run"],7)
            self.assertIsNone(ci.merge_source(self.root,profile,merged,"pull_request","refs/heads/main"))
        def skipped(*args):
            if "/jobs?" in args[-1]:
                return {"jobs":[{"name":"Full project gates","conclusion":"success",
                        "steps":[{"name":"Execute full project gate plan","conclusion":"skipped"}]}]}
            return api(*args)
        with mock.patch.object(ci,"gh_json",side_effect=skipped):
            self.assertIsNone(ci.merge_source(self.root,profile,merged,"push","refs/heads/main"))

    def test_delivery_pending_and_duplicate_without_reimplementation(self):
        from harness import delivery
        self.ready()
        base=c.head(self.root)
        task={"id":1,"body":handoff.dispatch_header("F-001",base)}
        observed={"status":"PUBLISHED","head":"b"*40,"base":base,"branch":"main","ci_event":"push"}
        checked={"sha":"b"*40,"branch":"main","status":"PENDING"}
        with mock.patch.object(handoff,"live_comments",return_value=(self.get("state"),[task])), \
             mock.patch.object(publication,"publish",return_value=observed), \
             mock.patch.object(ci,"wait",return_value=checked):
            self.assertEqual(delivery.deliver(self.root,"F-001","preview")["status"],"CI_PENDING")
        result={"id":2,"body":handoff.header(handoff.parse(task["body"]),"RESULT","b"*40)}
        with mock.patch.object(handoff,"live_comments",return_value=(self.get("state"),[task,result])), \
             mock.patch.object(publication,"publish") as publication_call:
            self.assertEqual(delivery.deliver(self.root,"F-001","preview")["status"],"ALREADY_POSTED")
            publication_call.assert_not_called()

    def test_control_proof_is_not_product_proof(self):
        self.ready()
        sha=c.head(self.root)
        def api(*args):
            endpoint=args[-1]
            if "/workflows/" in endpoint:
                workflow=endpoint.split("/workflows/")[1].split("/runs?")[0]
                return {"workflow_runs":[{"id":1 if workflow=="harness.yml" else 2,
                    "head_sha":sha,"head_branch":"main","event":"push","path":".github/workflows/"+workflow,
                    "status":"completed","conclusion":"success"}]}
            if "/runs/1/" in endpoint:
                return {"jobs":[{"name":"Validate project contracts","conclusion":"success",
                                 "steps":[{"name":"Validate project contracts","conclusion":"success"}]}]}
            return {"jobs":[{"name":"Full project gates","conclusion":"success","steps":[
                {"name":"Classify product changes","conclusion":"success"},
                {"name":"Validate control transition","conclusion":"success"},
                {"name":"Execute full project gate plan","conclusion":"skipped"}]}]}
        with mock.patch.object(ci,"gh_json",side_effect=api):
            self.assertEqual(ci.check(self.root,sha)["status"],"FAILURE")
            self.assertEqual(ci.check(self.root,sha,allow_control=True)["status"],"SUCCESS")

    def test_gate_timeout_terminates_child_process(self):
        import time
        self.ready()
        marker=self.root/"child-finished"
        code="import time; from pathlib import Path; time.sleep(2); Path("+repr(str(marker))+").write_text('orphan')"
        parent="import subprocess,sys,time; subprocess.Popen([sys.executable,'-c',"+repr(code)+"]); time.sleep(20)"
        gate=self.gate(argv=[sys.executable,"-c",parent])
        gate["timeout_s"]=1
        self.assertEqual(g.run_command(self.root,gate)[0],124)
        time.sleep(2.5)
        self.assertFalse(marker.exists(),"timed-out gate left a running descendant")

    def test_document_consuming_project_runs_full_ci_unless_paths_reviewed(self):
        from harness.__main__ import project_ci
        self.ready()
        profile=self.get("project")
        profile["ci"]["control"]={"enabled":True,"reviewed_basis":"only packets independent",
                                 "paths":[".harness/packets/"]}
        self.put("project",profile)
        self.write_text("docs/project/DOMAIN.md","# Contract\nStatus: APPROVED\nexpected")
        self.write_text("app/tests/test_example.py",
                        "import unittest\nfrom pathlib import Path\nclass TestDoc(unittest.TestCase):\n"
                        "    def test_contract(self): self.assertIn('expected',Path('docs/project/DOMAIN.md').read_text())\n")
        self.commit()
        before=c.head(self.root)
        self.write_text("docs/project/DOMAIN.md","# Contract\nStatus: APPROVED\nchanged")
        self.commit()
        self.assertFalse(ci.control_only(self.root,before,"push"))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(project_ci(self.root),1)
        before=c.head(self.root)
        q=self.get("packets/F-001")
        q["title"]="administrative edit"
        self.put("packets/F-001",q)
        self.commit()
        self.assertTrue(ci.control_only(self.root,before,"push"))
        # Missing review or an overly broad path cannot opt out of tests.
        for policy in ({},{"enabled":True,"reviewed_basis":"","paths":[".harness/packets/"]},
                       {"enabled":True,"reviewed_basis":"fixture","paths":["app/"]}):
            profile["ci"]["control"]=policy
            self.put("project",profile)
            self.assertFalse(ci.control_only(self.root,before,"push"))

    def test_packet_ci_classifies_actual_changes_not_old_verify_file(self):
        from harness.__main__ import project_ci
        self.ready()
        q=self.get("packets/F-001")
        q["file_checks"]=[{"id":"G-FUTURE","path":"app/future.astro","operation":"exists","mandatory":True}]
        self.put("packets/F-001",q)
        self.commit()
        state=self.get("state")
        self.assertFalse(ci.packet_checks_required(self.root,state))
        before=c.head(self.root)
        self.write_text("app/model.py","value = 42\n")
        self.commit()
        self.assertTrue(ci.packet_checks_required(self.root,state,before,"push"))
        self.assertTrue(ci.packet_checks_required(self.root,state,"","pull_request"))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(project_ci(self.root),1)
        before=c.head(self.root)
        self.write_text("docs/work/evidence/F-001/VERIFY.json","{}")
        self.commit()
        self.assertTrue(ci.packet_checks_required(self.root,state,before,"push"))
        self.put("state",dict(state,last_consumed="002"))
        self.commit()
        self.assertFalse(ci.packet_checks_required(self.root,self.get("state")))
        self.assertTrue(ci.packet_checks_required(self.root,state,"0"*40,"push"))

    def test_tracked_link_disables_exact_reuse_without_blocking_full_gates(self):
        self.ready()
        profile=self.get("project")
        profile["reuse"]={"enabled":True,"reviewed_basis":"fixture","isolated_environment":True,
                          "markers":["app/tests/test_example.py"],"ttl_seconds":7200}
        self.put("project",profile)
        self.git("config","core.symlinks","false")
        self.write_text("app/alias","model.py")
        self.git("add",".")
        blob=self.git("hash-object","app/alias").decode().strip()
        self.git("update-index","--add","--cacheinfo","120000,"+blob+",app/alias")
        self.git("commit","-m","tracked link")
        with contextlib.redirect_stdout(io.StringIO()) as output:
            first=proof.verify(self.root,"F-001",True)
            second=proof.verify(self.root,"F-001",True)
        self.assertIn("linked inputs require fresh gate execution",output.getvalue())
        self.assertEqual(first["verdict"],"GATES_PASS")
        self.assertEqual(second["verdict"],"GATES_PASS")
        self.assertNotEqual(first["run"],second["run"])

    def test_external_untracked_link_cannot_reuse_changed_target(self):
        self.ready()
        profile=self.get("project")
        profile["reuse"]={"enabled":True,"reviewed_basis":"fixture","isolated_environment":True,
                          "markers":["app/tests/test_example.py"],"ttl_seconds":7200}
        self.put("project",profile)
        with tempfile.TemporaryDirectory() as outside:
            target=Path(outside)/"input.txt"
            target.write_text("good",encoding="utf-8")
            link=self.root/"app"/"external-input"
            try:
                link.symlink_to(target)
            except (OSError,NotImplementedError):
                self.skipTest("symlink unavailable on runner")
            self.write_text("app/tests/test_example.py",
                            "import unittest\nfrom pathlib import Path\nclass TestInput(unittest.TestCase):\n"
                            "    def test_input(self): self.assertEqual(Path('app/external-input').read_text(),'good')\n")
            # Commit just the policy and test; leave link untracked.
            self.git("add",".harness/project.json","app/tests/test_example.py")
            self.git("commit","-m","test external input")
            with contextlib.redirect_stdout(io.StringIO()):
                first=proof.verify(self.root,"F-001",True)
                target.write_text("bad",encoding="utf-8")
                second=proof.verify(self.root,"F-001",True)
            self.assertEqual(first["verdict"],"GATES_PASS")
            self.assertEqual(second["verdict"],"GATES_FAIL")
            self.assertNotEqual(first["run"],second["run"])

    def test_architecture_rules_selectively_loaded_and_approved(self):
        self.ready()
        self.write_text("docs/project/architecture/backend.md","# Backend rules\nStatus: APPROVED\nUse domain services.\n")
        self.write_text("docs/project/architecture/unrelated.md","# Other rules\nStatus: APPROVED\nUnrelated.\n")
        q=self.get("packets/F-001")
        q["architecture_refs"]=["docs/project/architecture/backend.md"]
        self.put("packets/F-001",q)
        self.commit()
        sha=c.head(self.root)
        first=ctx.route(self.root,"OC")
        self.assertIn("docs/project/ARCHITECTURE.md",first["read_now"])
        self.assertIn(q["architecture_refs"][0],first["read_now"])
        self.assertNotIn("docs/project/architecture/unrelated.md",first["read_now"])
        p.packet(self.root,"F-001")
        second=ctx.route(self.root,"OC",sha,first["read_now"])
        self.assertIn(q["architecture_refs"][0],second["reuse_if_retained"])
        self.write_text(q["architecture_refs"][0],"# Backend\nStatus: APPROVED\nRevised rule.\n")
        self.commit()
        third=ctx.route(self.root,"OC",sha,first["read_now"])
        self.assertIn(q["architecture_refs"][0],third["read_now"])
        self.assertIn("docs/project/ARCHITECTURE.md",third["reuse_if_retained"])
        self.write_text(q["architecture_refs"][0],"# Backend\nStatus: DRAFT\n")
        with self.assertRaisesRegex(c.Block,"architecture rules not approved"):
            p.packet(self.root,"F-001")

    def test_deleted_renamed_and_already_staged_candidate_publication(self):
        self.ready()
        for name in ("app/remove.py","app/rename.py","app/staged.py"):
            self.write_text(name,"value = 2\n")
        self.commit()
        (self.root/"app/remove.py").unlink()
        (self.root/"app/rename.py").rename(self.root/"app/renamed.py")
        self.git("rm","app/staged.py")
        original=c.fingerprint(self.root,"F-001")
        with contextlib.redirect_stdout(io.StringIO()):
            report=proof.verify(self.root,"F-001")
        proof.bind_review(self.root,"F-001",{"packet":"F-001","run":report["run"],"reviewer":"hh-reviewer",
            "verdict":"APPROVED","checked":["workflow"],"observed_at":"2026-12-09"})
        self.assertEqual(proof.stage_publication(self.root,"F-001")["status"],"PUBLISH_READY")
        self.assertEqual(c.fingerprint(self.root,"F-001"),original)
        self.assertIsNone(report["blobs"]["app/remove.py"])
        self.assertIsNone(report["blobs"]["app/rename.py"])
        self.assertIsNone(report["blobs"]["app/staged.py"])
        self.commit()
        publication.committed_evidence(self.root,"F-001",c.head(self.root),report["candidate"]["head"])

    def test_visual_receipt_covers_exact_published_packet_scenarios(self):
        self.ready("web")
        q=self.get("packets/F-001")
        q["visual_scenarios"]=["complete workflow","error recovery"]
        self.put("packets/F-001",q)
        self.commit()
        row=self.verified(self.get("roadmap")["groups"][0],True)
        with self.assertRaisesRegex(c.Block,"every required scenario"):
            p.verified_group(row,self.root)
        row["evidence"]["owner_acceptance"]["scenarios"].append("error recovery")
        p.verified_group(row,self.root)
        q["visual_scenarios"]=["different later scope"]
        self.put("packets/F-001",q)
        with self.assertRaisesRegex(c.Block,"source changed"):
            p.verified_group(row,self.root)

    def test_front_first_requires_actual_path_exclusions(self):
        self.ready("web")
        profile=self.get("project")
        profile["phase_forbidden_paths"]["FRONTEND"]=[]
        self.put("project",profile)
        with self.assertRaisesRegex(c.Block,"backend/persistence exclusions"):
            p.readiness(self.root)
        profile["phase_forbidden_paths"]["FRONTEND"]=["app/backend/"]
        profile.pop("shared_phase_paths_basis")
        self.put("project",profile)
        with self.assertRaisesRegex(c.Block,"documented separation"):
            p.readiness(self.root)

    def test_correction_same_group_and_review_coverage(self):
        self.ready()
        q=self.get("packets/F-001")
        task={"id":1,"body":handoff.dispatch_header("F-001",c.head(self.root))}
        self.put("packets/F-002",dict(q,id="F-002",group_id="F-001"))
        handoff.validate_lineage(self.root,[task],"F-002")
        self.put("packets/F-002",dict(q,id="F-002",group_id="OTHER-001"))
        with self.assertRaisesRegex(c.Block,"cannot change group"):
            handoff.validate_lineage(self.root,[task],"F-002")
        with self.assertRaisesRegex(c.Block,"all packet acceptance"):
            proof.check_review_criteria(q,{"verdict":"APPROVED","checked":["unrelated"]})

    def test_synthetic_environment_names_and_diagnostic_detail(self):
        self.ready()
        self.assertEqual(c.redact("AssertionError: token: expected 'abc' got 'abd'"),"AssertionError: token: expected 'abc' got 'abd'")
        self.assertNotIn("fixture-value",c.redact("JWT_SECRET=fixture-value"))
        gates=self.get("gates")
        gates["gates"][0]["env"]={"JWT_SECRET":"synthetic-test-only"}
        self.put("gates",gates)
        self.assertEqual(g.registry(self.root,self.get("project"))["G-TEST"]["env"]["JWT_SECRET"],"synthetic-test-only")
        g.valid_argv(["dotenv","-e",".env.test","--","test"])

    def test_git_ssh_alias_is_explicit_without_changing_repo_identity(self):
        self.assertEqual(c.repo_name("git@github-work:o/r.git",["github-work"]),"o/r")
        self.assertEqual(c.repo_name("https://user@github.com/o/r.git"),"o/r")
        with self.assertRaises(c.Block):
            c.repo_name("git@unrelated:o/r.git")

    def test_budget_survives_issue_change_and_clean_local_cache(self):
        self.ready()
        for i in range(3):
            proof.record_failure(self.root,"F-001",str(i),"QA")
        snap=proof.correction_snapshot(self.root,"F-001")
        state=self.get("state")
        self.put("state",dict(state,issue=77))
        self.assertEqual(proof.correction_snapshot(self.root,"F-001"),snap)
        # The next atomic ARCH transition records the snapshot in the group.
        roadmap=self.get("roadmap")
        roadmap["groups"][0]["correction_budget"]=snap
        self.put("roadmap",roadmap)
        self.commit()
        shutil.rmtree(self.root/".harness/.run")
        self.assertEqual(proof.correction_snapshot(self.root,"F-001"),snap)
        with self.assertRaisesRegex(c.Block,"three technical failures"):
            proof.verify(self.root,"F-001")

    def test_budget_recovers_from_existing_reply_and_environment_not_counted(self):
        self.ready()
        task=handoff.dispatch_header("F-001",c.head(self.root))
        reply=handoff.header(handoff.parse(task),"BLOCK")
        snap={"group":"F-001","epoch":0,"failures":["F-001:old:QA"]}
        rows=[{"id":1,"body":task},{"id":2,"body":reply+"\n\nHH1-BUDGET "+json.dumps(snap)}]
        self.assertEqual(proof.restore_correction_budget(self.root,"F-001",rows),snap)
        gate=self.get("gates")
        gate["gates"][0]["argv"]=["missing-harness-fixture-executable"]
        self.put("gates",gate)
        self.commit()
        with contextlib.redirect_stdout(io.StringIO()):
            report=proof.verify(self.root,"F-001")
        self.assertEqual(report["verdict"],"GATES_FAIL")
        self.assertEqual(proof.correction_snapshot(self.root,"F-001"),snap)

    def test_resume_indicates_review_then_delivery_without_gate_reexecution(self):
        self.ready()
        self.write_text("app/model.py","value = 2\n")
        with contextlib.redirect_stdout(io.StringIO()):
            report=proof.verify(self.root,"F-001")
        self.assertEqual(proof.resume_step(self.root,"F-001"),"REVIEW")
        proof.bind_review(self.root,"F-001",{"packet":"F-001","run":report["run"],"reviewer":"hh-reviewer",
            "verdict":"APPROVED","checked":["workflow"],"observed_at":"2026-12-09"})
        self.assertEqual(proof.resume_step(self.root,"F-001"),"DELIVER")
        self.write_text("app/model.py","value = 3\n")
        self.assertEqual(proof.resume_step(self.root,"F-001"),"IMPLEMENT_OR_VERIFY")

    def test_cli_configured_reuse_and_onboarding_context_routes(self):
        self.ready()
        profile=self.get("project")
        profile["reuse"]={"enabled":True,"reviewed_basis":"fixture","isolated_environment":True,
                          "markers":["app/tests/test_example.py"],"ttl_seconds":7200}
        self.put("project",profile)
        self.commit()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["verify","F-001"],root=self.root),0)
            first=c.read(self.root,proof.local("F-001","latest.json"))
            self.assertEqual(main(["verify","F-001"],root=self.root),0)
        self.assertEqual(c.read(self.root,proof.local("F-001","latest.json"))["run"],first["run"])
        for check in ("architecture","local_toolchain","local_baseline"):
            self.assertIn("SETUP.md",ctx.ONBOARDING_DOCS[check])
        for check in ("architecture","design"):
            self.assertIn("DATA-SCHEMAS.md",ctx.ONBOARDING_DOCS[check])
        for docs in ctx.ONBOARDING_DOCS.values():
            for name in docs:
                self.assertTrue((ROOT/"docs/harness"/name).is_file(),name)

    def test_prune_only_exact_durable_successful_proof_duplicates(self):
        self.ready()
        self.write_text("app/model.py","value = 2\n")
        with contextlib.redirect_stdout(io.StringIO()):
            report=proof.verify(self.root,"F-001")
        proof.bind_review(self.root,"F-001",{"packet":"F-001","run":report["run"],"reviewer":"hh-reviewer",
            "verdict":"APPROVED","checked":["workflow"],"observed_at":"2026-12-09"})
        proof.stage_publication(self.root,"F-001")
        self.commit()
        with self.assertRaises(c.Block):
            proof.prune_published(self.root,"F-001")
        roadmap=self.get("roadmap")
        roadmap["groups"][0]=self.verified(roadmap["groups"][0])
        self.put("roadmap",roadmap)
        self.put("state",dict(self.get("state"),phase="COMPLETE",status="COMPLETE",active_packet=None,issue=None))
        self.commit()
        diagnostic=self.write_text(".harness/.run/F-001/diagnostics-old.json","old failure")
        result=proof.prune_published(self.root,"F-001")
        self.assertEqual(len(result["removed"]),3)
        self.assertTrue(diagnostic.is_file())
        self.assertTrue((self.root/"docs/work/evidence/F-001/VERIFY.json").is_file())
        self.assertFalse(proof.prune_published(self.root,"F-001")["removed"])

    def test_status_uses_compact_counters_when_present(self):
        from harness.__main__ import status
        self.ready()
        s=self.get("state")
        s["progress_by_phase"]={phase:{"total":int(phase=="BACKEND"),"verified":0} for phase in c.PHASES}
        s["retired_groups"]=0
        self.put("state",s)
        with mock.patch("harness.__main__.records",side_effect=AssertionError("unnecessary full roadmap read")):
            self.assertEqual(status(self.root)["groups_total"],1)

    def test_documented_cli_commands_have_parser_help(self):
        import re
        files=[ROOT/"docs/harness"/name for name in ("CLI.md","EXECUTION.md","SETUP.md","HANDOFF.md")]
        commands=set()
        for path in files:
            commands.update(re.findall(r"python -m harness ([a-z][a-z-]+)",path.read_text(encoding="utf-8")))
        with contextlib.redirect_stdout(io.StringIO()):
            for cmd in sorted(commands):
                with self.subTest(cmd=cmd),self.assertRaises(SystemExit) as result:
                    main([cmd,"--help"],root=self.root)
                self.assertEqual(result.exception.code,0)

    def test_coverage_duplicate_and_packet_command_rejection(self):
        self.ready("web")
        profile,packet,registry=p.packet(self.root,"F-001")
        self.assertIn("build",{x for r in g.applicable(registry,profile,"FRONTEND") for x in r["covers"]})
        with self.assertRaises(c.Block):
            g.applicable({k:v for k,v in registry.items() if k!="G-BUILD"},profile,"FRONTEND")
        with self.assertRaises(c.Block):
            g.typed_check({"id":"BAD-001","path":"app/model.py","operation":"exists","mandatory":True,"cmd":["echo","fake"]})
        data=self.get("gates")
        data["gates"].append(dict(data["gates"][0],id="G-DUP"))
        self.put("gates",data)
        with self.assertRaises(c.Block):
            g.registry(self.root,profile)

    def test_real_git_nul_crlf_and_ignored_sources(self):
        self.ready()
        path=self.root/"app/model.py"
        path.write_bytes(b"first\r\nsecond\r\n")
        self.assertIn("app/model.py",c.source_names(self.root))
        gate=g.typed_check({"id":"EX-001","path":"app/model.py","operation":"contains","literals":["first\nsecond"],"mandatory":True})
        self.assertTrue(g.file_check(self.root,gate))
        self.assertTrue(g.file_check(self.root,dict(gate,operation="not_contains",literals=["missing"])))
        self.assertFalse(g.file_check(self.root,dict(gate,operation="contains",literals=["missing"])))
        for path in (".env","app/../config.py","C:/x.py","app/.git/config"):
            with self.subTest(path=path),self.assertRaises(c.Block):
                g.typed_check({"id":"EX-001","path":path,"operation":"exists","mandatory":True})
        self.write_text("app/new.py","visible")
        self.assertTrue(g.file_check(self.root,dict(gate,path="app/new.py",operation="exists")))
        self.write_text("app/__pycache__/ignored.py","ignored")
        self.assertFalse(g.file_check(self.root,dict(gate,path="app/__pycache__/ignored.py",operation="exists")))

    def test_full_verify_and_exact_publication(self):
        self.ready()
        self.write_text("app/model.py","value = 2\n")
        with contextlib.redirect_stdout(io.StringIO()):
            report=proof.verify(self.root,"F-001")
        self.assertEqual(report["verdict"],"GATES_PASS", report)
        self.assertEqual([r["status"] for r in report["results"]],["PASS","PASS","PASS"])
        self.assertEqual(report["manifest"],["app/model.py"])
        self.assertEqual(report["blobs"]["app/model.py"]["blob"],self.git("hash-object","--path=app/model.py","app/model.py").decode().strip())
        review={"packet":"F-001","verdict":"APROBADO","reviewer":"hh-reviewer","independent":True,
                "candidate_digest":report["candidate"]["digest"],
                "verify_sha256":c.hash_file(self.root/proof.local("F-001","latest.json")),
                "checked":["workflow"],"observed_at":"2026-12-09"}
        c.write(self.root,proof.local("F-001","review.json"),review)
        staged=proof.prepare_publication(self.root,"F-001")
        self.git("add","--",*staged)
        self.assertEqual(proof.publish_check(self.root,"F-001")["status"],"PUBLISH_READY")
        self.assertEqual(self.git("show",":docs/work/evidence/F-001/VERIFY.json"),
                         (self.root/proof.local("F-001","latest.json")).read_bytes())
        self.assertEqual(c.index_entries(self.root)["app/model.py"],report["blobs"]["app/model.py"])
        previous=self.write_text("docs/work/evidence/OLD-001/VERIFY.json","do not allow previous evidence edits")
        with self.assertRaises(c.Block):
            proof.publish_check(self.root,"F-001")
        previous.unlink()
        self.write_text("app/model.py","value = 3\n")
        with self.assertRaises(c.Block):
            proof.publish_check(self.root,"F-001")

    def test_fail_fast_and_mutation(self):
        self.ready()
        packet=self.get("packets/F-001")
        packet["file_checks"]=[{"id":"EX-001","path":"app/model.py","operation":"contains",
                               "literals":["no match"],"mandatory":True}]
        self.put("packets/F-001",packet)
        self.commit()
        with contextlib.redirect_stdout(io.StringIO()):
            report=proof.verify(self.root,"F-001")
        self.assertEqual(report["verdict"],"GATES_FAIL")
        self.assertEqual([r["status"] for r in report["results"]][-2:],["FAIL","NOT_RUN"])
        packet["file_checks"]=[]
        self.put("packets/F-001",packet)
        self.commit()
        original=proof.execute
        def mutate(root,gate,**kwargs):
            result=original(root,gate,**kwargs)
            if gate["id"]=="G-TEST":
                self.write_text("app/model.py","mutated after test")
            return result
        with mock.patch.object(proof,"execute",side_effect=mutate),contextlib.redirect_stdout(io.StringIO()):
            report=proof.verify(self.root,"F-001")
        self.assertEqual(report["verdict"],"GATES_FAIL")

    def test_incremental_build_original_proof_and_tamper(self):
        self.ready("web")
        self.write_text(".gitignore","scr.env*\n.harness/.run/\n__pycache__/\n*.pyc\n/build/\n")
        self.write_text("app/build.py","from pathlib import Path\nPath('build').mkdir(exist_ok=True)\nPath('build/output.txt').write_text('compiled synthetic fixture')\n")
        profile=self.get("project")
        profile["test_only_paths"]=["app/tests/"]
        profile["reuse"]={"enabled":True,"reviewed_basis":"synthetic fixture","isolated_environment":True,
                          "markers":["app/build.py"],"environment_keys":[],"ttl_seconds":7200}
        self.put("project",profile)
        registry=self.get("gates")
        registry["gates"][1]["argv"]=[sys.executable,"app/build.py"]
        registry["gates"][1]["reuse"]={"reviewed_basis":"build only reads build.py","exclude_paths":["app/tests/"],
                                         "artifacts":["build/output.txt"]}
        self.put("gates",registry)
        self.commit()
        with contextlib.redirect_stdout(io.StringIO()):
            first=proof.verify(self.root,"F-001",True)
        self.assertEqual(first["verdict"],"GATES_PASS",first)
        self.write_text("app/tests/test_example.py","import unittest\nclass TestExample(unittest.TestCase):\n    def test_changed(self): self.assertEqual(3+3,6)\n")
        with contextlib.redirect_stdout(io.StringIO()):
            second=proof.verify(self.root,"F-001",True)
        self.assertEqual(second["verdict"],"GATES_PASS",second)
        row=next(r for r in second["results"] if r["id"]=="G-BUILD")
        self.assertEqual(row["status"],"REUSED_PASS")
        self.assertEqual(row["original"]["run"],first["run"])
        self.write_text("build/output.txt","tampered")
        with contextlib.redirect_stdout(io.StringIO()):
            third=proof.verify(self.root,"F-001",True)
        self.assertEqual(third["verdict"],"GATES_PASS",third)
        self.assertEqual(next(r for r in third["results"] if r["id"]=="G-BUILD")["status"],"PASS")

    def test_reuse_is_opt_in_and_exact(self):
        self.ready()
        profile=self.get("project")
        profile["reuse"]={"enabled":True,"reviewed_basis":"synthetic fixture","isolated_environment":True,
                          "markers":["app/tests/test_example.py"],"environment_keys":[],"ttl_seconds":7200}
        self.put("project",profile)
        self.commit()
        with contextlib.redirect_stdout(io.StringIO()):
            first=proof.verify(self.root,"F-001",True)
            second=proof.verify(self.root,"F-001",True)
        self.assertEqual(first["run"],second["run"])
        self.write_text("app/model.py","changed")
        with contextlib.redirect_stdout(io.StringIO()):
            third=proof.verify(self.root,"F-001",True)
        self.assertNotEqual(first["run"],third["run"])
        self.assertEqual(third["verdict"],"GATES_PASS")


class ProtocolTests(unittest.TestCase):
    def test_handoff_chain_and_stale_base(self):
        task=f"HH1|i=001|src=ARCH|dst=OC|kind=TASK|re=-|id=F-001|base={SHA}|ref=.harness/packets/F-001.json"
        rows=[{"id":1,"body":task}]
        self.assertEqual(handoff.pending(rows,"OC","F-001",SHA)["status"],"PENDING")
        record=handoff.latest_record(rows)
        reply=handoff.parse(handoff.header(record,"RESULT","b"*40))
        self.assertEqual((reply["i"],reply["re"],reply["head"]),("002","001","b"*40))
        with self.assertRaises(c.Block):
            handoff.pending(rows,"OC","F-001","b"*40)
        result=f"HH1|i=002|src=OC|dst=ARCH|kind=RESULT|re=001|id=F-001|base={SHA}|head={'b'*40}|ref=.harness/packets/F-001.json"
        self.assertEqual(handoff.pending(rows+[{"id":2,"body":result}],"OC","F-001",SHA)["status"],"NO_PENDING_HANDOFF")

    def test_impact_narrow_paths_and_no_reuse_chain(self):
        def raw(path,old="100644",new="100644",status="M"):
            return f":{old} {new} 111 222 {status}\0{path}\0".encode()
        allow=["docs/work/evidence/"]
        self.assertTrue(impact.admin_diff(raw("docs/work/evidence/F-001/VERIFY.json"),allow))
        self.assertFalse(impact.admin_diff(raw(".harness/project.json"),allow))
        self.assertFalse(impact.admin_diff(raw("docs/work/evidence/F-001/VERIFY.json",new="120000"),allow))
        now=dt.datetime.now(dt.timezone.utc)
        run={"head_sha":SHA,"head_branch":"main","event":"push","status":"completed","conclusion":"success",
             "path":".github/workflows/project-ci.yml","id":1,"updated_at":now.isoformat()}
        self.assertTrue(impact.full_parent(run,SHA,"main","project-ci.yml",now))
        self.assertFalse(impact.full_parent(dict(run,event="pull_request"),SHA,"main","project-ci.yml",now))
        expected={"Full project gates":["Execute full project gate plan"]}
        jobs=[{"name":"Full project gates","conclusion":"success",
               "steps":[{"name":"Execute full project gate plan","conclusion":"success"}]}]
        self.assertTrue(impact.full_jobs(jobs,expected))
        jobs[0]["conclusion"]="skipped"
        self.assertFalse(impact.full_jobs(jobs,expected))

    def test_base_cli_status(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            with tempfile.TemporaryDirectory() as empty:
                self.assertEqual(main(["status"],root=Path(empty)),0)
        self.assertIn("BASE_TEMPLATE",out.getvalue())


if __name__=="__main__":
    unittest.main()
