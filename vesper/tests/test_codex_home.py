"""No user credentials, live sessions or real Codex process in these tests."""
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

from server import codex_home
from server.primitives import RuleError


class GameHome(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name).resolve()
        self.personal=root/"personal"
        self.personal.mkdir()
        self.target=root/"state"/"vesper"/"codex-home"
        env=patch.dict(os.environ,dict(CODEX_HOME=str(self.personal),XDG_STATE_HOME=str(root/"state"),
                CODEX_SQLITE_HOME=str(self.personal),CODEX_THREAD_ID="daily",VESPER_CODEX_HOME="",
                CODEX_SESSION_ID="daily",VESPER_SEATS="should-not-be-passed"))
        env.start()
        self.addCleanup(env.stop)

    def test_only_login_and_model_preferences_are_shared(self):
        auth=self.personal/"auth.json"
        auth.write_text("{}")
        (self.personal/"config.toml").write_text('model="fixture"\n[mcp_servers.not_for_the_game]\ncommand="unused"\n')
        env,flags=codex_home.environment()
        self.assertEqual(os.environ["CODEX_HOME"],str(self.personal))
        self.assertEqual(env["CODEX_HOME"],str(self.target))
        for key in ("CODEX_SQLITE_HOME","CODEX_THREAD_ID","CODEX_SESSION_ID","VESPER_SEATS"):
            self.assertNotIn(key,env)
        self.assertTrue((self.target/"auth.json").is_symlink())
        self.assertEqual((self.target/"auth.json").resolve(),auth)
        self.assertFalse((self.target/"config.toml").exists())
        self.assertNotIn("not_for_the_game",str(flags))
        if sys.version_info>=(3,11):
            self.assertIn('model="fixture"',flags)
        if os.name=="posix":
            self.assertEqual(self.target.stat().st_mode&0o777,0o700)

    def test_explicit_home_has_separate_login_and_must_not_alias_daily_home(self):
        (self.personal/"auth.json").write_text("{}")
        os.environ["VESPER_CODEX_HOME"]=str(self.target)
        codex_home.environment()
        self.assertFalse((self.target/"auth.json").exists())
        os.environ["VESPER_CODEX_HOME"]=str(self.personal)
        self.assertRaises(RuleError,codex_home.environment)

    def rollout(self,originator="vesper"):
        tid=str(uuid4())
        file=self.personal/"sessions"/"2026"/"12"/"31"/f"rollout-test-{tid}.jsonl"
        file.parent.mkdir(parents=True,exist_ok=True)
        file.write_text(json.dumps(dict(type="session_meta",payload=dict(id=tid,originator=originator)))+"\n")
        return tid,file

    def test_import_is_private_and_never_resets_the_new_history(self):
        tid,src=self.rollout()
        _,other=self.rollout()
        codex_home.environment(tid)
        new=self.target/src.relative_to(self.personal)
        self.assertEqual(src.read_bytes(),new.read_bytes())
        self.assertFalse(new.samefile(src))
        self.assertFalse((self.target/other.relative_to(self.personal)).exists())
        new.write_text("later turn")
        codex_home.environment(tid)
        self.assertEqual(new.read_text(),"later turn")
        self.assertNotEqual(new.read_text(),src.read_text())

    def test_reject_other_clients_history(self):
        tid,src=self.rollout("daily-client")
        self.assertRaises(RuleError,codex_home.environment,tid)
        self.assertFalse((self.target/src.relative_to(self.personal)).exists())
