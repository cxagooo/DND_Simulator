"""Run with VESPER_LOOPBACK=1. Only opens an ephemeral local socket."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.client import HTTPConnection
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import time
import unittest
from unittest.mock import patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from server.httpd import Host
from tools.replay.bridge import Worker, invoke
from server.store import DEFAULT, Table, dumps
from server.world import load_module
from server.primitives import Dice

@unittest.skipUnless(os.getenv("VESPER_LOOPBACK"),"requires loopback")
class Multiplayer(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.t=Table(Path(tmp.name)/"game.db",Dice(lambda s: min(s,11)))
        self.t.create(load_module(DEFAULT,"bedroom"))
        self.host=Host(self.t)
        self.url=f"http://127.0.0.1:{self.host.server_port}"
        self.keys=[self.t.invite() for _ in range(4)]
        self.addCleanup(self.host.server_close)
        self.addCleanup(self.host.shutdown)
        self.thread=threading.Thread(target=self.host.serve_forever,kwargs={"poll_interval":.02},daemon=True)
        self.thread.start()
        for i in range(4):
            self.post(i,"join",{"role":i})
    def post(self,player,api,data=None,status=200):
        key=self.keys[player] if player in range(len(self.keys)) else "anonymous"
        req=Request(self.url+"/"+api,dumps(data or {}).encode(),headers={"Content-Type":"application/json","Authorization":"Bearer "+key})
        try:
            response=urlopen(req,timeout=3)
        except HTTPError as error:
            response=error
        with response:
            payload=json.load(response)
            self.assertEqual(response.status,status,payload.get("error",""))
            return payload.get("data",payload)
    def test_share_journal_and_seat_notebook(self):
        event=self.t.direct([dict(op="journal",to="p1",text="地图藏在抽屉里。")])["events"][-1]
        selection=dict(uid="selected",ids=[event["n"]])
        for i in (1,4):
            self.post(i,"journal/share",dict(selection,to="team"),409)
            self.post(i,"notebook",selection,409)
        self.post(0,"journal/share",dict(selection,to="team",text="伪造正文"),409)
        self.post(0,"journal/share",dict(selection,to=["p2","p4"]))
        for i in (1,3):
            line=self.post(i,"journal")["events"][-1]
            self.assertEqual((line["text"],line["shared_by"]),(event["text"],"p1"))
            self.assertEqual(self.post(i,"view")["waiting"],0)
        self.assertNotIn(event["text"],dumps(self.post(2,"view")))
        text="随手记"*3000
        self.post(0,"notebook",dict(version=0,text=text))
        self.assertEqual(self.post(0,"notebook")["text"],text)
        self.assertEqual(self.post(1,"notebook")["text"],"")
        self.post(0,"notebook",dict(version=0,text="旧版本"),409)
        self.post(0,"journal/share",dict(selection,uid="broadcast",to="team"))
        self.assertEqual(self.post(2,"view")["dialogue"][-1]["text"],event["text"])

    def test_reuse_connection_for_polls_but_check_each_seat(self):
        connection=HTTPConnection("127.0.0.1",self.host.server_port,timeout=3)
        self.addCleanup(connection.close)
        def view(key,status=200):
            connection.request("POST","/view",body=b"{}",headers={
                "Content-Type":"application/json","Authorization":"Bearer "+key})
            response=connection.getresponse()
            self.assertEqual(response.status,status)
            return json.loads(response.read())
        self.assertEqual(view(self.keys[0])["data"]["me"]["id"],"p1")
        sock=connection.sock
        self.assertIsNotNone(sock)
        self.assertEqual(view(self.keys[1])["data"]["me"]["id"],"p2")
        self.assertIs(connection.sock,sock)
        self.assertFalse(view("invalid",409)["ok"])
        self.assertIsNone(connection.sock)

    @contextmanager
    def reset_connection(self):
        import socket
        import struct
        client=HTTPConnection("127.0.0.1",self.host.server_port,timeout=3)
        self.addCleanup(client.close)
        closed=threading.Event()
        process=self.host.process_request_thread
        def serve(sock,address):
            process(sock,address)
            closed.set()
        with patch.object(self.host,"handle_error",wraps=self.host.handle_error) as errors, \
             patch.object(self.host,"process_request_thread",serve):
            client.connect()
            yield client
            self.assertIsNotNone(client.sock)
            # Close with TCP RST instead of an orderly EOF.
            client.sock.setsockopt(socket.SOL_SOCKET,socket.SO_LINGER,
                                   struct.pack("hh" if os.name=="nt" else "ii",1,0))
            client.close()
            self.assertTrue(closed.wait(3))
            errors.assert_not_called()

    def test_reset_during_first_request_line(self):
        with self.reset_connection() as client:
            client.send(b"GET /")
        self.assertEqual(self.post(0,"view")["waiting"],0)

    def test_reset_between_requests_closes_only_that_connection(self):
        action=dict(text="我听听门外。",uid="reset-between",rev=self.t.state()["rev"])
        with self.reset_connection() as client:
            client.request("POST","/declare",body=dumps(action).encode(),headers={
                "Content-Type":"application/json","Authorization":"Bearer "+self.keys[0]})
            with client.getresponse() as response:
                self.assertEqual(response.status,200)
                receipt=json.load(response)["data"]["receipt"]
        replay=self.post(0,"declare",action)["receipt"]
        self.assertEqual(replay["request"],receipt["request"])
        self.assertEqual(self.post(0,"view")["waiting"],1)
        self.assertEqual(self.post(1,"view")["waiting"],0)

    def test_ten_players_share_a_board_but_not_private_words(self):
        for i in range(4,10):
            self.keys.append(self.t.invite())
            self.post(i,"join",dict(role=i%4))
        v=self.post(9,"view")
        self.assertEqual(v["me"]["id"],"p10")
        self.assertEqual(v["party"][0]["id"],"p10")
        self.assertEqual(len(set(p["name"] for p in v["party"])),10)
        text="我把一片纸塞进他的手里。"
        receipt=self.post(9,"declare",dict(text=text,rev=v["rev"],uid="number-ten"))
        self.assertNotIn(text,dumps(self.post(0,"view")))
        self.t.direct([dict(op="share",to="p8"),dict(op="give",id="elder",to="p10")],
                      reply=dict(id=receipt["receipt"]["request"],text="只看一眼。",to="p10,p8"))
        self.assertIn(text,dumps(self.post(7,"journal")))
        self.assertNotIn("只看一眼",dumps(self.post(0,"journal")))
        self.assertIn("elder",[o["id"] for o in self.post(9,"view")["bag"]])

    def test_automatic_worker_over_http(self):
        """Real worker and child process, with a local executable in place of a provider."""
        exe=self.t.path.parent/"local-test-dm"
        exe.write_text('''#!/usr/bin/env python3
import json,pathlib,sys
msg=sys.stdin.read()
assert "bedroom_attic" not in msg
task=json.loads(msg.splitlines()[-1])["request"]
cmd="[]"
if task["channel"]=="outcome":
    assert task["facts"]==[]  # opening a container generates no narrative
    reply="木柜里只有灰尘。"
elif task["text"]=="岚舟打开木衣柜。":
    reply=""
    cmd='[{"op":"play","command":{"verb":"open","target":"wardrobe"}}]'
else:
    assert task["text"]=="我能看看周围吗？"
    reply="你身边有张床。"
pathlib.Path(sys.argv[sys.argv.index("--output-last-message")+1]).write_text(json.dumps(dict(reply=reply,ops_json=cmd)))
''',encoding="utf-8")
        exe.chmod(0o700)
        def send(uid,text):
            return self.post(0,"declare",dict(uid=uid,rev=self.post(0,"view")["rev"],text=text))
        def settled():
            end=time.monotonic()+9
            while time.monotonic()<end:
                result=self.post(0,"view")
                if result["waiting"]==0:
                    return result
                time.sleep(.06)
            self.fail("worker did not settle request")
        with patch("tools.replay.bridge.invoke",side_effect=lambda data,**opts:invoke(data,str(exe),timeout=3,**opts)):
            worker=Worker(self.t)
            worker.start()
            try:
                send("ask-codex","我能看看周围吗？")
                self.assertIn("你身边有张床",dumps(settled()["dialogue"]))
                self.assertNotIn("你身边有张床",dumps(self.post(1,"view")))
                send("agent-open","岚舟打开木衣柜。")
                own=settled()
                self.assertIn("木柜里只有灰尘",dumps(own["dialogue"]))
                self.assertFalse(own["ticket"])
                self.assertNotIn("木柜里只有灰尘",dumps(self.post(1,"journal")))
                self.assertEqual([q["channel"] for q in self.t.state()["inbox"]],["declare","outcome"])
                self.assertTrue(self.t.state()["things"]["wardrobe"]["open"])
            finally:
                worker.stop.set()
                worker.join(5)

    def test_confirm_check_over_http_has_no_client_dice_or_commands(self):
        self.t.direct([dict(op="check",to="p1",label="辨认符号",expr="1d20+3",dc=14,mode=-1,
                            success="暗号",failure="看不懂",followup=True)])
        v=self.post(0,"view")
        body=dict(uid="roll-once",rev=v["rev"],ticket=v["ticket"]["id"])
        for key in ("actor","cmd","text","reported","mode","expr","dc","faces","total"):
            self.post(0,"roll-check",dict(body,**{key:20}),409)
        self.post(9,"roll-check",body,409)
        self.post(1,"roll-check",body,409)
        self.post(0,"roll-check",dict(body,rev=True),409)
        self.assertEqual(v["rev"],self.t.state()["rev"])
        with ThreadPoolExecutor(4) as pool:
            responses=list(pool.map(lambda _:self.post(0,"roll-check",body),range(4)))
        self.assertEqual(sum(bool(r["receipt"].get("replayed")) for r in responses),3)
        self.assertEqual(len({r["receipt"]["request"] for r in responses}),1)
        self.assertEqual(len([e for e in self.t.history() if e.get("dice")]),1)
        self.assertEqual(responses[0]["receipt"]["dice"]["faces"],[11,11])
        self.assertFalse(any("text" in e for e in responses[0]["view"]["events"]))
        self.assertFalse(any("dice" in e for e in self.post(1,"view")["events"]))
        q,=self.t.state()["inbox"]
        self.assertEqual(q["channel"],"outcome")
        self.assertNotIn("passed",q["check"])
        self.assertEqual(q["check"]["dice"]["total"],14)
        self.assertEqual(q["audience"],["p1"])
        self.assertNotIn("暗号",dumps(self.post(1,"journal")))
        self.post(0,"roll-check",dict(body,uid="roll-again",rev=self.t.state()["rev"]),409)

    def test_retry_requires_owner_current_revision_and_automatic_host(self):
        result=self.post(0,"declare",dict(text="我站着等。",uid="one-line",rev=4))
        qid=result["receipt"]["request"]
        self.t.handoff(qid,"timeout")
        v=self.post(0,"view")
        self.assertTrue(v["interruption"]["retry"])
        self.assertNotIn("interruption",self.post(1,"view"))
        request={"rev":v["rev"]}
        self.post(0,"retry",request,409)
        self.host.bridge="codex"
        self.post(9,"retry",request,409)
        self.post(1,"retry",request,409)
        self.post(0,"retry",dict(request,id=qid),409)
        self.post(0,"retry",dict(request,cmd={"verb":"roll"}),409)
        self.post(0,"retry",{"rev":v["rev"]-1},409)
        after=self.post(0,"retry",request)
        self.assertFalse(after["handoff"])
        self.assertEqual(after["waiting"],1)
        self.assertEqual(after["dialogue"],v["dialogue"])
        self.assertFalse(any("text" in e for e in after["events"]))
        self.post(0,"retry",request,409)
        self.assertEqual([q["id"] for q in self.t.state()["inbox"]],[qid])

    def test_view_and_identity(self):
        self.post(9,"view",status=409)
        self.post(1,"apply",status=409)
        self.post(1,"act",dict(cmd={"verb":"stat","id":"p2"},uid="command1",rev=4),409)
        self.assertEqual({"rev":4},self.post(2,"view",{"since":4}))
        self.assertEqual("p1",self.post(0,"join",{"name":"冒名"})["me"]["id"])
        cmd=dict(verb="drop",target="elder")
        self.post(1,"act",dict(cmd=cmd,actor="p1",uid="command2",rev=4),409)
        self.assertEqual("p1",self.t.state()["things"]["elder"]["owner"])
        self.post(0,"declare",dict(text="我拿起画。",actor="p3",uid="chat0001",rev=4),409)
        self.post(0,"declare",dict(text="我拿起画。",cmd=cmd,uid="chat0001",rev=4),409)
        self.post(0,"declare",dict(text="我拿起画。",uid="chat0001",rev=4))
        self.assertNotIn("我拿起画",dumps(self.post(1,"journal")))
        self.assertIn("我拿起画",dumps(self.post(0,"journal")))
        self.assertEqual(self.t.state()["inbox"][0]["actor"],"p1")
        self.assertEqual(1,self.post(0,"view")["waiting"])
        self.assertEqual(0,self.post(1,"view")["waiting"])
        self.assertFalse(self.post(0,"view")["me"]["equip"])

    def test_no_command_shortcuts(self):
        rev=self.t.state()["rev"]
        for name in ("open","take","roll","answer","move","consult","end","attack","chat"):
            self.post(0,"act",dict(uid="bypass01",rev=rev,cmd={"verb":name,"target":"wardrobe"}),409)
        self.assertEqual(rev,self.t.state()["rev"])
        self.assertFalse(self.t.state()["things"]["wardrobe"].get("open"))

    def test_private_recap(self):
        self.t.direct([dict(op="annotate",id="mirror",to="p1",label="鉴定",text="只有风暴牧师看得见。"),
                       dict(op="damage",id="p1",amount=3),
                       dict(op="heal",id="p1",amount=3)])
        r=self.post(0,"recap")
        self.assertIn("只有风暴",r["text"])
        self.assertEqual(r["stats"]["damage_in"],3)
        self.assertEqual(r["stats"]["recovered"],3)
        other=self.post(1,"recap",{"player":"p1"})
        self.assertNotIn("只有风暴",dumps(other))
        self.assertEqual(other["stats"]["damage_in"],0)
        self.assertEqual(self.post(0,"recap",{"after":r["n"]})["event_count"],0)
    def test_parallel(self):
        rev=self.post(0,"view")["rev"]
        def ask(i):
            return self.post(i,"declare",{"uid":"roll-123","rev":rev,"text":"我投 2d6+2。"})["receipt"]
        with ThreadPoolExecutor(8) as pool:
            receipts=list(pool.map(ask,[0,1,2,3,0,1,2,3]))
        self.assertEqual(4,sum(r.get("replayed",False) for r in receipts))
        self.assertEqual(rev+4,self.post(0,"view")["rev"])
        events=self.post(3,"journal")["events"]
        self.assertEqual(1,sum(e["speaker"]=="player" for e in events))
        self.assertFalse(any("dice" in e for e in self.t.history()))
        self.assertEqual(4,len(self.t.state()["inbox"]))
        self.assertEqual({"p1","p2","p3","p4"},{q["actor"] for q in self.t.state()["inbox"]})
        self.assertEqual(rev+4,json.loads((self.t.path.parent/"resources.json").read_text())["rev"])
        self.assertEqual(4,(self.t.path.parent/"journal.md").read_text().count("我投 2d6+2。"))
        self.assertTrue(all("to" not in v for v in events))
    def test_cancellation_and_preview(self):
        view=self.post(1,"view")
        path=self.post(1,"preview",{"target":"mirror"})
        self.assertIn("path",path)
        self.post(1,"declare",dict(uid="intent01",rev=view["rev"],text="想踹门"))
        q=self.t.state()["inbox"][0]
        self.t.direct([dict(op="check",to="p2",expr="1d20+3",label="踹门",dc=14)],reply={"id":q["id"],"text":"要试试吗？"})
        next_view=self.post(1,"view")
        self.assertTrue(next_view["ticket"])
        self.assertFalse(self.post(3,"view")["ticket"])
        r=self.post(1,"declare",dict(uid="decline1",rev=next_view["rev"],text="我不踹了。"))
        self.assertTrue(self.post(1,"view")["ticket"])
        self.t.resolve(r["receipt"]["request"],dict(verb="cancel",ticket=next_view["ticket"]["id"]))
        self.assertEqual(view["clock"],self.post(1,"view")["clock"])
        self.assertEqual([],self.t.state()["pending"].get("p2",[]))
