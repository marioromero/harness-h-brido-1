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

    def prepare_correction(self,kind="RESULT"):
        from harness import handoff
        old="F-003"
        new="F-003-C01"
        for pid in (old,new):
            self.git("switch","hh/f-003" if pid==old else "main")
            c.write(self.root,".harness/state.json",dict(status="ACTIVE",issue=7,active_packet=pid,
                                                       last_consumed=None if pid==old else "002"))
            c.write(self.root,".harness/packets/"+pid+".json",dict(id=pid,group_id=old))
            self.git("add",".")
            self.git("commit","-m",pid)
        base=self.git("merge-base","main","hh/f-003").decode().strip()
        tip=c.head(self.root)
        self.git("switch","hh/f-003")
        self.previous=c.head(self.root)
        rows=[dict(id=i,body="note") for i in range(100)]
        for i,(k,src,dst,pid,sha) in enumerate([("TASK","ARCH","OC",old,base),
               (kind,"OC","ARCH",old,base),("CORRECTION","ARCH","OC",new,tip)],1):
            re="-" if i==1 else f"{i-1:03}"
            body=f"HH1|i={i:03}|src={src}|dst={dst}|kind={k}|re={re}|id={pid}|base={sha}|ref=.harness/packets/{pid}.json"
            if k=="RESULT":
                body+="|head="+self.previous
            rows.append(dict(id=100+i,body=body,user=dict(login="actor")))
        def api(_,url):
            if "comments?" in url:
                return rows[:100] if url.endswith("page=1") else rows[100:]
            return dict(state="open",title="[HH1] work",number=7,comments=len(rows))
        for target,kw in [(handoff.gh_json,dict(side_effect=api)),
                          (handoff.profile,dict(return_value=dict(schema=2,repository="a/b",actors={"ARCH":["actor"],"OC":["actor"]}))),
                          (publication.topic_pr,dict(return_value={"number":1}))]:
            mock=patch.object(handoff if target!=publication.topic_pr else publication,target.__name__,**kw)
            mock.start()
            self.addCleanup(mock.stop)
        return handoff.recover_for_oc(self.root,old)

    def test_live_successor_preserves_published_topic(self):
        route=self.prepare_correction()
        self.assertEqual((route["latest"],route["packet"],route["next_step"]),("003","F-003-C01","SYNC_THEN_CLAIM"))
        self.assertEqual(self.sync()["branch"],"main")
        self.assertEqual(self.git("rev-parse","hh/f-003").decode().strip(),self.previous)

    def test_block_successor_requires_preserved_pr(self):
        self.prepare_correction("BLOCK")
        with patch.object(publication,"topic_pr",return_value=None), self.assertRaises(c.Block):
            self.sync()
        self.assertEqual(c.head(self.root),self.previous)
        self.assertEqual(self.sync()["branch"],"main")

    def test_unpublished_predecessor_never_switches(self):
        self.prepare_correction()
        with patch.object(publication,"remote_head",return_value=None), self.assertRaises(c.Block):
            self.sync()
        self.assertEqual(publication.current_branch(self.root),"hh/f-003")
