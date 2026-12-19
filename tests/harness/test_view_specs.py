"""Pure-Python regression tests for conceptual view specifications and UX routing."""
from __future__ import annotations

from pathlib import Path
import re
import shutil
import tempfile
import unittest
from unittest import mock

from harness import common as c, context as ctx, handoff, project as p

ROOT = Path(__file__).resolve().parents[2]


class ViewSpecsTests(unittest.TestCase):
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

    def test_no_product_domain_leaks_in_base_generator(self):
        forbidden = re.compile(r"\blogsalud\b|\b8127\b|\bD-071\b|\bF-007\b|\bF-003-C10\b", re.I)
        for folder in ("docs/harness", "templates", ".opencode", "harness"):
            for path in (ROOT / folder).rglob("*"):
                if path.is_file() and path.suffix in {".md", ".py", ".json"}:
                    self.assertIsNone(
                        forbidden.search(path.read_text(encoding="utf-8")),
                        f"project-specific leak found in {path.relative_to(ROOT)}",
                    )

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
            view_file.write_text(approved_text, encoding="utf-8")
            self.assertEqual(p.architecture_refs(root, q_view), [view_rel])

            work = handoff.claim_work(q_view)
            self.assertEqual(work["architecture_refs"], [view_rel])

            # Minor literal fixes remain lightweight and do not require view specs.
            q_literal = dict(
                q_view,
                id="F-001-C01",
                risk_floor=0,
                architecture_refs=[],
                replacements=[{"path": "app/view.ts", "old": "Typo", "new": "Fixed"}],
            )
            self.assertEqual(p.architecture_refs(root, q_literal), [])
            self.assertNotIn("architecture_refs", handoff.claim_work(q_literal))

            # Context routing includes FRONTEND-EXECUTION.md for ARCH in READY UI phase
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
                self.assertIn("docs/harness/FRONTEND-EXECUTION.md", arch_ready["read_now"])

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
                    self.assertIn(view_rel, active_route["read_now"])
                    self.assertIn("docs/harness/FRONTEND-EXECUTION.md", active_route["read_now"])


if __name__ == "__main__":
    unittest.main()
