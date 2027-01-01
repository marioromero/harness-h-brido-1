"""Structural UX boundaries. No test declares a design usable or an owner satisfied."""
import contextlib
import io
import unittest
from unittest.mock import patch

import test_adaptive as fixtures
from harness import ci, common as c, handoff, project


PID, BASE, HEAD = "F-001", "a"*40, "b"*40


class VisualAcceptance(unittest.TestCase):
    def fixture(self):
        case = fixtures.Adaptive()
        case.setUp()
        self.addCleanup(case.doCleanups)
        with patch("harness.vault.prepare"):
            case.ready(web=True, level=2)
        return case

    def test_preview_can_be_last_action_without_authorizing_implementation_or_backend(self):
        case = self.fixture()
        roadmap = case.get("roadmap")
        roadmap["groups"][0]["status"] = "VISUAL_PENDING"
        case.put("roadmap", roadmap)
        state = dict(case.get("state"), status="READY", next_actor="ARCH", active_packet=None,
                     issue=None, next_group=PID, last_consumed="002")
        case.put("state", state)
        self.assertEqual(project.validate(case.root), "PROJECT_CONTRACTS_VALID")
        with self.assertRaises(c.Block):
            project.packet(case.root, PID)
        for update in (dict(next_actor="OC"), dict(phase="BACKEND", next_group="B-001")):
            case.put("state", dict(state, **update))
            with self.assertRaises(c.Block):
                project.validate(case.root)
        self.assertEqual(case.get("roadmap"), roadmap)

    def test_technical_receipt_cannot_discard_design_obligation(self):
        case = self.fixture()
        ref = "docs/project/architecture/views/flow.md"
        case.write_text(ref, "Status: APPROVED\nOpen detail from the list and restore selection on return.\n")
        packet = dict(case.get("packets/"+PID), ui_scope="DESIGN", stage="INTEGRATION",
                      architecture_refs=[ref])
        case.put("packets/"+PID, packet)
        workflows = case.get("project")["ci"]["workflows"]
        runs = {w: dict(status="SUCCESS", basis="EXECUTED", run_id=i, attempt=1, sha=HEAD)
                for i,w in enumerate(workflows, 1)}
        merge = dict(sha="c"*40, status="SUCCESS", event="push", branch="main",
                     workflows=[dict(r, workflow=w, sha="c"*40, run_id=r["run_id"]+10)
                                for w,r in runs.items()])
        blob = case.git("hash-object", ".harness/packets/"+PID+".json").decode().strip()
        evidence = dict(packet_id=PID, packet_blob=blob, published_sha=HEAD, base=BASE, tree="d"*40,
                        integrated_sha=merge["sha"], integration_receipt=merge, pr=3, ci="SUCCESS",
                        gates="REMOTE", ci_runs=runs, verify_ref="checks", risk=2, qa="NOT_REQUIRED")
        row = dict(case.get("roadmap")["groups"][0], stage="INTEGRATION", status="VERIFIED",
                   evidence=evidence, visual_required=False)
        with self.assertRaisesRegex(c.Block, "UI DESIGN requires owner"):
            project.verified_group(row, case.root)
        row["visual_required"] = True
        with self.assertRaisesRegex(c.Block, "owner visual receipt"):
            project.verified_group(row, case.root)
        owner = dict(actor="OWNER", decision="ACCEPTED", sha=HEAD, receipt="explicit fixture",
                     observed_at="2026-12-23", scenarios=packet["visual_scenarios"])
        for update in (dict(actor="ARCH"), dict(sha=BASE), dict(scenarios=["unrelated"])):
            evidence["owner_acceptance"] = dict(owner, **update)
            with self.assertRaises(c.Block):
                project.verified_group(row, case.root)
        evidence["owner_acceptance"] = owner
        # Historical visual approvals stay readable without a backfill.
        project.verified_group(row, case.root)
        review = dict(actor="ARCH", sha=HEAD, decision="APPROVED", receipt="flow and return checked")
        for invalid in (None, dict(review, actor="OC"), dict(review, sha=BASE),
                        dict(review, decision="PENDING"), dict(review, receipt=" ")):
            evidence["arch_ux"] = invalid
            with self.assertRaisesRegex(c.Block, "ARCH UX review"):
                project.verified_group(row, case.root)
        evidence["arch_ux"] = review
        project.verified_group(row, case.root)
        jobs = merge["workflows"]
        jobs.append(dict(jobs[0], status="FAILURE"))
        with self.assertRaisesRegex(c.Block, "post-merge"):
            project.verified_group(row, case.root)
        jobs.pop()
        product = next(job for job in jobs if job["workflow"]=="project-ci.yml")
        product["basis"] = "MERGE_REUSED:999"
        with self.assertRaisesRegex(c.Block, "post-merge"):
            project.verified_group(row, case.root)
        product["basis"] = "MERGE_REUSED:"+str(runs["project-ci.yml"]["run_id"])
        project.verified_group(row, case.root)

    def test_updated_visual_receipts_cannot_omit_arch_review_or_reopen_history(self):
        case = self.fixture()
        path = "docs/work/evidence/"+PID+"/ACCEPTANCE.json"
        evidence = dict(published_sha=HEAD, owner_acceptance=dict(actor="OWNER", sha=HEAD, decision="ACCEPTED"))
        c.write(case.root, path, evidence)
        case.commit()
        with self.assertRaisesRegex(c.Block, "ARCH UX review"):
            ci.check_visual_updates(case.root, case.base)
        older = c.head(case.root)
        case.write_text("app/label.txt","other work")
        case.commit()
        ci.check_visual_updates(case.root, older)
        evidence["arch_ux"] = dict(actor="ARCH", sha=HEAD, decision="APPROVED", receipt="review")
        c.write(case.root, path, evidence)
        case.commit()
        ci.check_visual_updates(case.root, older)
        approved = c.head(case.root)
        del evidence["arch_ux"]
        c.write(case.root, path, evidence)
        case.commit()
        with self.assertRaisesRegex(c.Block, "ARCH UX review"):
            ci.check_visual_updates(case.root, approved)

    def test_visual_messages_bind_to_reply_and_cannot_hide_unprocessed_result(self):
        task = handoff.dispatch_header(PID, BASE)
        result = handoff.header(handoff.parse(task), "RESULT", HEAD)
        rows = [dict(id=1, body=task), dict(id=2, body=result)]
        note = (f"HH1|i=003|src=OWNER|dst=ARCH|kind=ACCEPT|re=002|id={PID}|base={BASE}"
                f"|head={HEAD}|ref=.harness/packets/{PID}.json")
        for wrong in (note.replace("OWNER","OC"), note.replace("dst=ARCH","dst=OC"),
                      note.replace(PID,"F-002"), note.replace(BASE,HEAD), note.replace(HEAD,BASE)):
            with self.subTest(wrong=wrong), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(handoff.latest_record(rows+[dict(id=3, body=wrong)])["kind"],"RESULT")
        for kind in ("FEEDBACK", "VISUAL_PENDING", "ACCEPT"):
            chain = rows+[dict(id=3,body=note.replace("ACCEPT",kind))]
            self.assertEqual(handoff.pending(chain,"ARCH",PID,BASE,"001")["message"]["kind"],"RESULT")
            self.assertEqual(handoff.pending(chain,"ARCH",PID,BASE,"002")["message"]["kind"],kind)
        block = handoff.header(handoff.parse(task), "BLOCK")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(handoff.latest_record([rows[0],dict(id=2,body=block),
                            dict(id=3,body=note.replace("|head="+HEAD,""))])["kind"],"BLOCK")
        # The OWNER label alone never grants the sender that role.
        profile = dict(schema=2, repository="example/project", actors={"OC":["dev"]})
        issue = dict(state="open", title="[HH1] "+PID)
        comments = [dict(body=note, user=dict(login="dev"))]
        with patch.object(handoff, "profile", return_value=profile), \
             patch.object(handoff, "read", return_value=dict(issue=1)), \
             patch.object(handoff, "gh_json", side_effect=[issue, comments]), \
             self.assertRaisesRegex(c.Block, "unexpected HH1 author"):
            handoff.live_comments(None)
