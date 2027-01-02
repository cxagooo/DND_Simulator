"""Check the boundary between the browser bundle, one seat and the local DM."""
import gzip
import json
import os
from pathlib import Path
import shutil
import ssl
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

    def test_small_browser_art_and_compressed_join(self):
        # Same URL works for older clients. Browsers can negotiate the compact asset.
        for name in ("elaine","meo","giff","rug","family","ancestor","faces"):
            path=f"/art/{name}.png"
            original,_=self.fetch(path,method="HEAD")
            self.assertEqual(original["Content-Type"],"image/png")
            h,raw=self.fetch(path,headers={"Accept":"image/webp,image/png","If-None-Match":original["ETag"]})
            self.assertIn("Accept",h["Vary"].split(", "))
            self.assertEqual(h["Content-Type"],"image/webp")
            self.assertEqual(raw[8:12],b"WEBP")
            self.assertLess(len(raw),int(original["Content-Length"])//2)
        headers={"Content-Type":"application/json","Authorization":"Bearer "+self.seat}
        h,raw=self.fetch("/join",data=b"{}",headers=headers)
        self.assertNotIn("Content-Encoding",h)
        h,compressed=self.fetch("/join",data=b"{}",headers={**headers,"Accept-Encoding":"gzip"})
        self.assertEqual(h["Content-Encoding"],"gzip")
        self.assertEqual(json.loads(raw),json.loads(gzip.decompress(compressed)))
        self.assertLess(len(compressed),len(raw))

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

    @unittest.skipUnless(shutil.which("openssl"),"requires OpenSSL")
    def test_private_https_shares_seats_and_transcriber_without_serving_keys(self):
        from unittest.mock import patch
        from server.https import provision,start_listener
        folder=self.table.path.parent/"https"
        ca=provision("127.0.0.1",http_port=self.host.server_port,directory=folder)
        trusted=ssl.create_default_context(cafile=str(ca))
        # Reissue the server certificate without having to trust a new root.
        provision("127.0.0.1",http_port=self.host.server_port,directory=folder)
        config=folder/"listener.json"
        data=json.loads(config.read_text())
        data.update(port=0,http_port=0)
        config.write_text(json.dumps(data))
        self.assertIsNone(start_listener(self.host,folder))
        data["http_port"]=self.host.server_port
        config.write_text(json.dumps(data))
        self.host.https=listener=start_listener(self.host,folder)
        url="https://127.0.0.1:"+str(listener.server_port)
        with urlopen(url,context=trusted,timeout=3) as response:
            self.assertIn(b"app.js",response.read())
        for path in ("/.tools/https/ca.key","/server.key"):
            with self.assertRaises(HTTPError) as fail:
                urlopen(url+path,context=trusted,timeout=3)
            fail.exception.close()
            self.assertEqual(fail.exception.code,404)
        before=self.table.state()
        pcm=b"\x01\x02"*8000
        def send(token):
            req=Request(url+"/transcribe/whisper",data=pcm,headers={
                        "Authorization":"Bearer "+token,"Content-Type":"application/octet-stream"})
            with urlopen(req,context=trusted,timeout=3) as r:
                return json.load(r)["data"]
        with patch.object(self.host.dictation,"whisper",return_value="我推开门。") as whisper:
            with self.assertRaises(HTTPError) as fail:
                send("invalid")
            fail.exception.close()
            self.assertEqual(fail.exception.code,409)
            self.assertEqual(send(self.seat),{"text":"我推开门。"})
            whisper.assert_called_once_with(pcm)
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

    def test_serve_proxy_is_a_remote_client_even_on_loopback(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        self.host.desk=desk=Desk(None,self.host,self.url)
        self.host.local_seats=[self.seat]
        self.host.worker=SimpleNamespace(agents=None)
        def post(path,token,status=200):
            headers={"Authorization":"Bearer "+token,"Content-Type":"application/json",
                     "X-Forwarded-Proto":"https","X-Forwarded-For":"127.0.0.1"}
            return json.loads(self.fetch(path,status,data=b"{}",headers=headers)[1])
        self.fetch("/",403,headers={"X-Forwarded-Proto":"https"})
        with patch.object(self.host,"server_address",("0.0.0.0",self.host.server_port)):
            self.assertEqual(post("/view",self.seat)["data"]["me"]["id"],"p1")
            post("/desk",desk.key,409)
            post("/agents",self.seat,409)
            post("/effort",self.seat,409)

    def test_local_launcher_is_separate_from_guest_seats(self):
        def post(token,path,status,**data):
            headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"}
            response,body=self.fetch(path,status,data=json.dumps(data).encode(),headers=headers)
            self.assertEqual(response["Cache-Control"],"no-store")
            return json.loads(body)
        post(self.seat,"/desk",409)
        self.host.desk=desk=Desk(None,self.host,self.url)
        desk.seats=[self.seat]
        for path in ("/desk","/desk/start","/desk/invite"):
            post(self.seat,path,409)
            self.assertRaises(RuleError,desk.request,"192.168.1.77",desk.key,path,{})
        self.assertEqual(post(desk.key,"/desk",200)["data"]["seats"],[self.seat])
        post(desk.key,"/desk/invite",409)
        options=post("","/roles",200)["data"]
        self.assertEqual(options["roles"][0]["player"],"p1")
        self.assertNotIn("hp",options["roles"][0])
        self.assertNotIn(self.seat,str(options))
        self.assertNotIn(desk.key,str(options))
        post("","/choose",409,role=0,player="gm")
        post("","/choose",409,role=1,player="p1")
        before=self.table.state()
        visitor=post("","/choose",200,role=0,player="p1")["data"]["session"]
        self.assertNotEqual(visitor,self.seat)
        self.assertEqual(post(visitor,"/join",200)["data"]["me"]["id"],"p1")
        self.assertEqual(before,self.table.state())
        for path in ("/desk","/dm/state","/agents","/effort"):
            post(visitor,path,409)
        other=post("","/choose",200,role=1)["data"]["session"]
        self.assertEqual(post(other,"/join",200)["data"]["me"]["id"],"p2")
        post(desk.key,"/view",409)
        post(other,"/relief",400)
        post(other,"/act",409)

    def test_concurrent_choices_reuse_one_character_and_preserve_copies(self):
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(6) as pool:
            sessions=list(pool.map(self.table.choose,[2]*6))
        self.assertEqual({self.table.view(s)["me"]["id"] for s in sessions},{"p2"})
        self.assertEqual(self.table.state()["players"],["p1","p2"])
        self.table.join(self.table.invite(),role=2)
        self.assertEqual([c["player"] for c in self.table.characters()["roles"] if c["index"]==2],["p2","p3"])
        self.assertEqual(self.table.view(self.table.choose(2,"p3"))["me"]["id"],"p3")

    def test_human_dm_is_separate_from_all_player_tokens(self):
        from server.agent import AgentWorker
        def post(token,path,code=200,**data):
            headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"}
            return json.loads(self.fetch(path,code,data=json.dumps(data).encode(),headers=headers)[1])
        self.host.worker=worker=AgentWorker(self.table,co_dm=True)
        self.host.local_seats=[self.seat]
        key=worker.review.key
        guest=self.table.invite()
        self.table.join(guest,role=1)
        self.table.declare(self.seat,"review00","只问主持人")
        self.assertNotIn(key.encode(),self.fetch("/dm.html")[1])
        for token in (self.seat,guest):
            post(token,"/dm/state",409)
            post(token,"/dm/message",409,uid="private1",text="冒充主持")
            post(token,"/dm/decide",409,ticket="test",note="")
            post(token,"/dm/select",409,ticket="",qid=self.table.state()["inbox"][0]["id"])
            post(token,"/dm/cancel",409,ticket="",qid=self.table.state()["inbox"][0]["id"])
            post(token,"/dm/approval",409,auto_approve=True)
            post(token,"/dm/reply",409,uid="reply-test",ticket="",qid="",text="冒充主持",to="team",rev=0)
            post(token,"/agents",409)
            self.assertNotIn(key,str(post(token,"/view")))
        self.assertNotIn("只问主持人",str(post(guest,"/journal")))
        post(key,"/view",409)
        post(key,"/dm/decide",409,ticket="test",note="")
        post(key,"/agents")
        post(key,"/dm/message",409,uid="private1",text=" ",ops=[])
        post(key,"/dm/message",uid="private1",text="幕后讨论")
        self.assertNotIn("幕后讨论",str(post(self.seat,"/view")))
        state=post(key,"/dm/state")["data"]
        self.assertEqual(state["messages"][0]["text"],"幕后讨论")
        self.assertEqual(state["queue"][0]["text"],"只问主持人")
        self.assertEqual(post(key,"/dm/state",rev=state["rev"],serial=state["serial"])["data"],{})
        self.assertFalse(state["auto_approve"])
        post(key,"/dm/approval",409,auto_approve="false")
        post(key,"/dm/approval",409,auto_approve=True,ops=[])
        post(key,"/dm/approval",auto_approve=True)
        post(key,"/dm/select",409,ticket="",qid=state["queue"][0]["id"])
        post(key,"/dm/cancel",409,ticket="",qid=state["queue"][0]["id"])
        update=post(key,"/dm/state",rev=state["rev"],serial=state["serial"])["data"]
        self.assertTrue(update["auto_approve"])
        self.assertNotIn("auto_approve",post(self.seat,"/view")["data"])
        post(key,"/dm/approval",auto_approve=False)
        self.assertFalse(post(key,"/dm/state")["data"]["auto_approve"])
        self.assertEqual(self.table.state()["players"],["p1","p2"])

    def test_dm_dictation_and_manual_desk_without_agent(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest.mock import patch
        from server.agent import AgentWorker
        def post(path,code=200,**data):
            headers={"Authorization":"Bearer "+self.host.review.key,"Content-Type":"application/json"}
            return json.loads(self.fetch(path,code,data=json.dumps(data).encode(),headers=headers)[1]).get("data")
        def speak(source,code=200):
            headers={"Authorization":"Bearer "+self.host.review.key,"Content-Type":"application/octet-stream"}
            return json.loads(self.fetch("/transcribe/"+source,code,data=b"\x01\x09"*8000,headers=headers)[1]).get("data")
        self.host.worker=AgentWorker(self.table,co_dm=True)
        self.host.bridge="codex"
        before=self.table.state()
        with patch("server.dictation.codex_text",return_value="试音。"), \
                patch.object(self.host.dictation,"whisper",return_value="人声。"):
            self.assertEqual(speak("codex"),{"text":"试音。"})
            self.assertEqual(speak("whisper"),{"text":"人声。"})
            with redirect_stdout(StringIO()):
                self.host.attach(self.table,[self.seat],None,self.url)
            self.assertIsNone(self.host.worker)
            self.assertEqual(speak("whisper"),{"text":"人声。"})
            speak("codex",409)
        self.assertEqual(self.table.state(),before)
        post("/dm/message",409,uid="test-dm1",text="请拟稿")
        post("/dm/decide",409,ticket="no",note="")
        post("/dm/approval",409,auto_approve=True)
        state=post("/dm/state")
        self.assertTrue(state["manual"])
        line=dict(uid="ambient1",qid="",ticket="",rev=state["rev"],to="team",text="雨停了。")
        post("/dm/reply",409,**line,ops=[dict(op="clock",seconds=1)])
        post("/dm/reply",**line)
        post("/dm/reply",**line)
        self.assertEqual(sum(e["text"]=="雨停了。" for e in self.table.dialogue(self.seat)),1)
        self.table.declare(self.seat,"ask-test","我看到了什么？")
        state=post("/dm/state")
        line.update(uid="human-reply",text="一只猫。",rev=state["rev"],to="p1")
        post("/dm/reply",409,**line)
        line["qid"]=state["active"]
        post("/dm/reply",**line)
        self.assertFalse(self.table.view(self.seat)["waiting"])
        self.assertEqual(self.table.dialogue(self.seat)[-1]["text"],"一只猫。")
        self.assertFalse(post("/dm/state")["queue"])
        self.table.declare(self.seat,"ask-early","走进去。")
        self.table.declare(self.seat,"ask-later","能先看看吗？")
        state=post("/dm/state")
        first,last=[q["id"] for q in state["queue"]]
        post("/dm/select",qid=last,ticket="")
        update=post("/dm/state",rev=state["rev"],serial=state["serial"])
        self.assertEqual(update["active"],last)
        line.update(uid="selected-reply",qid=first,rev=state["rev"],text="可以。")
        post("/dm/reply",409,**line)
        line["qid"]=last
        post("/dm/reply",**line)
        self.assertEqual(post("/dm/state")["active"],first)
        before=self.table.dialogue(self.seat)
        post("/dm/cancel",409,qid=first,ticket="",text="拒绝")
        post("/dm/cancel",qid=first,ticket="")
        self.assertEqual(before,self.table.dialogue(self.seat))
        self.assertFalse(post("/dm/state")["queue"])
        self.assertFalse(self.table.view(self.seat)["waiting"])
