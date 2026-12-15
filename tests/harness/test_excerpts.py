"""Exercise the optional multi-file reader on disposable Git repositories."""
import contextlib
import io
import json
import unittest

import test_adaptive as fixtures
from harness import common, context
from harness.__main__ import main


class Excerpts(unittest.TestCase):
    def setUp(self):
        case = fixtures.Adaptive()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.ready(level=2)
        self.case = case
        self.root = case.root

    def test_batch_reads_worktree_merges_windows_and_reports_misses(self):
        self.case.write_text("app/model.py", "first\nstartHere()\nnextLine()\n" + "x\n"*10 + "unrelated")
        before = self.case.git("status", "--porcelain")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(["context", "--excerpt", "app/model.py", "startHere",
                "--excerpt", "app/model.py", "nextLine", "--excerpt", "app/label.txt", ".*"], self.root), 0)
        code, missing = json.loads(out.getvalue())
        self.assertEqual(code["excerpt"].count("startHere"), 1)
        self.assertNotIn("unrelated", code["excerpt"])
        self.assertEqual(code["matches"][1]["lines"], [3])
        self.assertEqual(missing["matches"], [{"count": 0, "lines": []}])
        self.assertEqual(missing["excerpt"], "")
        self.assertEqual(before, self.case.git("status", "--porcelain"))

    def test_rejects_unsafe_requests_without_partial_output(self):
        self.case.write_text("app/untracked.py", "test")
        for path in ["app/../x", ".harness/state.json", "app/.env", "app/a.key",
                     "app/untracked.py", "app/", "app/*", "app/missing.py"]:
            with self.subTest(path=path), self.assertRaises(common.Block):
                context.excerpts(self.root, [("app/model.py", "value"), (path, "test")])
        for value in ["\0binary", "-----BEGIN PRIVATE KEY-----", "x"*1048577]:
            self.case.write_text("app/model.py", value)
            with self.assertRaises(common.Block):
                context.excerpts(self.root, [("app/model.py", "x")])

    def test_redaction_and_limits(self):
        path = "app/model.py"
        self.case.write_text(path, "API_TOKEN=hidden\n" + ("find " + "z"*500 + "\n")*20)
        row, = context.excerpts(self.root, [(path, "find"), (path, "find")])
        self.assertEqual(row["matches"], [{"count": 20, "lines": [2, 3, 4],
                                          "more_lines": list(range(5, 17)), "last_line": 21}])
        self.assertNotIn("hidden", row["excerpt"])
        self.assertIn("...", row["excerpt"])
        for inputs in [[], [(path, " ")], [(path, "find")]*17]:
            with self.assertRaises(common.Block):
                context.excerpts(self.root, inputs)

    def test_omissions_are_visible_and_later_files_still_get_space(self):
        a, b = "app/model.py", "app/label.txt"
        self.case.write_text(a, "".join(f"line{i} " + "x"*290 + "\n" for i in range(100)))
        first, second = context.excerpts(self.root, [(a, f"line{i} ") for i in (10, 40, 70)] + [(b, "Helo")])
        self.assertGreater(first["omitted_lines"], 0)
        self.assertEqual(first["matches"][-1]["lines"], [71])
        self.assertIn("Helo", second["excerpt"])
        self.assertLessEqual(len(first["excerpt"]), 8000)

    def test_refuses_redirected_source(self):
        model = self.root / "app/model.py"
        model.unlink()
        try:
            model.symlink_to("label.txt")
        except OSError:
            self.skipTest("symlink creation unavailable")
        with self.assertRaises(common.Block):
            context.excerpts(self.root, [("app/model.py", "Helo")])

    def test_refuses_inactive_packet(self):
        self.case.put("state", dict(self.case.get("state"), active_packet=None))
        with self.assertRaises(common.Block):
            context.excerpts(self.root, [("app/model.py", "value")])

    def trial(self, **changes):
        c = self.case
        q = c.get("packets/F-001")
        c.put("state", dict(c.get("state"), status="READY", active_packet=None,
                            next_actor="ARCH", next_group="F-001"))
        c.git("switch", "-qc", "pilot")
        c.commit()
        q.update(id="F-001-H", trial_only=True, group_id="F-001", allowed_paths=["app/model.py"],
                 experiment=dict(mode="LOCAL_ONLY", authority="ARCH fixture", base_branch="pilot",
                                 product_base_sha=common.head(self.root)))
        q.update(changes)
        c.put("packets/F-001-H", q)
        c.commit()
        return q["id"], common.head(self.root)

    def test_trial_cli_is_read_only_and_explicit(self):
        ident, rev = self.trial()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(["context", "--trial", ident, rev,
                                   "--excerpt", "app/model.py", "value"], self.root), 0)
        self.assertEqual(json.loads(out.getvalue())[0]["path"], "app/model.py")
        self.assertEqual(self.case.git("status", "--porcelain"), b"")
        self.assertIsNone(self.case.get("state")["active_packet"])
        for trial, name in [(None, "app/model.py"), ((ident, "0"*40), "app/model.py"),
                            ((ident, rev), "app/label.txt")]:
            with self.assertRaises(common.Block):
                context.excerpts(self.root, [(name, "value")], trial)
        self.case.git("switch", "-qc", "wrong")
        with self.assertRaises(common.Block):
            context.trial_scope(self.root, ident, rev)

    def test_trial_rejects_dirty_or_mixed_dispatch(self):
        ident, rev = self.trial()
        self.case.write_text("app/model.py", "extra change")
        with self.assertRaises(common.Block):
            context.trial_scope(self.root, ident, rev)
        self.case.git("commit", "--amend", "-aq", "--no-edit")
        with self.assertRaises(common.Block):
            context.trial_scope(self.root, ident, common.head(self.root))

    def test_trial_requires_explicit_approval(self):
        trial = self.trial(status="DRAFT")
        with self.assertRaises(common.Block):
            context.trial_scope(self.root, *trial)

    def test_trial_cannot_dispatch_as_product(self):
        from harness.project import packet
        self.case.put("packets/F-001", dict(self.case.get("packets/F-001"), trial_only=True))
        with self.assertRaisesRegex(common.Block, "local trial"):
            packet(self.root, "F-001", execution=False)

    def test_locations_respect_overlaps_and_clipping(self):
        path = "app/model.py"
        self.case.write_text(path, "hit\nhit\nhit\nhit\n" + "\n"*12 + "hit\n" + "z"*305 + "hit")
        row, = context.excerpts(self.root, [(path, "hit")])
        self.assertEqual(row["location_only"], [17, 18])
        row, = context.excerpts(self.root, [(path, "hit"), (path, "zhit")])
        self.assertNotIn("location_only", row)
        self.assertEqual(row["clipped_lines"], [18])

    def test_ranges_are_exact_merged_and_redacted(self):
        path = "app/model.py"
        self.case.write_text(path, "outside\nkeep\nAPI_TOKEN=hidden\nother\nlast\n")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["context", "--lines", path, "5,2-3",
                                   "--lines", path, "2", "--lines", "app/label.txt", "1"], self.root), 0)
        a, b = json.loads(out.getvalue())
        self.assertEqual([r.split()[0] for r in a["excerpt"].splitlines()], ["2","3","5"])
        self.assertNotIn("hidden", a["excerpt"])
        self.assertEqual(b["excerpt"], "1 Helo wrld")

    def test_ranges_reject_invalid_and_unsafe_requests(self):
        path = "app/model.py"
        self.case.write_text(path, "x\n"*400)
        for spec in ("0", "1-", "3-2", "1,","1-301","401-701", "1:2", "1, 2", "1,"*16+"2"):
            with self.subTest(spec=spec), self.assertRaises(common.Block):
                context.excerpts(self.root, [(path, spec)], ranges=True)
        with self.assertRaises(common.Block):
            context.excerpts(self.root, [(path, "1"), (".harness/state.json", "1")], ranges=True)

    def test_trial_lines_remain_pinned(self):
        trial = self.trial()
        path = "app/model.py"
        row, = context.excerpts(self.root, [(path, "1")], trial, ranges=True)
        self.assertEqual(row["excerpt"], "1 " + (self.root/path).read_text().splitlines()[0])
        with self.assertRaises(common.Block):
            context.excerpts(self.root, [(path, "1")], (trial[0], "0"*40), ranges=True)

    def test_eof_preserves_other_files_and_reports_partial_ranges(self):
        path = "app/model.py"
        self.case.write_text(path, "first\nsecond\nlast")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["context", "--lines", path, "2-5,3,9-11",
                                   "--lines", "app/label.txt", "1"], self.root), 0)
        a, b = json.loads(out.getvalue())
        self.assertEqual(a["line_count"], 3)
        self.assertEqual(a["excerpt"], "2 second\n3 last")
        self.assertEqual(a["trimmed_at_eof"], ["2-5"])
        self.assertEqual(a["past_eof"], ["9-11"])
        self.assertEqual(a["omitted_lines"], 0)
        self.assertEqual(b["excerpt"], "1 Helo wrld")
        self.assertNotIn("trimmed_at_eof", b)
        self.assertNotIn("past_eof", b)

    def test_empty_source_and_outside_only_never_invent_lines(self):
        path = "app/model.py"
        for source, count in [(b"", 0), (b"first\nlast\n", 2), (b"first\r\nlast\r\n", 2)]:
            # Write exact bytes to avoid a second newline conversion on Windows.
            (self.root / path).write_bytes(source)
            row, = context.excerpts(self.root, [(path, "3-6,8")], ranges=True)
            self.assertEqual(row["line_count"], count)
            self.assertEqual(row["past_eof"], ["3-6", "8"])
            self.assertEqual(row["excerpt"], "")
            hit, = context.excerpts(self.root, [(path, "first")])
            self.assertEqual(hit["line_count"], count)

    def test_eof_does_not_bypass_limits_or_redaction(self):
        path = "app/model.py"
        self.case.write_text(path, "API_TOKEN=hidden\n")
        row, = context.excerpts(self.root, [(path, "1-300")], ranges=True)
        self.assertNotIn("hidden", row["excerpt"])
        for spec in ["1-301", "2-302", "2-1", "0-1"]:
            with self.assertRaises(common.Block):
                context.excerpts(self.root, [(path, spec)], ranges=True)
        with self.assertRaises(common.Block):
            context.excerpts(self.root, [(path, "1-5"), (".harness/state.json", "99")], ranges=True)

    def test_trial_overrun_uses_committed_line_count(self):
        trial = self.trial()
        row, = context.excerpts(self.root, [("app/model.py", "1-300")], trial, ranges=True)
        self.assertEqual(row["line_count"], len((self.root/"app/model.py").read_text().splitlines()))
        self.assertEqual(row["trimmed_at_eof"], ["1-300"])
