"""Synthetic owner terminals and host adapters. No external connections."""
import contextlib
import io
import os
import sys
import unittest
import zipfile
from unittest.mock import Mock, patch

from harness import common as c, vault
from harness.__main__ import main
import test_harness


class CredentialFlow(unittest.TestCase):
    def setUp(self):
        self.case=test_harness.Fixture()
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)
        self.case.init()
        self.root=self.case.root
        self.file=self.root/"scr.env"
        self.case.put("delivery",{"services":{
            "DATA.TEST":{"fields":["USER","TOKEN"],"purposes":{"TOKEN":"Read isolated metadata"}},
            "DATA.LOCAL":{"fields":["TOKEN"]},
            "DATA.PRODUCTION":{"fields":["TOKEN"]}}})
        self.case.commit()
        self.user="synthetic-"+os.urandom(10).hex()
        self.secret="fake-"+os.urandom(10).hex()
        self.output=io.StringIO()
        self.enterContext(contextlib.redirect_stdout(self.output))
        self.enterContext(contextlib.redirect_stderr(self.output))
        self.enterContext(patch.dict(os.environ,CI="",GITHUB_ACTIONS=""))
        self.enterContext(patch.object(sys.stdin,"isatty",return_value=True))
        self.enterContext(patch.object(sys.stderr,"isatty",return_value=True))
        self.prompt=self.enterContext(patch("getpass.getpass"))

    def tearDown(self):
        for value in (self.secret,self.user):
            self.assertNotIn(value,self.output.getvalue())
        for name in ("scr.env.tmp","scr.env.lock"):
            self.assertFalse((self.root/name).exists())
        super().tearDown()

    def console(self,*options,service="DATA.TEST"):
        return main(["credentials",service,*options],root=self.root)

    def fill(self):
        self.prompt.side_effect=[self.user,self.user,self.secret,self.secret]
        self.assertEqual(self.console("--ensure"),0)

    def test_idle_project_partial_cancel_resume_idempotence_and_archive(self):
        self.assertEqual(self.file.stat().st_size,0)
        self.assertEqual(self.console(),0)
        self.prompt.assert_not_called()
        self.assertIn("MISSING",self.output.getvalue())
        self.prompt.side_effect=[self.user,self.user,KeyboardInterrupt]
        self.assertEqual(self.console("--ensure"),1)
        self.assertIn("cancelled",self.output.getvalue())
        self.assertIn("Read isolated metadata",self.output.getvalue())
        self.assertEqual(vault.load(self.file),{"DATA_TEST_USER":self.user})
        self.prompt.reset_mock()
        self.prompt.side_effect=[self.secret,self.secret]
        self.assertEqual(self.console("--ensure"),0)
        self.assertEqual(self.prompt.call_count,2)
        self.assertEqual(vault.selected(self.root,"DATA.TEST"),dict(USER=self.user,TOKEN=self.secret))
        self.assertIn("NOT_CHECKED",self.output.getvalue())
        with patch.object(vault,"save") as write:
            self.assertEqual(self.console("--ensure"),0)
            self.assertEqual(self.prompt.call_count,2)
            write.assert_not_called()
        self.assertEqual(self.case.git("status","--porcelain","--ignored"),b"!! scr.env\n")
        self.assertNotIn("scr.env",c.source_names(self.root))
        with zipfile.ZipFile(io.BytesIO(self.case.git("archive","--format=zip","HEAD"))) as archive:
            self.assertFalse(any("scr.env" in name for name in archive.namelist()))
            for name in archive.namelist():
                for value in (self.user,self.secret):
                    self.assertNotIn(value.encode(),archive.read(name))

    def test_no_prompt_in_ci_or_unattended_terminal(self):
        with patch.dict(os.environ,CI="true"),patch.object(vault,"load") as load:
            for options in ([],["--ensure"],["--edit"],["--rotate","TOKEN"]):
                self.assertEqual(self.console(*options),1)
            with self.assertRaises(c.Block):
                vault.verified(self.root,"DATA.TEST",Mock(),assist=True)
            load.assert_not_called()
        with patch.object(sys.stdin,"isatty",return_value=False):
            self.assertEqual(self.console("--ensure"),1)
        self.prompt.assert_not_called()
        self.assertEqual(self.file.stat().st_size,0)

    def test_failed_input_keeps_private_state_and_never_prints_provider_details(self):
        for attempt in ([""],[self.secret,"wrong"],[self.secret+"\n"],[EOFError],
                        [ValueError(self.secret)]):
            self.prompt.side_effect=attempt
            self.assertEqual(self.console("--ensure"),1)
            self.assertEqual(self.file.stat().st_size,0)
        self.file.write_bytes(b'DATA_TEST_TOKEN="'+self.secret.encode()+b'\xff')
        old=self.file.read_bytes()
        self.assertEqual(self.console("--ensure"),1)
        self.assertEqual(old,self.file.read_bytes())
        with self.assertRaises(c.Block) as error:
            vault.load(self.file)
        self.assertIsNone(error.exception.__context__)

    def test_expiry_renew_only_rejected_field_and_preserve_other_environment(self):
        self.fill()
        self.prompt.side_effect=["local","local"]
        self.assertEqual(self.console("--ensure",service="DATA.LOCAL"),0)
        before=self.file.read_bytes()
        for status in ("INVALID","EXPIRED","INSUFFICIENT",True,self.secret,None):
            with self.assertRaises(c.Block) as error:
                vault.verified(self.root,"DATA.TEST",lambda values:status,assist=True)
            self.assertNotIn(self.secret,str(error.exception))
            if status in ("INVALID","EXPIRED","INSUFFICIENT"):
                self.assertIn(status,str(error.exception))
        with self.assertRaises(c.Block) as error:
            vault.verified(self.root,"DATA.TEST",Mock(side_effect=RuntimeError(self.secret)))
        self.assertNotIn(self.secret,str(error.exception))
        self.assertIsNone(error.exception.__context__)
        with self.assertRaisesRegex(c.Block,"cancelled"):
            vault.verified(self.root,"DATA.TEST",Mock(side_effect=KeyboardInterrupt))
        self.assertEqual(self.prompt.call_count,6)
        self.assertEqual(self.console("--rotate","OTHER"),1)
        self.prompt.side_effect=["new","wrong"]
        self.assertEqual(self.console("--rotate","TOKEN"),1)
        self.assertEqual(self.file.read_bytes(),before)
        self.prompt.side_effect=["new","new"]
        self.assertEqual(self.console("--rotate","TOKEN"),0)
        self.assertEqual(vault.selected(self.root,"DATA.TEST"),dict(USER=self.user,TOKEN="new"))
        self.assertEqual(vault.selected(self.root,"DATA.LOCAL"),dict(TOKEN="local"))

    def test_private_adapter_resumes_only_after_positive_probe(self):
        probe=Mock(return_value="OK")
        with self.assertRaisesRegex(c.Block,"--ensure"):
            vault.verified(self.root,"DATA.TEST",probe)
        probe.assert_not_called()
        self.prompt.side_effect=[self.user,self.user,self.secret,self.secret]
        values=vault.verified(self.root,"DATA.TEST",probe,assist=True)
        probe.assert_called_once_with(dict(USER=self.user,TOKEN=self.secret))
        self.assertEqual(values,dict(USER=self.user,TOKEN=self.secret))
        self.assertEqual(self.prompt.call_count,4)
        vault.verified(self.root,"DATA.TEST",probe,assist=True)
        self.assertEqual(self.prompt.call_count,4)

    def test_no_automatic_production_or_unknown_service(self):
        self.assertEqual(self.console("--edit",service="DATA.PRODUCTION"),1)
        self.assertEqual(self.console("--ensure",service="DATA.STAGING"),1)
        data=self.case.get("delivery")
        data["services"]["DATA.PRODUCTION"]["authorization"]="synthetic approval"
        self.case.put("delivery",data)
        self.assertEqual(self.console("--ensure",service="DATA.PRODUCTION"),1)
        with self.assertRaises(c.Block):
            vault.verified(self.root,"DATA.PRODUCTION",Mock(),assist=True)
        self.prompt.assert_not_called()
        self.assertEqual(self.file.stat().st_size,0)
