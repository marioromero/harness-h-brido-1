"""Profile 2 visual packets in real disposable repositories. No consumer or service."""
from pathlib import Path
import unittest
from unittest.mock import patch

import test_adaptive as fixtures
import test_contracts_v3 as contracts
from harness import __version__, common, context, design, gates, handoff, project, remote

PID = fixtures.PID
GUIDE = "docs/harness/FRONTEND-EXECUTION.md"
HELP = dict(id="help", source="app/help.js", variants=["hint"], gallery_locator="#help")
VIEW = "docs/project/architecture/views/settings.md"


class VisualFocus(unittest.TestCase):
    def setUp(self):
        case = self.case = fixtures.Adaptive()
        case.setUp()
        self.addCleanup(case.doCleanups)
        p, q = case.ready(web=True)
        self.root = case.root
        mode = common.read(self.root, "templates/project/project.json")["frontend_mode"]
        case.put("project", dict(p, frontend_mode=mode))
        case.write_text(contracts.REF, "Status: APPROVED\nChoice string. BACKEND rejects a second writer. "
                                       "INTEGRATION maps the real conflict and keeps the draft.\n")
        req = case.get("requirements")["items"][0]
        case.put("requirements", dict(schema=2, items=[req["id"]]))
        case.put("requirements/"+req["id"], dict(req, spec_refs=[contracts.REF]))
        hashes = context.lookup(self.root, "group", PID)["contract_hashes"]
        self.q = dict(q, architecture_refs=[contracts.REF], contract_hashes=hashes,
                      out_of_scope="Keep admin flow and adapter unchanged",
                      allowed_paths=["app/label.txt"], acceptance=["Exact visible label fits"],
                      visual_scenarios=["Settings, member, saved example. Open reminders."])

    def approve(self, **changes):
        self.case.put("packets/"+PID, dict(self.q, **changes))
        self.case.commit()
        return handoff.work_packet(self.root, PID)

    def test_literal_and_additional_help_use_small_scope_without_losing_controls(self):
        replacement = dict(path="app/label.txt", old="Helo", new="Hello")
        p, q = self.approve(risk_floor=0, replacements=[replacement])
        self.assertEqual(context.route(self.root, "OC")["focus"]["kind"], "LOCAL")
        self.assertEqual(handoff.claim_work(q, p)["replacements"], [replacement])
        self.case.put(".run/"+PID+"/handoff", dict(base=common.head(self.root)))
        self.case.write_text("app/label.txt", "Hello wrld\n")
        self.assertEqual(remote.literal_check(self.root, PID)["status"], "EDITED_ONLY")

        # The new dispatch is on a clean synthetic base with help already in the kit.
        source = self.case.write_text(HELP["source"], "export const help = 'approved';\n")
        kit = self.case.get("design")
        kit["sources"].append(dict(path=HELP["source"], sha256=design.source_digest(source)))
        kit["components"].append(HELP)
        self.case.put("design", kit)
        self.case.write_text("app/settings.js", "help('Timezone')\n")
        self.approve(components=["help"], allowed_paths=["app/settings.js"],
                     acceptance=["Open Help for reminders without toggling the setting"])
        task = dict(id=1, body=handoff.dispatch_header(PID, common.head(self.root)))
        with patch.object(handoff, "live_comments", return_value=(self.case.get("state"), [task])), \
             patch("harness.publication.recover", return_value={"status":"READY_TO_CLAIM"}):
            work = handoff.live(self.root, "OC", True)["work"]
        self.assertEqual(work["version"], __version__)
        self.assertEqual(work["focus"]["kind"], "REUSE")
        self.assertEqual(work["focus"]["kit"], {"help": ["app/help.js", "#help"]})
        self.assertEqual(work["out_of_scope"], self.q["out_of_scope"])
        self.assertEqual(work["visual_scenarios"], self.q["visual_scenarios"])
        route = context.route(self.root, "OC")
        self.assertNotIn(GUIDE, route["read_now"])
        self.assertIn(contracts.REF, route["read_now"])
        self.case.write_text("app/settings.js", "help('Timezone')\nhelp('Reminders')\n")
        p, q, registry = project.packet(self.root, PID)
        self.assertEqual(common.changed_names(self.root), ["app/settings.js"])
        self.assertEqual({g["id"] for g in gates.plan_for_packet(self.root, p, q, registry) if g["mandatory"]},
                         {"HH-SCOPE", "HH-DIFF", "G-TEST", "G-BUILD"})

    def test_new_component_then_prepared_flow_and_risk_escalation(self):
        self.case.write_text(VIEW, "Status: APPROVED\nSettings, inline help and feedback\n")
        view = dict(ui_scope="DESIGN", risk_floor=2, architecture_refs=[VIEW, contracts.REF],
                    allowed_paths=["app/"], start_files=["app/settings.js"])
        p, q = self.approve(**view, new_components=[HELP], design_changes=[HELP["source"]])
        self.assertEqual(q["focus"]["kind"], "COMPONENT")
        self.assertIn(GUIDE, context.route(self.root, "OC")["read_now"])
        scenario = ["Member, prepared conflict. Open settings. Choice remains visible."]
        p, q = self.approve(**view, visual_scenarios=scenario)
        self.assertEqual(q["focus"]["kind"], "FLOW")
        self.assertEqual(handoff.claim_work(q, p)["visual_scenarios"], scenario)
        self.assertIn("Prepared responses", q["focus"]["boundary"])
        for phase in ("BACKEND", "INTEGRATION"):
            policy = context.focus(p, dict(self.q, stage=phase))
            self.assertEqual(policy["kind"], phase)
            self.assertNotIn("boundary", policy)
        for opts in (dict(risks=["privacy"]), dict(allowed_paths=["app/auth/form.js"]),
                     dict(allowed_paths=["tests/unclassified.js"])):
            p, q = self.approve(**opts)
            self.assertEqual(handoff.claim_work(q, p)["effective_floor"], 3)
            self.assertEqual(context.route(self.root, "OC")["focus"]["kind"], "CRITICAL")

    def test_missing_limits_scope_or_authority_and_ambiguous_text_stop_arch(self):
        for message, opts in (
            ("out_of_scope", dict(out_of_scope=" ")),
            ("start_files", dict(allowed_paths=["app/"])),
            ("outside approved", dict(allowed_paths=["app/"], start_files=["app/backend/service.py"])),
            ("outside approved", dict(allowed_paths=["app/backend/service.py"])),
            ("ambiguous objective", dict(risk_floor=0, replacements=[
                dict(path="app/label.txt", old="not here", new="Updated")])),
            ("exact path", dict(risk_floor=0, replacements=[{}])),
        ):
            with self.subTest(opts=opts), self.assertRaisesRegex(common.Block, message):
                self.approve(**opts)
        req = self.case.get("requirements/R-001")
        self.case.put("requirements/R-001", dict(req, spec_refs=[]))
        with self.assertRaisesRegex(common.Block, "BACKEND.*INTEGRATION.*R-001"):
            self.approve(architecture_refs=[], contract_hashes={})

    def test_prior_receipt_read_once_per_pass_and_never_cached_across_edits(self):
        flow = contracts.Agreements()
        flow.setUp()
        self.addCleanup(flow.doCleanups)
        for gid in flow.ids[:2]:
            flow.accept(flow.dispatch(gid))
        flow.dispatch("B-001")
        original = Path.read_bytes
        reads = []
        def counted(path):
            if path.parent.name == "packets":
                reads.append(path.name)
            return original(path)
        with patch.object(Path, "read_bytes", counted):
            project.packet(flow.root, "B-001")
            self.assertCountEqual(reads, ["F-001.json", "F-002.json"])
            flow.case.write_text(".harness/packets/F-001.json", "{}\n")
            with self.assertRaisesRegex(common.Block, "published packet changed"):
                project.packet(flow.root, "B-001")
