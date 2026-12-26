"""Exercise actual dispatch, group acceptance and upgrade paths with synthetic receipts."""
import contextlib
import io
import unittest
from pathlib import Path
from unittest.mock import patch

import test_adaptive as fixtures
import test_harness
from harness import common as c, context, handoff, project, policy
from harness.__main__ import main, status

REF = "docs/project/architecture/contracts/C-ITEM.md"
TEXT = "# Item\nStatus: APPROVED\nID is a string, owner is a user ID. Conflict keeps the choice.\n"


class Agreements(unittest.TestCase):
    def setUp(self):
        case = self.case = fixtures.Adaptive()
        case.setUp()
        self.addCleanup(case.doCleanups)
        self.root = case.root
        self.p, self.q = case.ready(web=True, level=2)
        case.write_text(REF, TEXT)
        req = case.get("requirements")["items"][0]
        case.put("requirements", dict(schema=2, items=[req["id"]]))
        case.put("requirements/R-001", dict(req, spec_refs=[REF]))
        first, backend, integration = case.get("roadmap")["groups"]
        second = dict(first, id="F-002", title="Detail", depends_on=["F-001"])
        backend["depends_on"].append(second["id"])
        rows = [first, second, backend, integration]
        self.ids = [r["id"] for r in rows]
        case.put("roadmap", dict(schema=2, groups=self.ids))
        for row in rows:
            case.put("groups/"+row["id"], row)
        plans = case.get("milestones")
        plans["plans"][0]["total"] = self.ids
        case.put("milestones", plans)
        self.hashes = {REF:c.hash_bytes(TEXT.encode())}

    def dispatch(self, gid):
        case = self.case
        group = case.get("groups/"+gid)
        group["status"] = "APPROVED"
        case.put("groups/"+gid, group)
        hints = context.lookup(self.root,"group",gid)
        self.assertEqual(hints["contract_hashes"], self.hashes)
        q = dict(self.q, id=gid, stage=group["stage"], depends_on=group["depends_on"],
                 architecture_refs=[REF], contract_hashes=hints["contract_hashes"])
        if group["stage"] == "BACKEND":
            q.update(ui_scope="NONE", visual_scenarios=[], acceptance=["one durable write on contention"])
        if group["stage"] == "INTEGRATION":
            q.update(acceptance=["real conflict leaves selection intact"])
        case.put("packets/"+gid, q)
        case.put("state", dict(case.get("state"), active_packet=gid, phase=q["stage"]))
        case.commit()
        return q

    def accept(self, q):
        gid = q["id"]
        case = self.case
        group = case.get("groups/"+gid)
        workflows = self.p["ci"]["workflows"]
        sha = c.head(self.root)
        blob = case.git("rev-parse","HEAD:.harness/packets/"+gid+".json").decode().strip()
        runs = {w:dict(status="SUCCESS", basis="EXECUTED", run_id=i, attempt=1, sha=sha)
                for i,w in enumerate(workflows,1)}
        merge = dict(sha="c"*40, status="SUCCESS", event="push", branch="main",
                     workflows=[dict(r, workflow=w, sha="c"*40, run_id=r["run_id"]+10)
                                for w,r in runs.items()])
        e = dict(group_id=gid, packet_id=gid, packet_blob=blob, published_sha=sha, base="a"*40,
                 tree="d"*40, integrated_sha=merge["sha"], integration_receipt=merge, pr=4,
                 ci="SUCCESS", gates="REMOTE", ci_runs=runs, verify_ref="fixture", risk=2, qa="NOT_REQUIRED")
        if group["visual_required"]:
            e["arch_ux"] = dict(actor="ARCH", decision="APPROVED", sha=sha, receipt="fixture review")
            e["owner_acceptance"] = dict(actor="OWNER", decision="ACCEPTED", sha=sha,
                  receipt="fixture owner", observed_at="2026-12-20", scenarios=q["visual_scenarios"])
        path = "docs/work/evidence/"+gid+"/ACCEPTANCE.json"
        c.write(self.root, path, e)
        case.put("groups/"+gid, dict(group, status="VERIFIED", evidence_ref=path))

    def test_two_consumers_first_server_operation_and_real_adapter_contract(self):
        for gid in self.ids:
            q = self.dispatch(gid)
            self.assertEqual(project.validate(self.root), "PROJECT_CONTRACTS_VALID")
            _, checked, _ = project.packet(self.root,gid)
            self.assertEqual(handoff.claim_work(checked)["architecture_refs"], [REF])
            self.assertEqual(context.route(self.root,"OC")["read_now"].count(REF), 1)
            self.assertEqual(checked["requirements"], ["R-001"])
            self.accept(q)
        self.case.put("state",dict(self.case.get("state"), phase="COMPLETE", status="COMPLETE",
                     active_packet=None, issue=None, next_actor=None))
        self.assertEqual(project.validate(self.root), "PROJECT_CONTRACTS_VALID")
        self.assertEqual(status(self.root)["continuation"], {"next_actor":None,"next_step":None})
        self.assertEqual(len(list((self.root/project.CONTRACTS).glob("*.md"))), 1)

    def test_one_read_per_agreement_per_packet_without_cross_call_cache(self):
        self.dispatch("F-001")
        original = Path.read_bytes
        reads = []
        def count(path):
            if path.samefile(self.root / REF):
                reads.append(path)
            return original(path)
        with patch.object(Path, "read_bytes", count):
            project.packet(self.root,"F-001",execution=False)
            self.assertEqual(len(reads),1)
            self.case.write_text(REF,TEXT+"Unexpected edit.\n")
            with self.assertRaisesRegex(c.Block,"drift in F-001"):
                project.packet(self.root,"F-001",execution=False)
            self.assertEqual(len(reads),2)

    def test_accepted_contract_change_stops_even_a_refreshed_next_packet(self):
        self.accept(self.dispatch("F-001"))
        self.case.write_text(REF, TEXT.replace("string","number"))
        self.hashes = context.lookup(self.root,"group","F-002")["contract_hashes"]
        self.dispatch("F-002")
        with self.assertRaisesRegex(c.Block,"shared contract drift in F-001"):
            project.validate(self.root)
        row = self.case.get("requirements/R-001")
        self.case.put("requirements/R-001", dict(row,spec_refs=[]))
        with self.assertRaisesRegex(c.Block,"drift in F-001"):
            project.validate(self.root)

    def test_no_omission_alias_or_stale_correction(self):
        q = self.dispatch("F-001")
        for change in (dict(architecture_refs=[]), dict(contract_hashes={}),
                       dict(contract_hashes={REF:"0"*64})):
            self.case.put("packets/F-001",dict(q, **change))
            with self.assertRaisesRegex(c.Block,"shared contract drift"):
                project.validate(self.root)
        row = self.case.get("requirements/R-001")
        for bad in (REF.replace("C-ITEM","CON"),REF.lower(),"./"+REF, " "+REF, REF.replace("/","\\"),
                    REF.replace("C-ITEM","../hidden"),REF.replace("C-ITEM","C-MISSING")):
            self.case.put("requirements/R-001",dict(row,spec_refs=[bad]))
            with self.assertRaises(c.Block):
                context.lookup(self.root,"group","F-001")
        self.case.put("requirements/R-001",row)
        self.case.put("state",dict(self.case.get("state"),active_packet="F-001-C01"))
        self.case.put("packets/F-001-C01",dict(q,id="F-001-C01",group_id="F-001"))
        (self.root/REF).write_bytes(TEXT.replace("\n","\r\n").encode())
        self.assertEqual(project.validate(self.root),"PROJECT_CONTRACTS_VALID")
        for text in ("Status: APPROVED\n", TEXT+"Status: DRAFT\n",TEXT+"New error.\n"):
            self.case.write_text(REF,text)
            with self.assertRaises(c.Block):
                project.validate(self.root)

    def test_retirement_exempts_only_exclusive_links_and_keeps_evidence(self):
        case = self.case
        extra = REF.replace("C-ITEM","C-EXTRA")
        case.write_text(extra,TEXT+"Extra shape.\n")
        req = dict(case.get("requirements/R-001"),id="R-002",spec_refs=[REF,extra])
        case.put("requirements",dict(schema=2,items=["R-001","R-002"]))
        case.put("requirements/R-002",req)
        self.dispatch("F-001")
        packet = case.get("packets/F-001")
        packet.update(requirements=["R-001","R-002"],architecture_refs=[REF,extra],
                      contract_hashes=project.contract_hashes(self.root,[req]))
        case.put("packets/F-001",packet)
        case.commit()
        self.accept(packet)
        case.put("requirements/R-002",dict(req,status="DEFERRED",scope_decision="D-001"))
        case.put("decisions",dict(schema=2,items=["D-001"]))
        decision = dict(id="D-001",status="APPROVED",actor="OWNER",receipt="source",observed_at="today",
                        reason="postpone",affected_requirements=["R-002"],changes={"R-002":"DEFERRED"})
        case.put("decisions/D-001",decision)
        (self.root/extra).unlink()
        self.dispatch("F-002")
        self.assertEqual(project.validate(self.root),"PROJECT_CONTRACTS_VALID")
        self.assertEqual(case.get("packets/F-001"),packet)
        case.put("decisions/D-001",dict(decision,actor="ARCH"))
        with self.assertRaisesRegex(c.Block,"does not authorize"):
            project.validate(self.root)
        case.put("decisions/D-001",decision)
        case.write_text(REF,TEXT+"Different shared rule.\n")
        with self.assertRaisesRegex(c.Block,"drift in F-001"):
            project.validate(self.root)

    def test_in_flight_work_and_receipts_are_not_overwritten(self):
        case = self.case
        self.accept(self.dispatch("F-001"))
        self.dispatch("F-002")
        case.put("decisions/D-001",dict(id="D-001",receipt="preserve"))
        case.put("decisions",dict(schema=2, items=["D-001"]))
        case.write_text("app/label.txt","unfinished local change")
        case.put(".run/F-002/handoff",dict(packet="F-002",base=c.head(self.root)))
        def snapshot():
            return {p.relative_to(self.root):p.read_bytes() for d in (".harness","docs","app")
                    for p in (self.root/d).rglob("*") if p.is_file()}
        before = snapshot()
        self.assertEqual(project.validate(self.root),"PROJECT_CONTRACTS_VALID")
        with self.assertRaisesRegex(c.Block,"would overwrite"):
            case.init(ui="web")
        self.assertEqual(status(self.root)["state"]["active_packet"],"F-002")
        self.assertEqual(snapshot(),before)
        self.assertEqual(case.get("groups/F-001")["status"],"VERIFIED")


class DatabaseBoundary(unittest.TestCase):
    def fixture(self, web=True):
        case = fixtures.Adaptive()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.ready(web=web,level=2)
        return case

    def test_new_scaffolds_need_no_service(self):
        for ui, mode in (("web","yes"),("native","local"),("none","no"),("none","yes")):
            with self.subTest(ui=ui,mode=mode):
                case = test_harness.Fixture()
                case.setUp()
                self.addCleanup(case.doCleanups)
                args = ["init","--name","Fixture","--repo","example/sample","--ui",ui,
                        "--database",mode,"--opencode-major","2"]
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(main(args,root=case.root),0)
                d = case.get("delivery")
                self.assertEqual(d["services"],{})
                self.assertEqual(d["database"],{"status":"DEFERRED"} if ui=="web" else None)
                self.assertEqual(case.get("project").get("database_owner"),"CLIENT" if mode=="local" else None)
                self.assertEqual((case.root/"scr.env").stat().st_size,0)
                self.assertIn("shared", (case.root/"docs/project/ARCHITECTURE.md").read_text(encoding="utf-8"))

    def test_deferral_cannot_authorize_backend_or_writes(self):
        case = self.fixture()
        delivery = dict(case.get("delivery"),database={"status":"DEFERRED"})
        case.put("delivery",delivery)
        self.assertEqual(project.validate(case.root),"PROJECT_CONTRACTS_VALID")
        with self.assertRaises(c.Block):
            policy.operation(delivery["database"],{},"seed",["fixture"])
        case.put("state",dict(case.get("state"),phase="BACKEND"))
        with self.assertRaisesRegex(c.Block,"read-only TEST"):
            project.readiness(case.root)
        case.put("delivery",dict(delivery,database=fixtures.DB))
        project.readiness(case.root)
        case.put("delivery",dict(delivery,database=dict(fixtures.DB,ddl=True)))
        with self.assertRaisesRegex(c.Block,"read-only test"):
            project.readiness(case.root)
        case.put("state",dict(case.get("state"),phase="FRONTEND"))
        case.put("delivery",delivery)
        rows = case.get("roadmap")
        rows["groups"][1]["status"] = "PUBLISHED"
        case.put("roadmap",rows)
        with self.assertRaisesRegex(c.Block,"read-only TEST"):
            project.readiness(case.root)

    def test_local_database_is_not_an_escape_for_server_work(self):
        case = self.fixture()
        p = dict(case.get("project"),database_owner="CLIENT")
        p["phase_paths"]["BACKEND"] = []
        p["phase_forbidden_paths"]["FRONTEND"] = []
        p["required_categories"]["BACKEND"] = []
        case.put("project",p)
        case.put("delivery",dict(case.get("delivery"),database=None))
        with self.assertRaisesRegex(c.Block,"no active server"):
            project.validate(case.root)
        req = case.get("requirements")
        req["items"][0]["backend"] = False
        case.put("requirements",req)
        case.put("roadmap",dict(schema=1,groups=case.get("roadmap")["groups"][:1]))
        ms = case.get("milestones")
        ms["plans"][0]["total"] = ["F-001"]
        case.put("milestones",ms)
        self.assertEqual(project.validate(case.root),"PROJECT_CONTRACTS_VALID")

    def test_headless_requires_db_evidence_before_server_work(self):
        case = self.fixture(web=False)
        case.put("project",dict(case.get("project"),database=True))
        case.put("delivery",dict(case.get("delivery"),database={"status":"DEFERRED"}))
        with self.assertRaisesRegex(c.Block,"read-only TEST"):
            project.readiness(case.root)
