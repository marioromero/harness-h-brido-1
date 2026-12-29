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

    def sync(self,carry=False):
        with patch.object(doctor,"profile",return_value=dict(branch="main",schema=2,publication="PR")), patch.object(publication,"origin_check"):
            return doctor.sync(self.root,carry=carry)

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

    def prepare_correction(self,kind="RESULT",*,feedback=False,group=None,issue=7,consumed="002"):
        from harness import handoff
        old="F-003"
        new="F-003-C01"
        for pid in (old,new):
            self.git("switch","hh/f-003" if pid==old else "main")
            c.write(self.root,".harness/state.json",dict(status="ACTIVE",issue=7 if pid==old else issue,
                    active_packet=pid,last_consumed=None if pid==old else consumed))
            c.write(self.root,".harness/packets/"+pid+".json",dict(id=pid,group_id=old if pid==old else group or old))
            self.git("add",".")
            self.git("commit","-m",pid)
        base=self.git("merge-base","main","hh/f-003").decode().strip()
        tip=c.head(self.root)
        self.git("switch","hh/f-003")
        self.previous=c.head(self.root)
        rows=[dict(id=i,body="note") for i in range(1,101)]
        chain=[("TASK","ARCH","OC",old,base),(kind,"OC","ARCH",old,base)]
        if feedback:
            chain.append(("FEEDBACK","OWNER","ARCH",old,base))
        chain.append(("CORRECTION","ARCH","OC",new,tip))
        for i,(k,src,dst,pid,sha) in enumerate(chain,1):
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
                          (handoff.profile,dict(return_value=dict(schema=2,repository="a/b",actors={k:["actor"] for k in ("ARCH","OC","OWNER")}))),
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

    def test_feedback_does_not_replace_consumed_technical_reply(self):
        route=self.prepare_correction(feedback=True)
        self.assertEqual(route["latest"],"004")
        self.assertEqual(self.sync()["branch"],"main")
        self.assertEqual(self.git("rev-parse","hh/f-003").decode().strip(),self.previous)

    def test_consuming_feedback_instead_of_result_cannot_switch(self):
        self.prepare_correction(feedback=True,consumed="003")
        with self.assertRaises(c.Block):
            self.sync()
        self.assertEqual(c.head(self.root),self.previous)

    def test_wrong_group_cannot_switch(self):
        self.prepare_correction(group="G-OTHER")
        with self.assertRaises(c.Block):
            self.sync()
        self.assertEqual(c.head(self.root),self.previous)

    def test_wrong_issue_cannot_switch(self):
        self.prepare_correction(issue=8)
        with self.assertRaises(c.Block):
            self.sync()
        self.assertEqual(c.head(self.root),self.previous)

    def test_foreign_topic_and_local_only_commit_survive(self):
        self.prepare_correction()
        self.git("switch","-c","hh/other")
        with self.assertRaises(c.Block):
            self.sync()
        self.assertEqual(publication.current_branch(self.root),"hh/other")
        self.git("switch","hh/f-003")
        self.git("commit","--allow-empty","-m","unpublished")
        local=c.head(self.root)
        with self.assertRaises(c.Block):
            self.sync()
        self.assertEqual(c.head(self.root),local)

    def test_moved_base_or_occupied_default_preserves_both_worktrees(self):
        self.prepare_correction()
        with patch.object(publication,"remote_head",side_effect=[self.previous,"f"*40]),self.assertRaises(c.Block):
            self.sync()
        self.assertEqual(c.head(self.root),self.previous)
        other=self.root.parent/"other"
        self.git("worktree","add",str(other),"main")
        (other/"owner").write_text("private")
        with self.assertRaises(c.Block):
            self.sync()
        self.assertEqual(c.head(self.root),self.previous)
        self.assertEqual((other/"owner").read_text(),"private")

    def test_profile_two_dirty_carry_stops_before_fetch(self):
        (self.root/"local").write_text("keep")
        with patch.object(doctor,"git",wraps=c.git) as calls,self.assertRaises(c.Block):
            self.sync(carry=True)
        self.assertNotIn("fetch",[call.args[1] for call in calls.call_args_list])
        self.assertEqual((self.root/"local").read_text(),"keep")

    def test_fast_forward_preserves_ignored_bytes(self):
        self.git("switch","main")
        (self.root/".gitignore").write_text("local.dat\n")
        self.git("add",".gitignore")
        self.git("commit","-m","ignore local data")
        base=c.head(self.root)
        self.git("switch","-c","incoming")
        path=self.root/"local.dat"
        path.write_text("incoming")
        self.git("add","-f","local.dat")
        self.git("commit","-m","incoming")
        self.git("switch","main")
        path.write_text("private")
        self.git("remote","remove","origin")
        remote=self.root.parent/"remote.git"
        self.git("init","--bare",str(remote))
        self.git("remote","add","origin",str(remote))
        self.git("push","origin","incoming:main")
        self.git("config","merge.autoStash","true")
        with self.assertRaises(c.Block):
            self.sync()
        self.assertEqual(c.head(self.root),base)
        self.assertEqual(path.read_text(),"private")
        self.assertFalse(self.git("stash","list"))

    def test_effective_push_destination_must_be_single_and_approved(self):
        p=dict(repository="example/repo")
        approved="https://github.com/example/repo.git"
        self.git("remote","set-url","origin",approved)
        # Local config inspection only. No contact with either URL.
        for targets in (["https://github.com/example/other.git"],[approved,approved]):
            self.git("remote","set-url","--push","origin",targets[0])
            for url in targets[1:]:
                self.git("config","--add","remote.origin.pushurl",url)
            publication.origin_check(self.root,p)
            with self.subTest(targets=targets),self.assertRaises(c.Block):
                publication.origin_check(self.root,p,push=True)
