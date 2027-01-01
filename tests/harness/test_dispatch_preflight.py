"""ARCH dispatch on a disposable Git checkout, with read-only synthetic GitHub."""
import contextlib
import io
import unittest
from unittest.mock import patch

import test_adaptive as fixtures
from harness import __version__, common, gates, handoff, publication
from harness.__main__ import main

PID = "F-001"


class DispatchPreflight(unittest.TestCase):
    def setUp(self):
        self.case = case = fixtures.Adaptive()
        case.setUp()
        self.addCleanup(case.doCleanups)
        self.profile, self.packet = case.ready()
        case.git("remote", "add", "origin", "https://github.com/example/product.git")
        self.rows = []
        self.api = self.enterContext(patch.object(handoff, "gh_json", side_effect=self.read_issue))
        self.remote = self.enterContext(patch.object(publication, "remote_head", return_value=case.base))
        self.enterContext(patch.object(gates, "execute", side_effect=AssertionError("do not run product gates")))

    def read_issue(self, verb, url):
        self.assertEqual(verb, "api")
        if "/comments?" in url:
            return self.rows
        return dict(number=1, state="open", title="[HH1] "+PID, comments=len(self.rows))

    def emit(self):
        return handoff.emit_task(self.case.root, PID)

    def test_one_consistent_issue_read_per_dispatch_and_no_replay(self):
        header = handoff.dispatch_header(PID, self.case.base)
        first = self.emit()
        self.assertEqual((first["status"], first["header"], first["version"]), ("HEADER_READY", header, __version__))
        self.remote.assert_called_once_with(self.case.root, "main")
        self.rows.append(dict(id=41, body=header, user=dict(login="architect")))
        with patch.object(handoff, "parse", wraps=handoff.parse) as parse:
            self.assertEqual(self.emit()["status"], "ALREADY_DISPATCHED")
            parse.assert_called_once_with(header)
        self.assertEqual(self.api.call_count, 6)  # metadata, one page, stable metadata per read
        self.assertFalse((self.case.root/".harness/.run/corrections").exists())
        self.remote.return_value = "e"*40
        with self.assertRaisesRegex(common.Block, "base changed"):
            self.emit()

    def test_bad_actor_marker_gate_or_critical_plan_fails_before_remote_read(self):
        with contextlib.redirect_stderr(io.StringIO()):
            for args in (["--actor", "OC"], ["--actor", "ARCH", "--claim"]):
                self.assertEqual(main(["handoff", *args, "--emit", PID], root=self.case.root), 1)
        ref = "docs/project/architecture/flow.md"
        self.case.write_text(ref, "Status: APPROVED (R-001)\n")
        self.case.put("packets/"+PID, dict(self.packet, architecture_refs=[ref]))
        self.case.commit()
        with self.assertRaisesRegex(common.Block, "flow.md.*Status: APPROVED"):
            self.emit()
        self.case.write_text(ref, "Status: APPROVED\nR-001\n")
        self.case.put("packets/"+PID, dict(self.packet, gate_ids=["G-UNKNOWN"]))
        self.case.commit()
        with self.assertRaisesRegex(common.Block, "unknown selected gate"):
            self.emit()
        self.case.put("packets/"+PID, dict(self.packet, risks=["privacy"]))
        self.case.put("project", dict(self.profile, critical_gates=[]))
        self.case.commit()
        with self.assertRaisesRegex(common.Block, "critical coverage"):
            self.emit()
        self.api.assert_not_called()
        self.remote.assert_not_called()

    def test_correction_needs_consumed_reply_and_committed_remaining_budget(self):
        header = handoff.dispatch_header(PID, self.case.base)
        reply = handoff.header(handoff.parse(header), "BLOCK")
        self.rows.extend([dict(id=41, body=header, user=dict(login="architect")),
                          dict(id=42, body=reply+'\nHH1-BUDGET {"group":"F-001","epoch":0,"failures":["a"]}',
                               user=dict(login="dev"))])
        with self.assertRaisesRegex(common.Block, "consume the latest"):
            self.emit()
        self.case.put("state", dict(self.case.get("state"), last_consumed="002"))
        roadmap = self.case.get("roadmap")
        for failures, reason in (([], "commit all pending"), (["a"], None), (["a","b","c"], "exhausted")):
            roadmap["groups"][0]["correction_budget"] = dict(epoch=0, failures=failures)
            self.case.put("roadmap", roadmap)
            self.case.commit()
            self.remote.return_value = common.head(self.case.root)
            if reason:
                with self.assertRaisesRegex(common.Block, reason):
                    self.emit()
            else:
                self.assertIn("kind=CORRECTION|re=002", self.emit()["header"])
