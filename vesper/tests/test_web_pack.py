"""The release must boot after unpacking without the development checkout."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen
from zipfile import ZipFile

from tools.web_pack import bundle


class WebPackage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        top=Path(tmp.name)
        cls.pack=bundle(top/"web.zip")
        cls.folder=top/"vesper-web"
        with ZipFile(cls.pack) as z:
            z.extractall(top)
        cls.env={k:v for k,v in os.environ.items() if not k.startswith(("VESPER_","GODOT_","PYTHONPATH"))}
        cls.env.update(PYTHONUNBUFFERED="1",PYTHONDONTWRITEBYTECODE="1",VESPER_TABLES=str(top/"saves"))

    def test_archive_is_portable_and_excludes_live_data(self):
        self.assertFalse((self.folder/"server/bridge.py").exists())
        with ZipFile(self.pack) as z:
            self.assertIsNone(z.testzip())
            for f in z.namelist():
                self.assertTrue(f.startswith("vesper-web/"))
                self.assertFalse(any(k in f for k in (".local","__pycache__","/tests/","experiments/",".tools/","tools/replay/")))
                self.assertNotIn(Path(f).suffix,(".gd",".godot",".key",".sqlite",".db",".log",".env"))
        self.assertRaises(FileExistsError,bundle,self.pack)
        for file in self.folder.rglob("*.md"):
            for ref in re.findall(r"\]\(([^)\n]+)\)",file.read_text(encoding="utf-8")):
                if ref.startswith(("http://","https://","#")):
                    continue
                dest=(file.parent/ref.split("#")[0]).resolve()
                self.assertTrue(dest.is_relative_to(self.folder) and dest.exists(),f"{file.name} → {ref}")
        for name in ("web/vendor/three.LICENSE","web/assets/detail.json.gz","web/assets/library.json.gz",
                     "server/agent.py","server/commands.py","server/atelier.py","docs/agent.md",
                     "server/review.py","web/dm.js","web/dm.html","web/dm.css",
                     "skills/vesper-engine/SKILL.md","skills/dnd-dm/SKILL.md",
                     "client/art/ancestor.png","client/art/elaine.png","client/art/meo.png","client/art/giff.png",
                     "skills/vesper-dm/SKILL.md","modules/layouts/death_house.json"):
            self.assertTrue((self.folder/name).is_file(),name)
        for args in (["dm","validate"],["启动网页.py","--help"]):
            subprocess.run([sys.executable,*args],cwd=self.folder,env=self.env,check=True,
                           stdout=subprocess.PIPE,timeout=10)

    @contextmanager
    def launch(self):
        cmd=[sys.executable,"启动网页.py","--manual","--port","0","--no-open"]
        with subprocess.Popen(cmd,cwd=self.folder,env=self.env,stdout=subprocess.PIPE,text=True) as host:
            try:
                url=urlsplit(next(line.strip() for line in host.stdout if line.startswith("http://")))
                root=f"{url.scheme}://{url.netloc}"
                key=parse_qs(url.fragment)["host"][0]
                def post(path,token=key,**payload):
                    request=Request(root+path,data=json.dumps(payload).encode(),headers={
                        "Content-Type":"application/json","Authorization":"Bearer "+token})
                    with urlopen(request,timeout=5) as r:
                        return json.load(r)["data"]
                yield root,post
            finally:
                host.terminate()
                host.wait(timeout=8)

    @unittest.skipUnless(os.getenv("VESPER_LOOPBACK"),"requires loopback")
    def test_browser_only_new_game_stop_resume_same_seats_and_pending_text(self):
        with self.launch() as (url,post):
            with urlopen(url+"/",timeout=4) as index:
                self.assertIn(b"/app.js",index.read())
            self.assertFalse(post("/desk")["menu"]["prior"])
            seats=post("/desk/start",mode="new",table="测试前厅",start="foyer",local=2,
                       role=0,physical=False,codex=False)["seats"]
            view=post("/join",seats[0])
            self.assertEqual(view["room"]["id"],"foyer")
            post("/declare",seats[0],uid="first-line",rev=view["rev"],text="开门之前先听一听。")
        with self.launch() as (_,post):
            prior=post("/desk")["menu"]["prior"]
            self.assertEqual([(t["name"],t["seats"]) for t in prior],[("测试前厅",2)])
            again=post("/desk/start",mode="resume",table=prior[0]["name"],physical=False,codex=False)
            self.assertEqual(again["seats"],seats)
            self.assertEqual(post("/view",seats[0])["waiting"],1)
            self.assertEqual(post("/view",seats[1])["me"]["id"],"p2")
