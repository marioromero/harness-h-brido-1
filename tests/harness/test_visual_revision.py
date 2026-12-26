"""Real temporary Git history. Synthetic evidence never grants product approval."""
import contextlib
import io
import os
import unittest
from unittest import mock

import test_adaptive as fixtures
from harness import ci, common as c, policy, project
from harness.__main__ import main

PID="F-001"
PATH="docs/work/evidence/"+PID+"/ACCEPTANCE.json"


class Repository(unittest.TestCase):
    def setUp(self):
        self.case=case=fixtures.Adaptive()
        case.setUp()
        self.addCleanup(case.doCleanups)
        with mock.patch("harness.vault.prepare"):
            case.ready(web=True,level=2)
        self.root=case.root


class Review(Repository):
    def prepare(self,other=None):
        case=self.case
        self.scenarios=["edit at narrow width","long preferences","policy error"]
        q=dict(case.get("packets/"+PID),visual_scenarios=self.scenarios)
        case.put("packets/"+PID,dict(q,**(other or {})))
        case.write_text("app/shared [kit].css","dialog {overflow:auto}")
        case.commit()
        self.origin=c.head(self.root)
        inputs={name:case.git("rev-parse",self.origin+":"+name).decode().strip()
                for name in ("app/shared [kit].css","app/model.py")}
        case.put("packets/F-002",dict(q,id="F-002",group_id=PID))
        case.put("state",dict(case.get("state"),active_packet="F-002"))
        case.write_text("app/other.py","independent = 2")
        case.commit()
        self.current=c.head(self.root)
        row=dict(mode="CARRY",origin_sha=self.origin,inputs=inputs,context="same role and device",
                 impact_basis="checked shared styles, logic, state and fixture")
        self.rows={k:dict(row,receipt="original rendering "+k) for k in self.scenarios}
        self.e=dict(packet_id="F-002",group_id=PID,published_sha=self.current,
                    packet_blob=case.git("rev-parse",self.current+":.harness/packets/F-002.json").decode().strip(),
                    arch_ux=dict(actor="ARCH",decision="APPROVED",sha=self.current,
                                 receipt="checked journey",scenario_evidence=self.rows))

    def commit_review(self):
        c.write(self.root,PATH,self.e)
        self.case.commit()

    def test_shared_inputs_batched_and_no_implicit_owner(self):
        self.prepare()
        self.commit_review()
        with mock.patch.object(policy,"git",wraps=c.git) as git, \
             mock.patch.dict(os.environ,HH_BEFORE=self.current,GITHUB_EVENT_NAME="push"):
            self.assertEqual(main(["candidate-check"],self.root),0)
        self.assertEqual(sum(call.args[1]=="ls-tree" for call in git.call_args_list),2)
        self.assertNotIn("owner_acceptance",c.read(self.root,PATH))
        # A changed shared style invalidates every carry that depends on it.
        self.case.write_text("app/shared [kit].css","dialog {overflow:hidden}")
        self.case.commit()
        now=c.head(self.root)
        self.e["published_sha"]=self.e["arch_ux"]["sha"]=now
        self.commit_review()
        with mock.patch.dict(os.environ,HH_BEFORE=now,GITHUB_EVENT_NAME="push"), \
             contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(main(["candidate-check"],self.root),1)
        self.assertIn("input changed",err.getvalue())
        self.e["arch_ux"]["scenario_evidence"]={
            k:dict(mode="FRESH",sha=now,receipt="new observation "+k) for k in self.scenarios}
        self.commit_review()
        ci.check_visual_updates(self.root,now)

    def test_pre_owner_rejects_unrelated_group(self):
        self.prepare(dict(group_id="F-OTHER"))
        self.commit_review()
        with self.assertRaisesRegex(c.Block,"origin scope"):
            ci.check_visual_updates(self.root,self.current)

    def test_pre_owner_rejects_unrelated_scenario(self):
        self.prepare(dict(visual_scenarios=["other"]))
        self.commit_review()
        with self.assertRaisesRegex(c.Block,"origin scope"):
            ci.check_visual_updates(self.root,self.current)

    def test_missing_scenario_pending_rendering_and_changed_packet(self):
        self.prepare()
        row=self.rows.pop(self.scenarios[0])
        with self.assertRaisesRegex(c.Block,"omits"):
            ci.check_receipt_update(self.root,PID,self.e,None)
        self.rows[self.scenarios[0]]=row
        self.e["arch_ux"]["pending_rendering"]=["verify close control"]
        with self.assertRaisesRegex(c.Block,"pending rendering"):
            ci.check_receipt_update(self.root,PID,self.e,None)
        self.e["arch_ux"]["pending_rendering"]=[]
        self.e["packet_blob"]="a"*40
        with self.assertRaisesRegex(c.Block,"candidate packet"):
            ci.check_receipt_update(self.root,PID,self.e,None)

    def test_same_blob_with_mode_change_is_not_equivalent(self):
        self.prepare()
        self.case.git("update-index","--chmod=+x","app/model.py")
        self.case.git("commit","-qm","synthetic mode change")
        self.e["published_sha"]=self.e["arch_ux"]["sha"]=c.head(self.root)
        with self.assertRaisesRegex(c.Block,"input changed"):
            policy.verify_visual_carry(self.root,self.e,self.scenarios)

    def test_reverse_ancestry_and_conflicting_input_references(self):
        self.prepare()
        self.case.write_text("app/other.py","later = 3")
        self.case.commit()
        row=self.rows[self.scenarios[0]]
        row["origin_sha"]=c.head(self.root)
        with self.assertRaisesRegex(c.Block,"exact history"):
            policy.verify_visual_carry(self.root,self.e,self.scenarios)
        row.update(origin_sha=self.origin,inputs={"app/model.py":"e"*40})
        with self.assertRaisesRegex(c.Block,"conflicting visual"):
            policy.verify_visual_carry(self.root,self.e,self.scenarios)

    def test_one_scoped_packet_for_sibling_regressions(self):
        case=self.case
        q=case.get("packets/"+PID)
        q.update(visual_scenarios=["edit: keyboard return","preferences: long text","policy: narrow error",
                                   "short notice unchanged"],allowed_paths=["app/kit.css","app/tests/"])
        case.put("packets/"+PID,q)
        case.commit()
        project.validate(self.root)
        profile,packet,gates=project.packet(self.root,PID)
        self.assertEqual(len(packet["visual_scenarios"]),4)
        self.case.write_text("app/tests/test_dialog.py","# synthetic scope check")
        self.assertEqual(project.scope(self.root,PID,packet,profile),["app/tests/test_dialog.py"])
        self.case.write_text("app/other.py","unrelated = 1")
        with self.assertRaisesRegex(c.Block,"outside packet scope"):
            project.scope(self.root,PID,packet,profile)
        case.put("packets/F-002",dict(q,id="F-002",group_id=PID))
        with self.assertRaisesRegex(c.Block,"packet is not active"):
            project.packet(self.root,"F-002")

    def test_historical_move_does_not_require_inventing_arch_approval(self):
        data=self.case.get("roadmap")
        e=dict(published_sha="a"*40,owner_acceptance=dict(decision="ACCEPTED",receipt="original"))
        data["groups"][0].update(status="VERIFIED",evidence=e)
        self.case.put("roadmap",data)
        self.case.commit()
        before=c.head(self.root)
        data["groups"][0].pop("evidence")
        data["groups"][0]["evidence_ref"]=PATH
        for row in data["groups"]:
            self.case.put("groups/"+row["id"],row)
        self.case.put("roadmap",dict(schema=2,groups=[row["id"] for row in data["groups"]]))
        self.e=dict(e,group_id=PID)
        self.commit_review()
        ci.check_visual_updates(self.root,before)
        self.e["owner_acceptance"]["receipt"]="different"
        self.commit_review()
        with self.assertRaisesRegex(c.Block,"ARCH UX review"):
            ci.check_visual_updates(self.root,before)

    def test_inline_roadmap_receipt_is_checked_on_profile_two(self):
        data=self.case.get("roadmap")
        data["groups"][0]["evidence"]=dict(published_sha="f"*40,owner_acceptance={"decision":"ACCEPTED"})
        self.case.put("roadmap",data)
        self.case.commit()
        with self.assertRaisesRegex(c.Block,"ARCH UX review"):
            ci.check_budget_updates(self.root,self.case.base)


class Template(unittest.TestCase):
    def test_doctor_explains_missing_installation_without_probing(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        with TemporaryDirectory() as tmp, mock.patch("harness.__main__.doctor") as doctor, \
             contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(main(["doctor"],Path(tmp)),1)
            self.assertIn("requires an installed project",err.getvalue())
            doctor.assert_not_called()


class History(Repository):
    def test_index_reorder_skips_unchanged_records_but_dropped_epoch_is_checked(self):
        groups=self.case.get("roadmap")["groups"]
        groups[0]["correction_budget"]=dict(epoch=1,failures=[],reconciliation="checked main and issue")
        ids=[g["id"] for g in groups]
        for g in groups:
            self.case.put("groups/"+g["id"],g)
        self.case.put("roadmap",dict(schema=2,groups=ids))
        self.case.commit()
        before=c.head(self.root)
        self.case.put("roadmap",dict(schema=2,groups=ids[::-1]))
        self.case.commit()
        with mock.patch.object(ci,"git",wraps=c.git) as git:
            ci.check_budget_updates(self.root,before)
        self.assertFalse(any(":.harness/groups/" in str(call) for call in git.call_args_list))
        self.case.put("roadmap",dict(schema=2,groups=ids[1:]))
        self.case.commit()
        with self.assertRaisesRegex(c.Block,"preserve group"):
            ci.check_budget_updates(self.root,before)

    def test_inline_to_per_id_and_fresh_reconciliation_required(self):
        case=self.case
        rows=case.get("roadmap")["groups"]
        budget=dict(epoch=0,failures=["prior"])
        rows[0]["correction_budget"]=budget
        case.put("roadmap",dict(schema=1,groups=rows))
        case.commit()
        before=c.head(self.root)
        case.put("roadmap",dict(schema=2,groups=[g["id"] for g in rows]))
        for g in rows:
            case.put("groups/"+g["id"],g)
        case.commit()
        ci.check_budget_updates(self.root,before)
        current=c.head(self.root)
        for note in (True,"  ",dict(actor="OC",reason="retry")):
            budget.update(epoch=1,failures=[],reconciliation=note)
            case.put("groups/"+PID,rows[0])
            case.commit()
            with self.assertRaisesRegex(c.Block,"reconciliation"):
                ci.check_budget_updates(self.root,current)
        budget["reconciliation"]=dict(actor="ARCH",evidence="issue diagnosis and next plan")
        case.put("groups/"+PID,rows[0])
        case.commit()
        ci.check_budget_updates(self.root,current)
        current=c.head(self.root)
        budget["epoch"]=2
        case.put("groups/"+PID,rows[0])
        case.commit()
        with self.assertRaisesRegex(c.Block,"reconciliation"):
            ci.check_budget_updates(self.root,current)
