"""Check the boundary between the browser bundle, one seat and the local DM."""
import gzip
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from server.browser import Desk, SOURCES, details, relief
from server.httpd import Host
from server.primitives import Dice, RuleError
from server.store import DEFAULT, Table
from server.world import load_module


def table_for(test):
    tmp=TemporaryDirectory()
    test.addCleanup(tmp.cleanup)
    table=Table(Path(tmp.name)/"table.sqlite",Dice(lambda n:n))
    table.create(load_module(DEFAULT,"bedroom"))
    return table


class Assets(unittest.TestCase):
    def test_all_public_resources_exist_and_no_details_are_static(self):
        for name,path in SOURCES.items():
            self.assertTrue(path.is_file() and not path.is_symlink(),name)
            self.assertNotIn("..",name)
            self.assertNotIn(path.name,{"death_house.json","detail.json.gz"})
        library=json.loads(gzip.decompress(SOURCES["library.json"].read_bytes()))
        self.assertIn("mirror",details())
        self.assertNotEqual(library.get("mirror"),details()["mirror"])

    def test_only_the_seat_that_saw_a_detail_receives_close_geometry(self):
        t=table_for(self)
        a,b=t.invite(),t.invite()
        t.join(a)
        t.join(b,role=1)
        self.assertRaises(RuleError,relief,t,a,"mirror")
        result=t.direct([dict(op="annotate",id="mirror",to="p1",text="木雕",variant="carved")])
        view=relief(t,a,"mirror")
        self.assertEqual(view["rev"],result["rev"])
        self.assertEqual(view["model"],details()["mirror"])
        self.assertRaises(RuleError,relief,t,b,"mirror")
        self.assertRaises(RuleError,relief,t,a,"door.dance")
        self.assertRaises(RuleError,relief,t,b,"../../modules/death_house.json")


@unittest.skipUnless(os.getenv("VESPER_LOOPBACK"),"requires loopback")
class WebHost(unittest.TestCase):
    def setUp(self):
        self.table=table_for(self)
        self.seat=self.table.invite()
        self.table.join(self.seat)
        self.host=Host(self.table)
        self.url="http://127.0.0.1:"+str(self.host.server_port)
        self.addCleanup(self.host.server_close)
        self.addCleanup(self.host.shutdown)
        threading.Thread(target=self.host.serve_forever,args=(.02,),daemon=True).start()

    def fetch(self,path,code=200,**kwargs):
        try:
            r=urlopen(Request(self.url+path,**kwargs),timeout=5)
        except HTTPError as e:
            r=e
        with r:
            self.assertEqual(r.status,code,path)
            return r.headers,r.read()

    def test_only_public_files_and_no_credentials(self):
        h,body=self.fetch("/")
        self.assertIn("frame-ancestors 'none'",h["Content-Security-Policy"])
        self.assertIn(b"app.js",body)
        self.assertNotIn(self.seat.encode(),body)
        self.assertFalse(self.fetch("/",304,headers={"If-None-Match":h["ETag"]})[1])
        self.assertFalse(self.fetch("/vendor/three.module.js",method="HEAD")[1])
        for path in ("/.local/house/local-1.key","/modules/death_house.json","/web/assets/detail.json.gz",
                     "/assets/detail.json.gz","/detail.json","/server/bridge.py","/%2e%2e/run","/../dm","/desk"):
            self.fetch(path,404)
        raw=self.fetch("/library.json")[1]
        h,zipped=self.fetch("/library.json?v=1",headers={"Accept-Encoding":"gzip"})
        self.assertEqual(h["Content-Encoding"],"gzip")
        self.assertEqual(raw,gzip.decompress(zipped))

    def test_dictation_is_seat_scoped_and_never_declares(self):
        from unittest.mock import patch
        pcm=b"\x00\x06"*8000
        def post(source,code,token=self.seat,data=pcm):
            headers={"Authorization":"Bearer "+token,"Content-Type":"application/octet-stream"}
            return json.loads(self.fetch("/transcribe/"+source,code,data=data,headers=headers)[1])
        guest=self.table.invite()
        before=self.table.state()
        with patch("server.dictation.codex_text",return_value="你好。") as codex, \
             patch.object(self.host.dictation,"whisper",return_value="你好。") as whisper:
            post("codex",409)
            self.host.bridge="codex"
            post("codex",409,guest)
            post("whisper",409,"invalid-seat")
            post("codex",409,data=bytes(len(pcm)))
            post("whisper",409,data=pcm[:200])
            for name,fn in [("whisper",whisper),("codex",codex)]:
                self.assertEqual(post(name,200)["data"],{"text":"你好。"})
                fn.assert_called_once_with(pcm)
        self.assertEqual(self.table.state(),before)

    def test_effort_is_host_only_and_does_not_change_game_state(self):
        from types import SimpleNamespace
        def post(token,path,status=200,**data):
            headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"}
            return json.loads(self.fetch(path,status,data=json.dumps(data).encode(),headers=headers)[1])
        guest=self.table.invite()
        self.table.join(guest,role=1)
        self.host.local_seats=[self.seat]
        post(self.seat,"/effort",409,effort="low")
        self.host.bridge="codex"
        from server.agent_calls import AgentDesk
        self.host.worker=SimpleNamespace(agents=AgentDesk(self.host.table,"high"))
        before=self.table.state()
        self.assertNotIn("effort",post(guest,"/view"))
        self.assertEqual(post(self.seat,"/view")["effort"],"high")
        post(self.seat,"/effort",effort="medium")
        post(guest,"/effort",409,effort="low")
        post(self.seat,"/effort",409,effort="typo")
        post(self.seat,"/effort",409,role="fake",effort="low")
        post(self.seat,"/effort",role="engine",effort="xhigh")
        with self.host.worker.agents.call(SimpleNamespace(),"dm","private") as audit:
            audit("agentMessage",dict(text="仅桌主能看到的原文"))
        self.assertNotIn("agents",post(guest,"/view"))
        post(guest,"/agents",409)
        post(guest,"/agents/call",409,id=1)
        summary=post(self.seat,"/agents")["data"]
        self.assertEqual(summary["levels"]["engine"],"xhigh")
        self.assertEqual(summary["levels"]["dm"],"medium")
        self.assertNotIn("仅桌主能看到的原文",str(summary))
        self.assertIn("仅桌主能看到的原文",str(post(self.seat,"/agents/call",id=1)))
        self.assertEqual(post(self.seat,"/view",since=before["rev"])["effort"],"medium")
        self.assertEqual(self.table.state(),before)

    def test_local_launcher_is_separate_from_guest_seats(self):
        def post(token,path,status):
            headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"}
            response,body=self.fetch(path,status,data=b"{}",headers=headers)
            self.assertEqual(response["Cache-Control"],"no-store")
            return json.loads(body)
        post(self.seat,"/desk",409)
        self.host.desk=desk=Desk(None,self.host,self.url)
        desk.seats=[self.seat]
        for path in ("/desk","/desk/start","/desk/invite"):
            post(self.seat,path,409)
            self.assertRaises(RuleError,desk.request,"192.168.1.77",desk.key,path,{})
        self.assertEqual(post(desk.key,"/desk",200)["data"]["seats"],[self.seat])
        other=post(desk.key,"/desk/invite",200)["data"]["seat"]
        self.assertEqual(post(other,"/join",200)["data"]["me"]["id"],"p2")
        post(desk.key,"/view",409)
        post(other,"/relief",400)
        post(other,"/act",409)
