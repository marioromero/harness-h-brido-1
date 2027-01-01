"""Pure-Python regression tests for conceptual view specifications and UX routing."""
from __future__ import annotations

from pathlib import Path
import re
import shutil
import tempfile
import unittest
from unittest import mock

import test_adaptive as fixtures
from harness import common as c, context as ctx, design, handoff, project as p

ROOT = Path(__file__).resolve().parents[2]


class ViewSpecsTests(unittest.TestCase):
    def test_backend_template_needs_no_visual_routing_override(self):
        packet = c.read(ROOT, "templates/packet.json")
        self.assertNotIn("visual_review", packet)
        packet.update(stage="BACKEND", ui_scope="NONE")
        p.ui_scope({"schema": 2, "ui": "web", "ux_direction": "ARCH"}, packet, [])

    def test_functional_constraint_in_scenario_reaches_implementation(self):
        packet = c.read(ROOT, "templates/packet.json")
        packet.update(acceptance=["Edit the record"], visual_scenarios=["Escape keeps the draft"],
                      gate_ids=["UI-TEST"], file_checks=[{"id": "check"}])
        work = handoff.claim_work(packet)
        self.assertEqual(work["visual_scenarios"], ["Escape keeps the draft"])
        self.assertEqual(work["acceptance"], packet["acceptance"])
        self.assertEqual(work["gate_ids"], ["UI-TEST"])
        self.assertEqual(work["file_checks"], packet["file_checks"])

    def test_view_spec_template_is_conceptual_and_code_free(self):
        tpl = ROOT / "templates/view-spec.md"
        self.assertTrue(tpl.is_file(), "templates/view-spec.md must exist")
        text = tpl.read_text(encoding="utf-8")
        self.assertRegex(text, r"(?m)^Status: DRAFT\s*$")
        self.assertNotIn("```", text, "view-spec template must not embed source-code blocks")
        for heading in (
            "## 1. Purpose, actors and entry context",
            "## 2. Process-based flow and decision hierarchy",
            "## 3. Ordered screen composition and element inventory",
            "## 4. Progressive disclosure and exceptional operations",
            "## 5. Permitted microcopy and visual economy",
            "## 6. States, work preservation, accessibility and responsive behavior",
            "## 7. Anti-degradation plan and visual acceptance criteria",
        ):
            self.assertIn(heading, text)

    def test_design_is_resolved_internally(self):
        for name in ("ARCH-UX", "ARCHITECT", "DESIGN-TRIAGE", "DESIGN-AND-FRONT-FIRST",
                     "FRONTEND-EXECUTION", "ONBOARDING"):
            guide = (ROOT / "docs/harness" / (name + ".md")).read_text(encoding="utf-8")
            self.assertNotRegex(guide, r"https?://|ux-knowledge")
        arch = (ROOT / "docs/harness/ARCH-UX.md").read_text(encoding="utf-8")
        self.assertIn("Reuse a settled decision", arch)
        self.assertIn("Never consult external pattern sites", arch)

    def test_approved_design_reaches_oc_offline_in_two_domains(self):
        # Exercise actual validation and routing, without purporting to evaluate a rendered app.
        cases = (
            ("library", "Create book above Search", "Acknowledge and locate book outside filter"),
            ("greenhouse", "Edit sensor in one modal", "Cancel returns focus without changing range"),
        )
        for domain, action, recovery in cases:
            with self.subTest(domain=domain), mock.patch("harness.vault.prepare"):
                case = fixtures.Adaptive()
                case.setUp()
                self.addCleanup(case.doCleanups)
                _, packet = case.ready(web=True, level=2)
                path = f"docs/project/architecture/views/{domain}.md"
                view = case.write_text(path, f"Status: APPROVED\n{action}\n{recovery}\n")
                packet.update(ui_scope="DESIGN", architecture_refs=[path], components=["button"],
                              acceptance=[action], visual_scenarios=[recovery])
                case.put("packets/" + fixtures.PID, packet)
                case.commit()
                with mock.patch("socket.socket.connect", side_effect=AssertionError("network lookup")):
                    self.assertNotIn("ux-knowledge", design.prompt(case.root))
                    _, approved, _ = p.packet(case.root, fixtures.PID)
                    work = handoff.claim_work(approved)
                    for key in ("architecture_refs", "components", "acceptance", "visual_scenarios"):
                        self.assertEqual(work[key], packet[key])
                    route = ctx.route(case.root, "OC")["read_now"]
                    self.assertIn(path, route)
                    self.assertIn("docs/harness/FRONTEND-EXECUTION.md", route)
                    self.assertNotIn("docs/harness/ARCH-UX.md", route)
                    self.assertNotIn("ux-knowledge", str(work))
                    view.write_text("Status: DRAFT\n", encoding="utf-8")
                    with self.assertRaisesRegex(c.Block, "not approved"):
                        p.packet(case.root, fixtures.PID)

    def test_entity_tabs_and_cross_screen_consistency_contract(self):
        arch = (ROOT / "docs/harness/ARCH-UX.md").read_text(encoding="utf-8")
        execution = (ROOT / "docs/harness/FRONTEND-EXECUTION.md").read_text(encoding="utf-8")
        template = (ROOT / "templates/view-spec.md").read_text(encoding="utf-8")
        self.assertIn("## Entity information architecture — category tabs", arch)
        self.assertIn("**Product-wide consistency:**", arch)
        self.assertIn("defer independent heavy/secondary queries", arch)
        self.assertIn("approved control/navigation pattern", execution)
        self.assertNotIn("## Entity information architecture", execution)
        self.assertIn("initial vs. on activation", template)
        self.assertIn("analogous accepted screen/shared pattern", template)

    def test_edit_and_result_rules_reach_design_and_execution(self):
        def read(path):
            return (ROOT / path).read_text(encoding="utf-8")

        arch = read("docs/harness/ARCH-UX.md")
        for clause in ("bounded modal", "lower-corner toast", "acknowledgement modal",
                       "Always collapsed initially", "Create action next to the title",
                       "dedicated page for repeated rows", "frequent draft saves",
                       "4.5:1 contrast", "Header checkbox selects this page",
                       "Immediate reversible binary change", "Change applied with Save",
                       "reduced motion", "filters exclude it", "open it on activation or tap",
                       "approved project rule takes precedence", "whole rendered task"):
            self.assertIn(clause, arch)
        self.assertIn("approved exceptions", read("templates/project/UX.md"))
        self.assertIn("what must be absent", read("templates/view-spec.md"))
        self.assertIn("absence of obsolete forms", read("docs/harness/FRONTEND-EXECUTION.md"))

    def test_no_product_domain_leaks_in_base_generator(self):
        forbidden = re.compile(r"\blogsalud\b|\b8127\b|\bD-071\b|\bF-007\b|\bF-003-C10\b", re.I)
        for folder in ("docs/harness", "templates", ".opencode", "harness"):
            for path in (ROOT / folder).rglob("*"):
                if path.is_file() and path.suffix in {".md", ".py", ".json"}:
                    self.assertIsNone(
                        forbidden.search(path.read_text(encoding="utf-8")),
                        f"project-specific leak found in {path.relative_to(ROOT)}",
                    )

    @mock.patch.object(ctx, "head", return_value="a"*40)
    @mock.patch("harness.vault.prepare")
    def test_routes_respect_platform_and_actual_scope(self, _vault, _head):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(ROOT / "templates", root / "templates")
            p.init(root, name="Test", repository="example/fixture", branch="main",
                   ui="none", database=False, opencode_major=2)
            readiness = c.read(root, ".harness/readiness.json")
            for key in ("repository","specification","architecture"):
                readiness["checks"][key]=dict(status="PASS",actor="ARCH",observed_at="today",evidence=key)
            c.write(root, ".harness/readiness.json", readiness)
            hint = ctx.route(root)
            self.assertEqual(hint["first_incomplete"],"design")
            self.assertNotIn("docs/harness/DESIGN-TRIAGE.md",hint["read_now"])
            profile = c.read(root, ".harness/project.json")
            c.write(root, ".harness/project.json", dict(profile,ui="native"))
            self.assertIn("docs/harness/DESIGN-TRIAGE.md",ctx.route(root)["read_now"])
            c.write(root, ".harness/state.json", dict(status="ACTIVE",phase="INTEGRATION",active_packet="I-001"))
            path=".harness/packets/I-001.json"
            q=dict(id="I-001",stage="INTEGRATION",risk_floor=1,risks=[],ui_scope="NONE")
            c.write(root,path,q)
            for actor in ("ARCH","OC"):
                route=ctx.route(root,actor)["read_now"]
                self.assertTrue(set(route).isdisjoint({"docs/project/UX.md","docs/harness/ARCH-UX.md",
                                                      "docs/harness/FRONTEND-EXECUTION.md"}))
            with self.assertRaisesRegex(c.Block,"nonvisual integration"):
                p.ui_scope(profile | {"ui":"native"},q,["docs/project/architecture/views/detail.md"])
            c.write(root,path,dict(q,ui_scope="PRESERVE",components=["picker"]))
            arch,oc = (ctx.route(root,actor) for actor in ("ARCH","OC"))
            self.assertIn("docs/project/UX.md",arch["read_now"])
            self.assertIn("docs/harness/ARCH-UX.md",arch["read_now"])
            self.assertIn("docs/harness/FRONTEND-EXECUTION.md",oc["read_now"])
            self.assertNotIn("docs/harness/ARCH-UX.md",oc["read_now"])
            self.assertEqual(oc["components"],["picker"])

    def test_architecture_refs_validates_nested_view_specs_and_claim_routes_them(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch("harness.vault.prepare"):
            root = Path(tmp)
            shutil.copytree(ROOT / "templates", root / "templates")
            p.init(
                root,
                name="UI Fixture",
                repository="example/ui-fixture",
                branch="main",
                ui="web",
                database=False,
                opencode_major=2,
            )
            view_rel = "docs/project/architecture/views/booking-form.md"
            view_file = root / view_rel
            view_file.parent.mkdir(parents=True, exist_ok=True)
            draft_text = (ROOT / "templates/view-spec.md").read_text(encoding="utf-8")
            view_file.write_text(draft_text, encoding="utf-8")

            q_view = {
                "id": "F-001",
                "title": "Define booking view",
                "stage": "FRONTEND",
                "ui_scope": "DESIGN",
                "allowed_paths": ["app/"],
                "risk_floor": 2,
                "risks": [],
                "review_required": False,
                "acceptance": ["renders ordered process flow"],
                "visual_scenarios": ["complete booking flow"],
                "architecture_refs": [view_rel],
            }
            with self.assertRaisesRegex(c.Block, "not approved"):
                p.architecture_refs(root, q_view)

            approved_text = draft_text.replace("Status: DRAFT", "Status: APPROVED", 1)
            for empty in (approved_text, "Status: APPROVED\n", "# Item\nStatus: APPROVED\n<!-- TODO -->"):
                view_file.write_text(empty, encoding="utf-8")
                with self.assertRaisesRegex(c.Block, "complete the view"):
                    p.architecture_refs(root, q_view)
            view_file.write_text("Status: APPROVED\nOpen booking from the list and restore focus on return.\n", encoding="utf-8")
            self.assertEqual(p.architecture_refs(root, q_view), [view_rel])

            profile=c.read(root,".harness/project.json")
            p.ui_scope(profile,q_view,[view_rel])
            with self.assertRaisesRegex(c.Block,"approved view"):
                p.ui_scope(profile,q_view,[])
            with self.assertRaisesRegex(c.Block,"declare ui_scope"):
                p.ui_scope(profile,{k:v for k,v in q_view.items() if k!="ui_scope"},[])
            with self.assertRaisesRegex(c.Block,"risk floor"):
                p.ui_scope(profile,dict(q_view,risk_floor=0),[view_rel])
            with self.assertRaisesRegex(c.Block,"visual scenarios"):
                p.ui_scope(profile,dict(q_view,visual_scenarios=[]),[view_rel])
            with self.assertRaisesRegex(c.Block,"nonvisual integration"):
                p.ui_scope(profile,dict(q_view,ui_scope="NONE"),[])
            p.ui_scope(profile,dict(q_view,ui_scope="PRESERVE"),[])
            p.ui_scope(dict(profile,ux_direction=None),{k:v for k,v in q_view.items() if k!="ui_scope"},[])
            work = handoff.claim_work(q_view)
            self.assertEqual(work["ui_scope"],"DESIGN")
            self.assertEqual(work["architecture_refs"], [view_rel])

            # Minor literal fixes remain lightweight and do not require view specs.
            q_literal = dict(
                q_view,
                id="F-001-C01",
                risk_floor=0,
                ui_scope="PRESERVE",
                architecture_refs=[],
                replacements=[{"path": "app/view.ts", "old": "Typo", "new": "Fixed"}],
            )
            self.assertEqual(p.architecture_refs(root, q_literal), [])
            self.assertNotIn("architecture_refs", handoff.claim_work(q_literal))

            # Context routing includes ARCH-UX.md for ARCH in READY UI phase
            # and routes the approved view spec to both ARCH and OC when active.
            c.write(
                root,
                ".harness/state.json",
                {
                    "schema": 1,
                    "phase": "FRONTEND",
                    "status": "READY",
                    "active_packet": None,
                    "issue": None,
                    "next_actor": "ARCH",
                    "last_consumed": None,
                    "next_group": "F-001",
                },
            )
            with mock.patch.object(ctx, "head", return_value="a" * 40):
                arch_ready = ctx.route(root, "ARCH")
                self.assertIn("docs/harness/ARCH-UX.md", arch_ready["read_now"])

                c.write(root, ".harness/packets/F-001.json", q_view)
                c.write(
                    root,
                    ".harness/state.json",
                    {
                        "schema": 1,
                        "phase": "FRONTEND",
                        "status": "ACTIVE",
                        "active_packet": "F-001",
                        "issue": 1,
                        "next_actor": "OC",
                        "last_consumed": None,
                        "next_group": None,
                    },
                )
                for actor in ("ARCH", "OC"):
                    active_route = ctx.route(root, actor)
                    self.assertIn(".harness/packets/F-001.json", active_route["read_now"])
                    self.assertIn(view_rel, active_route["read_now"])
                    self.assertIn("docs/harness/ARCH-UX.md" if actor=="ARCH" else "docs/harness/FRONTEND-EXECUTION.md", active_route["read_now"])
                    self.assertNotIn("docs/harness/FRONTEND-EXECUTION.md" if actor=="ARCH" else "docs/harness/ARCH-UX.md", active_route["read_now"])
                # A literal correction still bypasses both long role-specific UI documents.
                q_literal["id"]="F-001"
                c.write(root,".harness/packets/F-001.json",q_literal)
                quick=ctx.route(root,"OC")
                self.assertNotIn("docs/harness/ARCH-UX.md",quick["read_now"])
                self.assertNotIn("docs/harness/FRONTEND-EXECUTION.md",quick["read_now"])
                # The same claim cannot use the lightweight route for a structural redesign.
                c.write(root,".harness/packets/F-001.json",dict(q_literal,ui_scope="DESIGN"))
                with self.assertRaisesRegex(c.Block,"approved view"):
                    ctx.route(root,"OC")


if __name__ == "__main__":
    unittest.main()
