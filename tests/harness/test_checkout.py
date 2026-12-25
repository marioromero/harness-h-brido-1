import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from harness import common as c, doctor, publication


class CheckoutTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()/"dev"
        self.root.mkdir()
        self.git=lambda *args:c.git(self.root,*args)
        self.git("init","-b","main")
        self.git("config","user.email","fixture@example.invalid")
        self.git("config","user.name","Fixture")
        self.git("config","--local","harness.devRoot",str(self.root))
        (self.root/".harness").mkdir()
        (self.root/".harness/state.json").write_text(json.dumps({"status":"READY"}))
        self.git("add",".")
        self.git("commit","-m","base")
        self.git("remote","add","origin",".")
        self.git("switch","-c","hh/f-003")
        self.git("commit","--allow-empty","-m","candidate")

    def sync(self):
        with patch.object(doctor,"profile",return_value=dict(branch="main",schema=2,publication="PR")), patch.object(publication,"origin_check"):
            return doctor.sync(self.root)

    def test_integrated_topic_returns_to_default(self):
        self.git("branch","-f","main","HEAD")
        self.assertEqual(self.sync()["branch"],"main")

    def test_superseded_unmerged_topic_is_preserved(self):
        with self.assertRaisesRegex(c.Block,"not the active packet"):
            self.sync()
        self.assertEqual(publication.current_branch(self.root),"hh/f-003")

    def test_dirty_checkout_is_preserved(self):
        (self.root/"local").write_text("keep")
        with self.assertRaisesRegex(c.Block,"dirty worktree"):
            self.sync()
        self.assertEqual((self.root/"local").read_text(),"keep")

    def test_recovery_worktree_cannot_claim(self):
        other=self.root.parent/"recovery"
        self.git("worktree","add","--detach",str(other),"HEAD")
        with self.assertRaisesRegex(c.Block,"CHECKOUT_BLOCKED"):
            c.development_root(other)
