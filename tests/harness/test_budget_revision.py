"""Offline transition, recovery and directed relay checks using real local Git."""
import contextlib
import io
import json
import unittest
from unittest import mock

import test_adaptive as adaptive
import test_harness as legacy
from harness import ci, common as c, delivery, handoff, project, proof, publication

PID="F-001"


class BudgetRevision(unittest.TestCase):
    def fixture(self,remote=False):
        case=adaptive.Adaptive() if remote else legacy.Fixture()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.ready()
        return case

    def persist(self,case,budget):
        roadmap=case.get("roadmap")
        roadmap["groups"][0]["correction_budget"]=budget
        case.put("roadmap",roadmap)
        case.put("state",dict(case.get("state"),correction_epoch=budget["epoch"]))
        case.commit()

    def chain(self,base,first_snapshot):
        task=handoff.dispatch_header(PID,base)
        reply=handoff.header(handoff.parse(task),"BLOCK")
        correction=handoff.dispatch_header(PID,base,handoff.parse(reply))
        return [dict(id=1,body=task),dict(id=2,body=reply+"\nHH1-BUDGET "+first_snapshot),
                dict(id=3,body=correction)]

    def test_manual_block_unions_current_epoch_without_publishing_arch_evidence(self):
        case=self.fixture()
        closed=dict(actor="ARCH",classification="INFRASTRUCTURE",sha=c.head(case.root),
                    cause="resource exhaustion",evidence="diagnostic from independent review")
        self.persist(case,dict(epoch=1,reconciliation="authorized change after diagnosis",
                               failures=["a"],resolved={"a":closed}))
        live=dict(group=PID,epoch=1,failures=["a","b"],resolved={"b":closed})
        rows=self.chain(c.head(case.root),json.dumps(live))
        # No previous .run/corrections snapshot on this workstation.
        case.write_text("app/model.py","preserved = 234\n")
        def api(*args):
            self.assertIn("POST",args)
            rows.append(dict(id=4,body=args[-1][5:]))
            return rows[-1]
        with mock.patch.object(handoff,"live_comments",return_value=(case.get("state"),rows)), \
             mock.patch.object(handoff,"gh_json",side_effect=api) as sent:
            self.assertEqual(handoff.post(case.root,PID,"BLOCK","Needs diagnosis")["status"],"POSTED")
            self.assertEqual(handoff.post(case.root,PID,"BLOCK","Needs diagnosis")["status"],"ALREADY_POSTED")
            self.assertEqual(sent.call_count,1)
        payload=rows[-1]["body"]
        self.assertEqual(json.loads(payload.splitlines()[2].split(" ",1)[1]),
                         dict(group=PID,epoch=1,failures=["a","b"]))
        self.assertNotIn(closed["evidence"],payload)
        self.assertEqual(proof.active_failures(proof.correction_snapshot(case.root,PID)),1)
        self.assertEqual((case.root/"app/model.py").read_text(),"preserved = 234\n")

    def test_exhaustion_survives_failed_relay_and_dirty_recovery(self):
        case=self.fixture(remote=True)
        rows=self.chain(case.base,json.dumps(dict(group=PID,epoch=0,failures=["a","b"])))
        case.write_text("app/model.py","unpublished = True\n")
        with contextlib.redirect_stdout(io.StringIO()):
            proof.record_failure(case.root,PID,"c","QA")
        def post(*args):
            rows.append(dict(id=4,body=args[-1][5:]))
            return rows[-1]
        with mock.patch.object(handoff,"live_comments",return_value=(case.get("state"),rows)), \
             mock.patch.object(publication,"origin_check"), \
             mock.patch.object(publication,"publish",side_effect=AssertionError), \
             mock.patch.object(publication,"recover",side_effect=AssertionError), \
             mock.patch.object(handoff,"gh_json",side_effect=c.Block("offline")) as api:
            with self.assertRaisesRegex(c.Block,"offline"):
                delivery.deliver(case.root,PID,None)
            self.assertEqual(proof.active_failures(proof.correction_snapshot(case.root,PID)),3)
            api.side_effect=post
            self.assertEqual(handoff.recover_for_oc(case.root,PID)["status"],"BLOCK_POSTED")
            self.assertEqual(handoff.recover_for_oc(case.root,PID)["status"],"BLOCK_ALREADY_POSTED")
            self.assertEqual(api.call_count,2)
        self.assertEqual((case.root/"app/model.py").read_text(),"unpublished = True\n")

    def test_missing_or_corrupt_history_cannot_disappear_on_live_read(self):
        case=self.fixture()
        base=c.head(case.root)
        self.persist(case,dict(epoch=1,failures=["a"],reconciliation="observed failure and repair plan"))
        for snapshot in ('{"group":"F-001","epoch":1,"failures":["b"],"failures":[]}',
                         '{"group":"F-001","epoch":2,"failures":[]}',
                         '{"group":"F-999","epoch":1,"failures":[]}',"broken"):
            with self.subTest(snapshot=snapshot),self.assertRaisesRegex(c.Block,"live correction budget"):
                proof.restore_correction_budget(case.root,PID,self.chain(base,snapshot))
        old=self.chain(base,json.dumps(dict(group=PID,epoch=0,failures=["previous"])))
        self.assertEqual(proof.restore_correction_budget(case.root,PID,old)["failures"],["a"])
        for update in (dict(failures=["API_KEY=synthetic"]),dict(epoch=True),dict(failures=["bad\nkey"])):
            with self.subTest(update=update),self.assertRaisesRegex(c.Block,"local correction history"):
                case.put(".run/corrections/"+PID+"-1",{**dict(epoch=1,failures=[]),**update})
                proof.correction_snapshot(case.root,PID)

    def test_pending_dispatch_does_not_trust_later_local_control_commit(self):
        case=self.fixture()
        self.persist(case,dict(epoch=0,failures=["a","b","c"]))
        base=c.head(case.root)
        rows=[dict(id=1,body=handoff.dispatch_header(PID,base))]
        self.persist(case,dict(epoch=0,failures=[]))
        with mock.patch.object(handoff,"live_comments",return_value=(case.get("state"),rows)), \
             mock.patch.object(handoff,"gh_json",side_effect=AssertionError):
            with self.assertRaisesRegex(c.Block,"committed by ARCH"):
                publication.active_task(case.root,PID,enforce_budget=True)
            with self.assertRaisesRegex(c.Block,"committed by ARCH"):
                handoff.post(case.root,PID,"RESULT","ready")

    def test_group_swap_and_wrong_budget_identity_are_rejected(self):
        case=self.fixture()
        roadmap=case.get("roadmap")
        roadmap["groups"].append(dict(roadmap["groups"][0],id="F-002",status="PLANNED"))
        case.put("roadmap",roadmap)
        case.commit()
        original=case.get("packets/"+PID)
        case.put("packets/"+PID,dict(original,group_id="F-002"))
        with self.assertRaisesRegex(c.Block,"committed packet"):
            proof.correction_snapshot(case.root,PID)
        case.put("packets/"+PID,original)
        roadmap["groups"][1]["correction_budget"]=dict(group=PID,epoch=0,failures=[])
        case.put("roadmap",roadmap)
        with self.assertRaisesRegex(c.Block,"budget/epoch"):
            project.validate(case.root)

    def test_incomplete_chain_and_edited_dispatch_cannot_trigger_post(self):
        case=self.fixture()
        state=case.get("state")
        rows=[dict(id=1,body=handoff.dispatch_header(PID,c.head(case.root)))]
        with mock.patch.object(handoff,"live_comments",return_value=(state,rows)), \
             mock.patch.object(handoff,"gh_json",side_effect=AssertionError):
            state["last_consumed"]="002"
            with self.assertRaisesRegex(c.Block,"stale"):
                handoff.post(case.root,PID,"BLOCK","diagnosis")
            with self.assertRaisesRegex(c.Block,"older than committed"):
                handoff.relay_exhaustion(case.root,PID,state,rows)
            state["last_consumed"]=None
            expected=handoff.latest_record(rows)
            rows[0]["body"]=handoff.dispatch_header(PID,"a"*40)
            with self.assertRaisesRegex(c.Block,"dispatch changed"):
                handoff.post(case.root,PID,"BLOCK","diagnosis",expected_task=expected)

    def test_upgrade_reobserves_exact_legacy_attempt_then_charges_real_rerun(self):
        case=self.fixture(remote=True)
        rows=[dict(id=1,body=handoff.dispatch_header(PID,case.base))]
        candidate=dict(head="b"*40,branch="hh/f-001",ci_event="pull_request")
        def failed(attempt):
            return dict(status="FAILURE",sha=candidate["head"],branch=candidate["branch"],event="pull_request",
                        workflows=[dict(workflow="project-ci.yml",run_id=7,attempt=attempt,
                                        status="FAILURE",product_gate_failed=True)])
        case.put(".run/"+PID+"/remote",dict(candidate=candidate,ci=failed(1)))
        with mock.patch.object(handoff,"live_comments",return_value=(case.get("state"),rows)), \
             mock.patch.object(publication,"publish",return_value=candidate), \
             mock.patch.object(ci,"wait",side_effect=[failed(1),failed(1),failed(2),failed(2)]), \
             contextlib.redirect_stdout(io.StringIO()):
            proof.record_failure(case.root,PID,candidate["head"],"CI")
            self.assertEqual([delivery.deliver(case.root,PID,None)["technical_failures"] for _ in range(4)],
                             [1,1,2,2])
            delivery.record_ci_failures(case.root,PID,candidate,failed(3),None)
        self.assertEqual(proof.active_failures(proof.correction_snapshot(case.root,PID)),3)
