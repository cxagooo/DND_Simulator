"""The player stream is disposable. Drafts and tool traffic stay off the page."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from server.agent import AgentWorker,Turn
from server.agent_calls import AgentDesk
from server.agent_rpc import AgentError,Codex
from server.game import Game
from server.store import Table,dumps
from server.streaming import prefix
from server.world import blank
from tools.agent_live import scene


class Streaming(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.t=Table(Path(tmp.name)/"table.sqlite")
        m=scene()
        self.t.create(blank(m),module=m)
        self.a=self.t.invite()
        self.b=self.t.invite()
        self.t.join(self.a,"夏")
        self.t.join(self.b,"雪",1)
        self.t.declare(self.a,"speech00","看看甲架。")
        self.g=Game(self.t.state())
        self.q=self.g.s["inbox"][-1]
        self.w=AgentWorker(self.t)
        self.turn=Turn(self.w,self.g,self.q)
        self.stream=self.t.speech.consumer(self.turn,"dm")
        self.rev=self.g.s["rev"]

    def test_json_escapes_and_surrogates(self):
        text='门缝里，"\\n"。\n他抬手。🕯️'
        raw=json.dumps(dict(audience="self",text=text))
        for i in range(len(raw)+1):
            value=prefix(raw[:i],"dm")
            if value:
                self.assertTrue(text.startswith(value[1]),repr(value))
                value[1].encode()
        self.assertEqual(prefix(raw,"dm"),("self",text))
        self.assertIsNone(prefix('{"route":"dm","text":"候选对白"}',"roleplay"))
        self.assertEqual(prefix('{"route":"reply","text":"「不。」","reason":"幕后"}',"roleplay"),("reply","「不。」"))
        for other in ('{"text":"未标听众"}','{"pages":[{"text":"幕后"}]}','草稿 '+raw):
            self.assertIsNone(prefix(other,"dm"))

    def test_scene_transient_only_then_one_commit(self):
        self.stream('{"audience":"scene","text":"一滴')
        for token in (self.a,self.b):
            packet=self.t.view(token,self.rev,watch="")
            self.assertEqual(packet["stream"],"一滴")
            self.assertNotIn("me",packet)
            self.assertNotIn("一滴",dumps(self.t.dialogue(token)))
        self.assertEqual(self.t.state()["rev"],self.rev)
        self.stream('{"audience":"scene","text":"一滴水。"}')
        self.assertEqual(self.t.view(self.a,self.rev,watch=packet["watch"])["stream"],"一滴水。")
        self.turn.reply(self.q,dict(audience="scene",text="一滴水。"))
        for token in (self.a,self.b):
            packet=self.t.view(token,self.rev,watch="")
            self.assertNotIn("stream",packet)
            self.assertEqual(sum(row["text"]=="一滴水。" for row in packet["dialogue"]),1)

    def test_self_and_stale_world(self):
        self.stream('{"audience":"self","text":"私语')
        self.assertNotIn("stream",self.t.view(self.b,watch=""))
        self.assertNotIn("stream",self.t.view(self.a))
        self.assertNotIn("stream",self.t.view(self.b,watch="fake"))
        self.assertEqual(self.t.view(self.a,watch="")["stream"],"私语")
        self.t.direct([dict(op="flag",key="changed",value=True)])
        self.assertNotIn("stream",self.t.view(self.a,watch=""))

    def test_check_uses_private_audience_even_if_scene_and_atomic_pages(self):
        ready=self.turn("vesper_reply",dict(text="",audience="scene",
            ops=[dict(op="check",to="p1",expr="1d20",mode=0,label="检定",dc=12,success="通过",failure="失败")],
            pages=[dict(id="p1",key="约定",text="黄昏前回来")]))
        self.assertEqual(ready["audience"],"self")
        body=dict(audience="scene",text="请投一次察觉。")
        self.stream(dumps(body))
        self.assertNotIn("stream",self.t.view(self.b,watch=""))
        self.assertEqual(self.t.view(self.a,watch="")["stream"],body["text"])
        self.assertFalse(self.t.view(self.a)["ticket"])
        self.assertNotIn("约定",self.t.view(self.a)["me"]["notes"])
        self.w.client=SimpleNamespace(turn=lambda *a,**k:dumps(body))
        self.w.narrate("test",self.turn)
        self.assertEqual(self.t.view(self.a)["ticket"]["kind"],"check")
        self.assertEqual(self.t.view(self.a)["me"]["notes"]["约定"],"黄昏前回来")
        self.assertNotIn(body["text"],dumps(self.t.dialogue(self.b)))
        self.assertEqual(self.t.state()["rev"],self.rev+1)

    def test_interrupted_preparation_leaves_no_preview_or_writes(self):
        table=self.t
        def answer(text,turn,**opts):
            turn("vesper_reply",dict(text="",pages=[dict(id="p1",key="计划",text="未确认")]))
            opts["on_text"]('{"audience":"self","text":"未说完')
            self.assertEqual(table.view(self.a,watch="")["stream"],"未说完")
            raise AgentError("network")
        self.w.dispatcher.run=lambda *a:dict(route="dm")
        self.w.client=SimpleNamespace(turn=answer,close=lambda:None)
        self.w.process(self.q)
        self.assertIsNone(table.speech.line)
        self.assertTrue(table.view(self.a)["handoff"])
        self.assertNotIn("未确认",dumps(table.state()))
        self.assertNotIn("未说完",dumps(table.dialogue(self.a)))

    def test_only_current_final_message_is_streamed_and_logged_once(self):
        client=Codex()
        client.thread_id="th"
        client.actual_model="fixture"
        client.request=lambda *args:dict(turn=dict(id="turn"))
        raw='{"audience":"self","text":"我听见了。"}'
        messages=[]
        def event(method,**fields):
            messages.append(dict(method=method,params=dict(threadId="th",turnId="turn",**fields)))
        for ident,phase in [("c","commentary"),("f","final_answer")]:
            item=dict(type="agentMessage",id=ident,phase=phase)
            event("item/started",item=item)
            event("item/agentMessage/delta",itemId=ident,delta=raw[:-3])
            event("item/agentMessage/delta",itemId=ident,delta=raw[-3:])
            event("item/completed",item=dict(item,text=raw))
        event("turn/completed",turn=dict(id="turn",status="completed"))
        client.receive=lambda *a:messages.pop(0)
        desk=AgentDesk(self.t)
        seen=[]
        def progress(value):
            seen.append(value)
            self.assertEqual(desk.overview()["live"]["1"]["text"],value)
        with desk.call(client,"dm","test"):
            result=client.turn("test",None,on_text=progress)
        self.assertEqual(result,raw)
        self.assertEqual(seen,[raw[:-3],raw])
        self.assertFalse(desk.overview()["live"])
        events=desk.detail(1)["events"]
        self.assertEqual([e["kind"] for e in events],["session","agentMessage","agentMessage","turn/completed"])

    def test_incomplete_output_is_kept_only_in_owner_trace(self):
        desk=self.w.agents
        with self.assertRaises(AgentError):
            with desk.call(SimpleNamespace(),"dm","test") as record:
                record("item/agentMessage/delta",dict(itemId="f",delta="半句"))
                raise AgentError("network")
        self.assertEqual(desk.detail(1)["events"][0],dict(kind="incomplete",data=dict(itemId="f",text="半句")))
        self.assertFalse(desk.overview()["live"])
        self.assertNotIn("半句",dumps(self.t.view(self.b,watch="")))
