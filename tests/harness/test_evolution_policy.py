"""Dispatch and context behavior in disposable UI projects."""
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest import mock

import test_adaptive as fixtures
from harness import common, context, project

ROOT = Path(__file__).resolve().parents[2]


class NewProjectPolicy(unittest.TestCase):
    def test_new_project_receives_shared_policy_and_local_contract(self):
        source = ROOT / "templates/project/UX.md"
        with tempfile.TemporaryDirectory() as tmp, mock.patch("harness.vault.prepare"):
            root = Path(tmp)
            shutil.copytree(ROOT / "templates", root / "templates")
            project.init(root,name="New UI",repository="example/new-ui",branch="main",
                         ui="web",database=False,opencode_major=2)
            ux = root / "docs/project/UX.md"
            self.assertEqual(source.read_bytes(), ux.read_bytes())
            self.assertIn("ARCH-UX.md",ux.read_text(encoding="utf-8"))
            self.assertEqual(common.profile(root)["ux_direction"],"ARCH")
            for key in ("owner_acceptance", "arch_ux"):
                self.assertIsNone(common.read(root,"templates/acceptance.json")[key])
            self.assertEqual(common.read(root,".harness/state.json")["phase"],"ONBOARDING")


class EvolutionPolicy(unittest.TestCase):
    def setUp(self):
        self.case = fixtures.Adaptive()
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)
        with mock.patch("harness.vault.prepare"):
            _, self.packet = self.case.ready(web=True, level=2)

    def test_integration_design_cannot_bypass_visual_acceptance(self):
        case, packet = self.case, self.packet
        # The original requirement alone would not trigger a visual gate.
        req = case.get("requirements")
        req["items"][0].update(ui=False, backend=False)
        case.put("requirements", req)
        group = dict(case.get("roadmap")["groups"][0], stage="INTEGRATION", visual_required=False)
        case.put("roadmap", dict(schema=1, groups=[group]))
        plans = case.get("milestones")
        plans["plans"][0]["total"] = [group["id"]]
        case.put("milestones", plans)
        case.put("state", dict(case.get("state"), phase="INTEGRATION"))
        view = "docs/project/architecture/views/detail.md"
        case.write_text(view, "Status: APPROVED\nOpen detail from the list and restore selection on return.\n")
        packet.update(stage="INTEGRATION", ui_scope="DESIGN", architecture_refs=[view])
        case.put("packets/" + packet["id"], packet)
        with self.assertRaisesRegex(common.Block, "UI DESIGN requires owner visual acceptance"):
            project.validate(case.root)
        group["visual_required"] = True
        case.put("roadmap", dict(schema=1, groups=[group]))
        self.assertEqual(project.validate(case.root), "PROJECT_CONTRACTS_VALID")

    def test_shared_update_refreshes_retained_policy_without_regenerating_views(self):
        case = self.case
        case.put("state", dict(case.get("state"), status="READY", active_packet=None,
                               issue=None, next_actor="ARCH", next_group=fixtures.PID))
        view = "docs/project/architecture/views/detail.md"
        case.write_text(view, "Status: APPROVED\nLocal decision\n")
        policy = "docs/harness/ARCH-UX.md"
        template = "templates/view-spec.md"
        case.write_text(policy, "Earlier guidance\n")
        case.write_text(template, "Earlier outline\n")
        case.commit()
        before = common.head(case.root)
        retained = context.route(case.root, "ARCH")["read_now"]
        self.assertIn(policy, retained)
        for path in (policy, template):
            shutil.copyfile(ROOT / path, case.root / path)
        case.commit()
        self.assertEqual(project.validate(case.root), "PROJECT_CONTRACTS_VALID")
        route = context.route(case.root, "ARCH", since=before, retained=retained)
        self.assertIn(policy, route["read_now"])
        self.assertIn("docs/project/ARCHITECTURE.md", route["reuse_if_retained"])
        self.assertEqual(case.git("diff", before, "--", ".harness", "docs/project", "opencode.json"), b"")

    def test_untracked_rule_is_never_a_retained_or_executable_decision(self):
        case = self.case
        path = "docs/project/architecture/views/[detail].md"
        with (case.root/".gitignore").open("a", encoding="utf-8") as stream:
            stream.write("docs/project/architecture/views/\n")
        case.put("packets/"+fixtures.PID, dict(self.packet, architecture_refs=[path]))
        case.write_text(path, "Status: APPROVED\nInitial rule\n")
        case.commit()
        base = common.head(case.root)
        case.write_text(path, "Status: APPROVED\nLocal replacement\n")
        route = context.route(case.root, "OC", base, [path])
        self.assertIn(path, route["read_now"])
        with self.assertRaisesRegex(common.Block, "committed"):
            project.packet(case.root, fixtures.PID)
        case.git("--literal-pathspecs", "add", "-f", "--", path)
        case.commit()
        current = common.head(case.root)
        project.packet(case.root, fixtures.PID)
        self.assertIn(path, context.route(case.root, "OC", current, [path])["reuse_if_retained"])
        case.write_text(path, "Status: APPROVED\nAltered rule\n")
        case.git("--literal-pathspecs", "add", "-f", "--", path)
        case.write_text(path, "Status: APPROVED\nLocal replacement\n")
        self.assertIn(path, context.route(case.root, "OC", current, [path])["read_now"])

    def test_conflicting_view_or_backend_status_cannot_authorize_work(self):
        for location in ("views/detail", "backend/B-001"):
            ref = "docs/project/architecture/"+location+".md"
            q = dict(self.packet, architecture_refs=[ref])
            for extra in ("Status: APPROVED", "  Status: DRAFT", "Status: SUPERSEDED"):
                self.case.write_text(ref, "Status: APPROVED\nRule\n"+extra+"\n")
                with self.subTest(ref=ref, extra=extra), self.assertRaisesRegex(common.Block, "not approved"):
                    project.architecture_refs(self.case.root, q)
            self.case.write_text(ref, "Status: APPROVED\nRule\n")
            self.assertEqual(project.architecture_refs(self.case.root, q), [ref])
