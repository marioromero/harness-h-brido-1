"""Exercise a disposable project through its actual local gate runner.

The tiny presenter is only a synthetic consumer. Its tests cover a client
contract, never rendered UX, production integrity or human acceptance.
"""
import contextlib
import io
import json
from unittest.mock import patch
import unittest

import test_adaptive as fixtures
from harness import common, context, gates, handoff, project
from harness.__main__ import main, project_ci


CLIENT = '''class Picker:
    def __init__(self, submit):
        self.submit = submit
        self.choice = self.saved = None

    def choose(self, option):
        self.choice = option

    def save(self):
        reply = self.submit(self.choice)
        if reply["status"] == "conflict":
            return "Choose another", self.choice
        self.saved = reply["selection"]
        return "Saved", self.saved

    def summary(self):
        return self.saved
'''

JOURNEY = '''import unittest
from unittest.mock import Mock
from app.picker import Picker


class Journey(unittest.TestCase):
    def test_recover(self):
        submit = Mock(side_effect=[{"status": "conflict"}, {"status": "ok", "selection": "B"}])
        view = Picker(submit)
        view.choose("A")
        self.assertEqual(view.save(), ("Choose another", "A"))
        self.assertIsNone(view.summary())
        view.choose("B")
        self.assertEqual(view.save(), ("Saved", "B"))
        submit.assert_called_with("B")
        self.assertEqual(view.summary(), "B")
        self.assertIsNone(Picker(submit).summary())
'''


class FrontendBoundary(unittest.TestCase):
    def setUp(self):
        case = self.case = fixtures.Adaptive()
        case.setUp()
        self.addCleanup(case.doCleanups)
        p, packet = case.ready(web=True, level=2)
        case.put("project", dict(p, database=False))
        case.put("delivery", dict(case.get("delivery"), database=None))
        self.pid = "F-001-C01"
        self.criteria = ["Keep selection on conflict", "Retry with an alternative and show success"]
        case.put("packets/"+self.pid, dict(packet, id=self.pid, group_id=fixtures.PID,
                 acceptance=self.criteria, visual_scenarios=self.criteria))
        case.put("state", dict(case.get("state"), active_packet=self.pid))
        case.commit()

    def test_correction_routes_outcomes_and_retains_later_obligations(self):
        root = self.case.root
        p, q, registry = project.packet(root, self.pid)
        work = handoff.claim_work(q)
        self.assertEqual(work["acceptance"], self.criteria)
        self.assertEqual(work["visual_scenarios"], self.criteria)
        for actor, guide in (("ARCH", "ARCH-UX"), ("OC", "FRONTEND-EXECUTION")):
            route = context.route(root, actor)
            self.assertIn("docs/harness/"+guide+".md", route["read_now"])
            self.assertEqual(route["group"], fixtures.PID)
        groups = project.roadmap(root, p, project.requirements(root))
        for group in ("B-001", "I-001"):
            self.assertEqual(groups[group]["requirements"], work["requirements"])
        with self.assertRaisesRegex(common.Block, "phase barrier"):
            project.phase_barrier(groups, "BACKEND", root)
        self.case.write_text("app/backend/store.py", "unexpected = True\n")
        with self.assertRaisesRegex(common.Block, "forbidden in FRONTEND"):
            project.packet(root, self.pid)
        registry["G-TEST"]["covers"].remove("contract")
        with self.assertRaisesRegex(common.Block, "coverage missing"):
            gates.plan_for_packet(root, p, q, registry)

    def test_client_owned_rule_needs_its_coverage_without_server_groups(self):
        case = self.case
        requirement = case.get("requirements")["items"][0]
        requirement.update(backend=False, acceptance=["Recover the local draft offline"])
        case.put("requirements", dict(schema=2, items=[requirement["id"]]))
        case.put("requirements/"+requirement["id"], requirement)
        group = case.get("roadmap")["groups"][0]
        case.put("roadmap", dict(schema=2, groups=[group["id"]]))
        case.put("groups/"+group["id"], group)
        plans = case.get("milestones")
        plans["plans"][0]["total"] = [group["id"]]
        case.put("milestones", plans)
        p = case.get("project")
        p["required_categories"].update(FRONTEND=["offline"], BACKEND=[])
        p["phase_paths"]["BACKEND"] = []
        p["phase_forbidden_paths"]["FRONTEND"] = []
        case.put("project", p)
        reg = case.get("gates")
        test = next(g for g in reg["gates"] if g["id"] == "G-TEST")
        test["covers"] = ["test", "offline"]
        case.put("gates", reg)
        q = case.get("packets/"+self.pid)
        q.update(acceptance=requirement["acceptance"], visual_scenarios=requirement["acceptance"])
        case.put("packets/"+self.pid, q)
        case.commit()
        project.packet(case.root, self.pid)
        test["covers"].remove("offline")
        case.put("gates", reg)
        with self.assertRaisesRegex(common.Block, "coverage missing.*offline"):
            project.validate(case.root)

    def test_controlled_conflict_detects_lost_selection_then_recovers(self):
        case = self.case
        case.write_text("app/__init__.py", "")
        case.write_text("app/tests/test_journey.py", JOURNEY)
        before = case.get("state")
        for source, expected in ((CLIENT.replace('"Choose another", self.choice',
                                                 '"Choose another", None'), 1), (CLIENT, 0)):
            case.write_text("app/picker.py", source)
            project.packet(case.root, self.pid)
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                result = project_ci(case.root, packet_specific=True)
            log = output.getvalue()
            self.assertEqual(result, expected, log)
            if expected:
                self.assertIn("test_recover", log)
                self.assertIn("G-TEST FAIL", log)
            else:
                self.assertIn("G-TEST PASS", log)
                self.assertIn("G-BUILD PASS", log)
        self.assertEqual(case.get("state"), before)
        self.assertEqual(case.get("delivery")["services"], {})
        self.assertEqual(set(common.changed_names(case.root)),
                         {"app/__init__.py", "app/tests/test_journey.py", "app/picker.py"})

    def test_claim_and_recovery_keep_every_obligation_once_including_extensions(self):
        case = self.case
        scenarios = [f"Case {i}: teclado y retorno" for i in range(35)] + ["Only here: Escape preserves input"]
        check = dict(id="CHECK-01", path="app/model.py", operation="contains", literals=["value"], mandatory=True)
        q = dict(case.get("packets/"+self.pid), visual_scenarios=scenarios,
                 file_checks=[check], gate_ids=["G-TEST"], local_scope=False)
        case.put("packets/"+self.pid, q)
        case.commit()
        task = {"id": 1, "body": handoff.dispatch_header(self.pid, common.head(case.root))}
        with patch.object(handoff, "live_comments", return_value=(case.get("state"), [task])), \
             patch("harness.publication.recover", return_value={"status": "READY_TO_CLAIM"}), \
             patch.object(gates, "execute", side_effect=AssertionError("claim executed a gate")):
            for flags in ([], [], ["--restore-work"]):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(main(["handoff", "--claim", *flags], case.root), 0)
                result = json.loads(out.getvalue())
                if result["status"] == "RESUME_PENDING" and not flags:
                    self.assertNotIn("work", result)
                    continue
                work = result["work"]
                for field in ("file_checks", "visual_scenarios", "gate_ids", "acceptance", "group_id"):
                    self.assertEqual(work[field], q[field])
                self.assertEqual(work["consult_packet"], ["local_scope"])
                self.assertNotIn("local_scope", work)
                self.assertEqual(out.getvalue().count(scenarios[-1]), 1)
                self.assertEqual(result["message"]["ref"], ".harness/packets/"+self.pid+".json")
                self.assertLess(len(out.getvalue()), len(json.dumps(result, indent=2, ensure_ascii=False)))

    def test_literal_claim_preserves_inherited_scenarios_without_general_reads(self):
        q = self.case.get("packets/"+self.pid)
        q.update(risk_floor=0, replacements=[dict(path="app/label.txt", old="Helo", new="Hello")],
                 visual_scenarios=["No duplicate submission on Enter"])
        work = handoff.claim_work(q)
        self.assertEqual(work["visual_scenarios"], q["visual_scenarios"])
        self.assertEqual(work["replacements"], q["replacements"])
        self.assertNotIn("requirements", work)
