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
        self.assertEqual(row["matches"], [{"count": 20, "lines": [2, 3, 4]}])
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
