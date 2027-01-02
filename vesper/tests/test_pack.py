import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from server.render import engine
from tools.player_pack import bundle

class ClientPackage(unittest.TestCase):
    def test_clean_package_boots(self):
        with TemporaryDirectory() as td:
            name=Path(td)/"players.zip"
            bundle(name)
            self.assertRaises(FileExistsError,bundle,name)
            with ZipFile(name) as z:
                self.assertIsNone(z.testzip())
                z.extractall(td)
                self.assertFalse(any(p.endswith((".json",".key",".sqlite")) or "/server/" in p or
                    "/tests/" in p or "/modules/" in p or "/.local/" in p for p in z.namelist()))
            folder=Path(td)/"vesper-player"
            self.assertTrue((folder/"project.godot").exists())
            self.assertEqual({p.stem for p in (folder/"art").glob("*.png")},
                             {"ancestor","family","rug","faces","elaine","meo","giff"})
            env={k:v for k,v in os.environ.items() if not k.startswith("VESPER_")}
            env.update(XDG_DATA_HOME=td,XDG_CACHE_HOME=td,XDG_CONFIG_HOME=td)
            from server.primitives import RuleError
            try:
                godot=engine()
            except RuleError:
                self.skipTest("未安装 Godot")
            boot=subprocess.run([godot,"--path",str(folder),"--headless","--quit-after","5"],env=env,
                                capture_output=True,text=True,timeout=30)
            self.assertEqual(boot.returncode,0,boot.stderr)
            self.assertNotIn("ERROR:",boot.stderr)
