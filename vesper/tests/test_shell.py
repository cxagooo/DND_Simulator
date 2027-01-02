"""Check the actual executable scripts against disposable table directories."""
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from server.store import Table,ROOT,dumps
from server.primitives import RuleError

class ToolsInTemporaryTable(unittest.TestCase):
    def setUp(self):
        folder=TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path=Path(folder.name)
        self.env=dict(os.environ,VESPER_TABLES=folder.name,VESPER_TABLE="reprise",
                      XDG_CACHE_HOME=folder.name,XDG_CONFIG_HOME=folder.name,XDG_DATA_HOME=folder.name)
        self.table=Table(self.path/"reprise"/"table.sqlite")

    def command(self,*args,success=True):
        r=subprocess.run(args,cwd=ROOT,env=self.env,timeout=25,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        self.assertEqual(r.returncode==0,success,r.stdout)
        return r.stdout

    def dm(self,*args):
        return json.loads(self.command("./dm",*args))

    def test_skill_workflow(self):
        stats=self.dm("init","--start","reprise")
        self.assertEqual(stats["seats"],[])
        key=self.table.choose(0)
        self.table.join(key)
        self.assertEqual(self.dm("status")["seats"][0]["hp"],4)
        self.assertIn("elder",dumps(self.dm("view","p1")))
        self.assertEqual(self.dm("world","--id","elder")["entity"]["owner"],"p1")
        self.assertTrue(self.dm("preview","p1",'{"target":"wardrobe"}')["path"])
        self.assertTrue(self.dm("simulate","@examples/clock.json")["preview"])
        self.assertTrue(self.dm("apply","@examples/clock.json","--rev","1","--uid","clock-demo"))
        self.assertTrue(self.dm("apply","@examples/clock.json","--rev","1","--uid","clock-demo")["replayed"])
        self.assertGreater(self.dm("measure","p1","mirror")["straight_ft"],0)
        r=self.table.declare(key,"attempt1","我打开木衣柜。")["receipt"]
        self.assertEqual(self.dm("inbox")[0]["id"],r["request"])
        self.dm("adjudicate",r["request"],'[{"op":"edit","id":"wardrobe","set":{"open":true}}]',"--step","open")
        self.dm("reply",r["request"],"木衣柜打开了。","--uid","admit1")
        self.assertTrue(self.dm("world","--id","wardrobe")["entity"]["open"])
        self.assertIn("木衣柜打开了",dumps(self.dm("journal","--player","p1")))
        self.assertEqual(self.dm("inbox"),[])
        result=self.dm("roll","1d20+3","--to","p1","--uid","roll-face")
        second=self.dm("roll","1d20+3","--to","p1","--uid","roll-face")
        self.assertEqual(result["events"],second["events"])
        self.assertTrue(second["replayed"])
        self.assertTrue(self.dm("journal","--player","p1"))
        newfile=self.path/"prep"/"clock.json"
        self.dm("compose","--out",str(newfile),"@examples/clock.json")
        self.assertGreater(self.dm("validate",str(newfile))["entities"],self.dm("validate")["entities"])
        self.assertIn("输出已存在",self.command("./dm","compose","--out",str(newfile),"@examples/clock.json",success=False))

    def test_new_declaration_workflow(self):
        self.dm("init","--start","reprise")
        token=self.table.choose(0)
        self.table.join(token)
        req=self.table.declare(token,"cli-declare","我拿出画卷。")["receipt"]
        q=req["request"]
        self.assertEqual(self.dm("inbox")[0]["text"],"我拿出画卷。")
        self.assertFalse(self.dm("view","p1")["me"]["equip"])
        receipt=self.dm("resolve",q,'{"verb":"equip","target":"elder"}',"--rev",str(req["rev"]),"--uid","dm-resolve")
        self.assertEqual(self.dm("inbox")[0]["channel"],"outcome")
        self.assertEqual(self.dm("view","p1")["me"]["equip"],"elder")
        self.dm("reply",q,"画卷落到你手中。","--rev",str(receipt["rev"]),"--uid","dm-spoke")
        self.assertFalse(self.dm("inbox"))
        self.assertEqual(self.dm("sync")["rev"],self.dm("status")["rev"])
        self.assertIn("画卷落到你手中。",(self.table.path.parent/"journal.md").read_text())

    def test_player_access_needs_no_invitation_commands(self):
        self.assertNotIn("invite",self.command("./dm","--help"))
        self.assertNotIn("--invite",self.command("./run","--help"))

    def test_renew_local(self):
        self.dm("init","--start","reprise")
        key=self.table.invite()
        self.table.join(key)
        path=self.table.path.parent/"local-1.key"
        path.write_text(key)
        key2=self.table.renew("p1")
        self.assertRaises(RuleError,self.table.view,key)
        self.assertEqual(path.read_text(),key2)
        self.assertEqual(self.table.join(key2)["me"]["id"],"p1")

    @unittest.skipUnless(os.getenv("VESPER_LOOPBACK") and
         (os.getenv("GODOT_BIN") or (ROOT/".tools/godot").is_file() or shutil.which("godot") or shutil.which("godot4")),
                         "requires localhost and Godot")
    def test_boot_and_resume(self):
        argv=("./run","--manual","--start","reprise","--local","2","--port","0","--","--headless","--quit-after","40")
        first=self.command(*argv)
        self.assertIn("暮影桌",first)
        self.assertNotIn("ERROR:",first)
        before=self.dm("status")
        self.assertEqual(len(before["seats"]),2)
        self.dm("play","p1",'{"verb":"open","target":"wardrobe"}')
        second=self.command(*argv)
        self.assertNotIn("ERROR:",second)
        self.assertEqual(self.dm("status")["rev"],before["rev"]+1)
        self.assertTrue(self.dm("world","--id","wardrobe")["entity"]["open"])
