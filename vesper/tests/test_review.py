"""Human-in-the-loop tests with disposable tables, real worker threads and scripted model output."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import time
import unittest

from server.agent import AgentWorker
from server.agent_rpc import AgentError
from server.primitives import Dice,RuleError
from server.store import Table,dumps,ROOT
from server.world import blank
from tools.agent_live import scene

class CoDM(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.rolls=[]
        self.t=Table(Path(tmp.name)/"table.sqlite",Dice(lambda n:self.rolls.append(n) or 9))
        m=scene()
        self.t.create(blank(m),module=m)
        self.a,self.b=self.t.invite(),self.t.invite()
        self.t.join(self.a,"夏")
        self.t.join(self.b,"雪",1)
        self.prompts=[]
        self.answers=[]
        self.script=[]
        self.addCleanup(self.shutdown)

    def shutdown(self):
        if not hasattr(self,"w"):
            return
        self.w.stop.set()
        self.w.join(4)
        self.assertFalse(self.w.is_alive())

    def start(self):
        test=self
        class Client:
            def __init__(self,*_): pass
            def open(self,instructions,tools,*args,**kwargs):
                if not tools:
                    raise AssertionError("no automatic router")
                return "co-dm"
            def turn(self,text,callback,**kwargs):
                test.prompts.append(text)
                return test.script.pop(0)(callback,kwargs.get("on_text"))
            def close(self): pass
        self.w=AgentWorker(self.t,factory=Client,co_dm=True)
        self.desk=self.w.review
        self.w.start()

    def wait(self,fn):
        end=time.monotonic()+4
        while time.monotonic()<end:
            result=fn()
            if result:
                return result
            time.sleep(.015)
        self.fail(str(self.desk.snapshot()["proposal"]))

    def proposal(self,kind):
        p=self.wait(lambda:self.desk.snapshot()["proposal"])
        self.assertEqual(p["kind"],kind,p)
        return p

    def decide(self,kind,note=""):
        p=self.proposal(kind)
        self.desk.decide(p["ticket"],note)
        return p

    def message_done(self):
        return self.wait(lambda:self.desk.snapshot()["messages"][-1]["status"]=="done")

    def personal(self,p,text="我来回答。",to="p1"):
        return self.desk.reply(p["ticket"],p["qid"],p["ticket"],self.desk.snapshot()["rev"],to,text)

    def test_auto_approve_releases_private_tool_and_waiting_turn_then_drains_queue(self):
        self.start()
        self.assertFalse(self.desk.snapshot()["auto_approve"])
        def private(call,_):
            call("vesper_adjudicate",dict(ops=[dict(op="journal",to="p1",text="窗外有光。")]))
            return dumps(dict(text="私下的回执"))
        def first(call,_):
            call("vesper_read",dict(source="notes"))
            call("vesper_adjudicate",dict(ops=[dict(op="roll",expr="1d20",key="look")]))
            call("vesper_reply",dict(text="",ops=[dict(op="clock",seconds=5)]))
            return dumps(dict(audience="self",text="过了五秒。"))
        self.script.extend([private,first,lambda call,_:call("vesper_reply",dict(text="起风了。",audience="team"))])
        self.t.declare(self.a,"auto-first","我等一下。")
        self.t.declare(self.b,"auto-next","还有呢？")
        start=self.proposal("start")
        self.desk.message("auto-private","只通知夏")
        self.wait(lambda:self.desk.snapshot()["proposal"]["kind"]=="private")
        tool=self.proposal("private")
        self.desk.set_auto_approve(True)
        self.wait(lambda:not self.desk.snapshot()["queue"])
        for ticket in (start["ticket"],tool["ticket"]):
            with self.assertRaises(RuleError):
                self.desk.decide(ticket,"")
        self.assertEqual(self.rolls,[20])
        self.assertEqual(self.t.state()["clock"],5)
        self.assertEqual(len(self.prompts),3)
        self.assertEqual(self.desk.snapshot()["messages"][-1]["answer"],"私下的回执")
        for seat in (self.a,self.b):
            lines=[m["text"] for m in self.t.dialogue(seat)]
            self.assertNotIn("私下的回执",lines)
            self.assertEqual(lines.count("窗外有光。"),int(seat==self.a))
            self.assertEqual(lines.count("过了五秒。"),int(seat==self.a))
            self.assertEqual(lines.count("起风了。"),1)

    def test_switch_mid_generation_stops_at_next_tool_or_reply(self):
        self.start()
        self.desk.set_auto_approve(True)
        started,resume,called,finish=Event(),Event(),Event(),Event()
        def act(call,_):
            started.set()
            resume.wait(3)
            call("vesper_adjudicate",dict(ops=[dict(op="clock",seconds=9)]))
            called.set()
            finish.wait(3)
            return dumps(dict(audience="self",text="抵达。"))
        self.script.append(act)
        self.t.declare(self.a,"auto-mid","向前走")
        self.assertTrue(started.wait(3))
        self.desk.set_auto_approve(False)
        resume.set()
        tool=self.proposal("tool")
        self.assertEqual(self.t.state()["clock"],0)
        self.desk.set_auto_approve(True)
        self.assertTrue(called.wait(3))
        self.desk.set_auto_approve(False)
        finish.set()
        reply=self.proposal("reply")
        self.assertEqual(self.t.state()["clock"],9)
        self.assertTrue(self.t.view(self.a)["waiting"])
        self.desk.set_auto_approve(True)
        self.desk.set_auto_approve(True)
        self.wait(lambda:not self.t.view(self.a)["waiting"])
        self.assertEqual([m["text"] for m in self.t.dialogue(self.a)].count("抵达。"),1)
        for p in (tool,reply):
            with self.assertRaises(RuleError):
                self.desk.decide(p["ticket"],"")
        self.shutdown()
        self.start()
        self.assertFalse(self.desk.snapshot()["auto_approve"])

    def test_auto_approve_pauses_on_failure_instead_of_retrying_forever(self):
        self.start()
        def fail(*_):
            raise AgentError("network")
        self.script.extend([fail,lambda *_:dumps(dict(audience="self",text="继续。"))])
        self.desk.set_auto_approve(True)
        self.t.declare(self.a,"auto-err","还有什么？")
        self.assertEqual(self.proposal("start")["error"],"network")
        self.assertFalse(self.desk.snapshot()["auto_approve"])
        self.assertEqual(len(self.prompts),1)
        self.desk.set_auto_approve(True)
        self.wait(lambda:not self.t.view(self.a)["waiting"])
        self.assertEqual(len(self.prompts),2)

    def test_select_later_turn_then_cancel_current_and_queued_silently(self):
        self.start()
        for seat,uid,text in ((self.a,"skip-000","我推门。"),(self.b,"skip-001","我跳舞。"),
                              (self.b,"skip-002","看看木锁。")):
            self.t.declare(seat,uid,text)
        start=self.proposal("start")
        before=self.t.state()
        first,second,third=[q["id"] for q in before["inbox"]]
        self.desk.select(third,start["ticket"])
        chosen=self.proposal("start")
        self.assertEqual(chosen["qid"],third)
        self.assertEqual(before,self.t.state())
        self.assertEqual([q["id"] for q in self.desk.snapshot()["queue"]],[first,second,third])
        self.assertFalse(self.prompts)
        with self.assertRaises(RuleError):
            self.desk.decide(start["ticket"],"")
        with self.assertRaises(RuleError):
            self.desk.cancel(third,start["ticket"])
        with self.assertRaises(RuleError):
            self.desk.cancel(third,"")
        self.desk.cancel(second,"")
        self.assertEqual(chosen,self.proposal("start"))
        self.assertEqual(self.t.view(self.b)["waiting"],1)
        self.script.append(lambda *_:dumps(dict(audience="self",text="锁上有泥。")))
        self.decide("start")
        self.decide("reply")
        again=self.proposal("start")
        self.assertEqual(again["qid"],first)
        self.assertNotEqual(again["ticket"],start["ticket"])
        self.assertEqual(len(self.prompts),1)
        data=json.loads(self.prompts[0].splitlines()[-1])
        self.assertEqual(data["request"]["id"],third)
        self.assertNotIn("我推门。",dumps(data))
        self.assertNotIn("我跳舞。",dumps(data))
        self.assertEqual(self.t.dialogue(self.b)[-1]["text"],"锁上有泥。")
        before=self.t.state()
        self.desk.cancel(first,again["ticket"])
        self.wait(lambda:not self.desk.snapshot()["active"])
        with self.assertRaises(RuleError):
            self.desk.cancel(first,"")
        after=self.t.state()
        for key in ("seq","clock","world_rev","events","things","pending"):
            self.assertEqual(before[key],after[key])
        self.assertFalse(self.t.view(self.a)["waiting"])
        self.assertEqual([q["state"] for q in after["inbox"]],["cancelled","cancelled","answered"])
        self.assertFalse(self.desk.snapshot()["queue"])
        self.assertEqual(len(self.prompts),1)
        self.assertFalse(self.rolls)

    def test_cancel_suspended_tool_and_draft_never_commits_or_retries(self):
        self.start()
        def tool(call,_):
            call("vesper_adjudicate",dict(ops=[dict(op="clock",seconds=3)]))
            self.fail("cancel resumed the model")
        def staged(call,_):
            call("vesper_reply",dict(text="",ops=[dict(op="clock",seconds=9)]))
            return dumps(dict(audience="team",text="未发布的草稿"))
        self.script.extend([tool,staged])
        for kind in ("tool","reply"):
            self.t.declare(self.a,"cancel-"+kind,"还要多久？")
            self.decide("start")
            if kind=="reply":
                self.decide("tool")
            p=self.proposal(kind)
            before=self.t.state()
            self.desk.cancel(p["qid"],p["ticket"])
            self.wait(lambda:not self.desk.snapshot()["active"])
            self.assertEqual(self.t.state()["events"],before["events"])
            self.assertEqual(self.t.state()["clock"],0)
            self.assertFalse(self.t.view(self.a)["waiting"])
            with self.assertRaises(RuleError):
                self.desk.decide(p["ticket"],"")
        self.assertEqual(len(self.prompts),2)
        self.assertFalse(self.desk.snapshot()["queue"])

    def test_cancel_keeps_approved_steps_and_blocks_stale_tickets(self):
        self.start()
        def turn(call,_):
            call("vesper_adjudicate",dict(ops=[dict(op="clock",seconds=4)]))
            return dumps(dict(audience="self",text="这句不能发出。"))
        self.script.append(turn)
        self.t.declare(self.a,"cancel-step","等一下。")
        self.decide("start")
        tool=self.proposal("tool")
        other=self.t.declare(self.b,"later-player","我先看看。")["receipt"]["request"]
        with self.assertRaises(RuleError):
            self.desk.select(other,tool["ticket"])
        self.decide("tool")
        reply=self.proposal("reply")
        with self.assertRaises(RuleError):
            self.desk.cancel(reply["qid"],tool["ticket"])
        self.desk.cancel(reply["qid"],reply["ticket"])
        self.assertEqual(self.proposal("start")["qid"],other)
        self.assertEqual(self.t.state()["clock"],4)
        self.assertNotIn("这句不能发出",dumps(self.t.dialogue(self.a)))
        self.assertFalse(self.t.view(self.a)["waiting"])

    def test_cancel_before_generation_survives_reconnect_and_preserves_shared_context(self):
        self.start()
        event=self.t.direct([dict(op="journal",to="p2",text="墙上有记号。")])["events"][-1]
        self.t.share_journal(self.b,"shared-1",[event["n"]],["p1"])
        self.t.declare(self.a,"cancel-one","我要推墙。")
        p=self.proposal("start")
        before=self.t.state()
        self.desk.cancel(p["qid"],p["ticket"])
        self.wait(lambda:not self.desk.snapshot()["active"])
        self.assertFalse(self.w.agents.overview()["calls"])
        self.assertEqual(before["events"],self.t.state()["events"])
        self.shutdown()
        self.start()
        self.assertFalse(self.desk.snapshot()["queue"])
        self.script.append(lambda *_:dumps(dict(audience="self",text="没有变化。")))
        self.t.declare(self.a,"check-again","看记号。")
        self.decide("start")
        self.decide("reply")
        data=json.loads(self.prompts[0].splitlines()[-1])
        self.assertNotIn("我要推墙。",dumps(data))
        self.assertEqual(data["shared"][0]["text"],event["text"])

    def test_human_reply_skips_model_is_scoped_and_moves_to_next_player(self):
        self.start()
        self.t.declare(self.a,"speaker1","我看看脚印。")
        first=self.proposal("start")
        self.t.declare(self.b,"speaker2","我听听声音。")
        with self.assertRaises(RuleError):
            self.personal(first," ")
        with self.assertRaises(RuleError):
            self.personal(first,to="p2")
        self.assertEqual(first,self.proposal("start"))
        self.personal(first,"你看到两行脚印。")
        second=self.proposal("start")
        self.assertNotEqual(first["qid"],second["qid"])
        with self.assertRaises(RuleError):
            self.personal(first)
        self.assertFalse(self.t.view(self.a)["waiting"])
        self.assertTrue(self.t.view(self.b)["waiting"])
        self.assertNotIn("两行脚印",dumps(self.t.view(self.b)))
        self.t.declare(self.a,"speaker3","后来呢？")
        self.t.declare(self.b,"speaker4","还没轮到我。")
        self.personal(second,"远处传来一声长啸。","team")
        self.proposal("start")
        for seat in (self.a,self.b):
            self.assertEqual(self.t.dialogue(seat)[-1]["text"],"远处传来一声长啸。")
        self.assertNotIn("我听听声音",dumps(self.t.dialogue(self.a)))
        self.assertIsNone(self.w.client)
        self.assertFalse(self.prompts)
        self.assertFalse(self.w.agents.overview()["calls"])
        journal=(self.t.path.parent/"journal.md").read_text()
        self.assertEqual(journal.count("两行脚印"),1)
        self.assertEqual(journal.count("远处传来"),1)
        self.script.append(lambda *_:dumps(dict(audience="self",text="现在又静了。")))
        self.decide("start")
        self.decide("reply")
        self.assertIn("远处传来",self.prompts[0])
        self.assertNotIn("还没轮到我",self.prompts[0])

    def test_takeover_abandons_pending_tools_and_staged_edits(self):
        self.start()
        def pending(call,_):
            call("vesper_adjudicate",dict(ops=[dict(op="clock",seconds=3)]))
            call("vesper_adjudicate",dict(ops=[dict(op="clock",seconds=7)]))
            self.fail("A pending tool was resumed after the DM answered")
        def staged(call,_):
            call("vesper_reply",dict(text="",ops=[dict(op="clock",seconds=9)]))
            return dumps(dict(audience="team",text="不能发送"))
        self.script.extend([pending,staged])
        for kind in ("tool","reply"):
            self.t.declare(self.a,"takeover-"+kind,"接下来呢？")
            self.decide("start")
            self.decide("tool")
            p=self.proposal(kind)
            self.personal(p)
            self.wait(lambda:not self.desk.snapshot()["active"])
            with self.assertRaises(RuleError):
                self.desk.decide(p["ticket"],"")
            self.assertEqual(self.t.state()["clock"],3)
            self.assertEqual(self.t.dialogue(self.a)[-1]["text"],"我来回答。")
            self.assertNotIn("不能发送",dumps(self.t.state()))
            self.assertEqual(self.t.setting("host")["stage"],"human_reply")
        self.assertEqual(len(self.prompts),2)

    def test_direct_message_with_no_players_or_declarations(self):
        self.t=Table(self.t.path.parent/"empty"/"table.sqlite")
        m=scene()
        self.t.create(blank(m),module=m)
        before=self.t.state()
        self.start()
        started,finish=Event(),Event()
        def respond(call,stream):
            stream('{"text":"后台密谈')
            started.set()
            finish.wait(3)
            return dumps(dict(text="后台密谈，无需开团。"))
        self.script.append(respond)
        self.desk.message("prep-0001","私下讨论工坊")
        self.desk.message("prep-0001","私下讨论工坊")
        with self.assertRaises(RuleError):
            self.desk.message("prep-0001","不是同一条")
        self.assertTrue(started.wait(3))
        self.assertEqual(self.desk.snapshot()["messages"][0]["answer"],"后台密谈")
        self.assertIn("私下讨论工坊",self.prompts[0])
        finish.set()
        self.message_done()
        self.assertFalse(self.desk.snapshot()["proposal"])
        self.assertEqual(self.t.state(),before)
        self.assertEqual(len(self.desk.snapshot()["messages"]),1)

    def test_private_chat_does_not_consume_start_ticket_or_leak_to_a_player(self):
        self.start()
        self.t.declare(self.a,"player001","我等一会儿。")
        start=self.proposal("start")
        def advise(call,stream):
            self.answers.append(call("vesper_adjudicate",dict(ops=[dict(op="clock",seconds=6)])))
            self.answers.append(call("vesper_adjudicate",dict(ops=[dict(op="clock",seconds=10)])))
            return dumps(dict(text="只告诉主持人。"))
        self.script.extend([advise,lambda *_:dumps(dict(audience="self",text="天黑了。"))])
        self.desk.message("private1","帮我调整时间")
        self.wait(lambda:self.desk.snapshot()["proposal"]["kind"]=="private")
        with self.assertRaises(RuleError):
            self.desk.decide(start["ticket"],"")
        self.decide("private","十秒")
        self.wait(lambda:self.desk.snapshot()["proposal"]["kind"]=="private")
        self.assertEqual(self.answers[0]["human_dm"],"十秒")
        self.assertEqual(self.t.state()["clock"],0)
        self.decide("private")
        self.message_done()
        client=self.w.client
        self.assertEqual(self.t.state()["clock"],10)
        self.assertEqual(self.proposal("start"),start)
        self.assertNotIn("只告诉主持人",dumps(self.t.state()))
        self.assertNotIn("帮我调整时间",dumps(self.t.dialogue(self.a)))
        self.assertEqual(len(self.prompts),1)
        self.decide("start")
        self.decide("reply")
        self.wait(lambda:not self.t.view(self.a)["waiting"])
        self.assertIs(self.w.client,client)
        self.assertEqual(self.t.dialogue(self.a)[-1]["text"],"天黑了。")

    def test_private_announcement_requires_approval_and_preserves_player_request(self):
        self.start()
        self.t.declare(self.a,"waiting-001","我要搜查这个屋子。")
        start=self.proposal("start")
        def direct(call,_):
            self.answers.append(call("vesper_reply",dict(text="别发这句。",audience="team",
                ops=[dict(op="clock",seconds=99)])))
            self.answers.append(call("vesper_reply",dict(text="工匠喊道：「小心炉火！」",audience="p2",
                ops=[dict(op="clock",seconds=2)])))
            return dumps(dict(text="主持人回执，已通知雪。"))
        self.script.append(direct)
        self.desk.message("director-1","幕后安排，工匠提醒雪。")
        self.wait(lambda:self.desk.snapshot()["proposal"]["kind"]=="private")
        first=self.decide("private","只提醒雪。")
        self.assertEqual(first["recipients"],["p1","p2"])
        self.wait(lambda:self.desk.snapshot()["proposal"]["kind"]=="private")
        self.assertEqual(self.t.state()["clock"],0)
        self.assertEqual(self.t.view(self.a)["waiting"],1)
        self.assertFalse(self.answers[0]["committed"])
        self.assertEqual(self.decide("private")["recipients"],["p2"])
        self.message_done()
        self.assertEqual(self.proposal("start"),start)
        self.assertEqual(self.t.state()["clock"],2)
        self.assertEqual(self.t.dialogue(self.b)[-1]["text"],"工匠喊道：「小心炉火！」")
        self.assertNotIn("小心炉火",dumps(self.t.dialogue(self.a)))
        self.assertNotIn("别发这句",dumps(self.t.state()))
        self.assertNotIn("幕后安排",dumps(self.t.state()))
        self.assertNotIn("主持人回执",dumps(self.t.state()))
        self.assertEqual(self.desk.snapshot()["messages"][-1]["receipt"]["sent"],{"p2":1})
        self.assertEqual(len(self.t.state()["inbox"]),1)

    def test_private_chat_queued_while_agent_waits_for_tool_approval(self):
        self.start()
        def host(call,stream):
            call("vesper_status",{})
            return dumps(dict(audience="self",text="只给玩家。"))
        self.script.extend([host,lambda *_:dumps(dict(text="私信回执"))])
        self.t.declare(self.a,"player002","还好吗？")
        self.decide("start")
        p=self.proposal("tool")
        self.desk.message("private2","后台消息")
        self.assertEqual(self.desk.snapshot()["messages"][-1]["status"],"queued")
        self.assertEqual(self.decide("tool"),p)
        self.decide("reply")
        self.message_done()
        self.assertEqual(self.t.dialogue(self.a)[-1]["text"],"只给玩家。")
        self.assertNotIn("私信回执",dumps(self.t.state()))

    def test_private_stream_preinstruction_and_multiple_rewrites(self):
        self.start()
        arrived,finish=Event(),Event()
        def draft(call,stream):
            stream('{"audience":"team","text":"这是秘密')
            arrived.set()
            finish.wait(3)
            return dumps(dict(audience="team",text="不能给玩家看"))
        self.script.extend([draft,lambda *_:dumps(dict(audience="team",text="第二稿")),
                            lambda *_:dumps(dict(audience="self",text="最后一稿"))])
        self.t.declare(self.a,"first001","我走一步。")
        self.t.declare(self.b,"second01","我跟着他。")
        p=self.proposal("start")
        self.assertFalse(self.prompts)
        self.assertEqual(len(self.desk.snapshot()["queue"]),2)
        self.desk.decide(p["ticket"],"只给夏看。")
        self.assertTrue(arrived.wait(3))
        self.assertIn("只给夏看。",self.prompts[0])
        self.assertEqual(self.desk.snapshot()["partial"],"这是秘密")
        for seat in (self.a,self.b):
            self.assertNotIn("stream",self.t.view(seat,watch=""))
        finish.set()
        self.assertEqual(self.proposal("reply")["recipients"],["p1","p2"])
        with self.assertRaises(RuleError):
            self.desk.decide(p["ticket"],"")
        self.decide("reply","去掉秘密")
        self.decide("reply","改成私聊")
        self.assertIn("改成私聊",self.wait(lambda:len(self.prompts)==3 and self.prompts[-1]))
        self.assertEqual(self.proposal("reply")["recipients"],["p1"])
        self.assertEqual(self.t.view(self.a)["waiting"],1)
        self.decide("reply")
        self.assertNotEqual(self.proposal("start")["qid"],p["qid"])
        self.assertEqual(len(self.prompts),3)
        self.assertEqual(self.t.dialogue(self.a)[-1]["text"],"最后一稿")
        self.assertNotIn("最后一稿",dumps(self.t.view(self.b)))
        for secret in ("不能给玩家看","第二稿","只给夏看。","去掉秘密"):
            self.assertNotIn(secret,dumps(self.t.state()))

    def test_tool_rejection_real_roll_and_combined_delivery(self):
        self.start()
        hp=self.t.view(self.a)["me"]["hp"]
        def tools(call,stream):
            self.answers.append(call("vesper_read",dict(source="notes")))
            self.answers.append(call("vesper_adjudicate",dict(ops=[dict(op="roll",expr="1d20",key="hide")])))
            self.answers.append(call("vesper_resolve",dict(cmd=dict(verb="move",at=[4,3]))))
            self.answers.append(call("vesper_adjudicate",dict(ops=[dict(op="damage",id="p1",amount=5)])))
            self.answers.append(call("vesper_reply",dict(text="损失两点生命。",ops=[dict(op="damage",id="p1",amount=2)],
                                pages=[dict(id="gm",key="约定",text="三点钟")],audience="self")))
        self.script.append(tools)
        self.t.declare(self.a,"testtool","我来试试")
        self.decide("start")
        self.assertEqual(self.decide("tool","不需要笔记")["tool"],"vesper_read")
        self.proposal("tool")
        self.assertEqual(self.answers[0]["human_dm"],"不需要笔记")
        self.assertFalse(self.rolls)
        old=self.decide("tool")
        self.proposal("tool")
        self.assertEqual(self.rolls,[20])
        with self.assertRaises(RuleError):
            self.desk.decide(old["ticket"],"")
        self.assertEqual(self.t.view(self.a)["me"]["at"],[3,3])
        self.decide("tool")
        self.proposal("tool")
        self.assertEqual(self.t.view(self.a)["me"]["at"],[4,3])
        self.decide("tool","只扣两点")
        p=self.proposal("reply")
        self.assertEqual(p["ops"][0]["amount"],2)
        self.assertEqual(p["pages"][0]["text"],"三点钟")
        self.assertEqual(self.t.view(self.a)["me"]["hp"],hp)
        self.assertNotIn("三点钟",dumps(self.t.state()))
        self.decide("reply")
        self.wait(lambda:not self.t.view(self.a)["waiting"])
        self.assertEqual(self.t.view(self.a)["me"]["hp"],hp-2)
        self.assertEqual(self.rolls,[20])
        self.assertEqual(self.t.state()["pages"]["gm"]["约定"],"三点钟")

    def test_returned_prepared_changes_do_not_stick_to_next_draft(self):
        self.start()
        def first(call,stream):
            call("vesper_reply",dict(text="",ops=[dict(op="clock",seconds=5)]))
            return dumps(dict(audience="self",text="过了五秒。"))
        self.script.extend([first,lambda *_:dumps(dict(audience="self",text="一切如常。"))])
        self.t.declare(self.a,"prep-test","等一下")
        self.decide("start")
        self.decide("tool")
        self.assertEqual(self.decide("reply","撤回时间")["ops"][0]["seconds"],5)
        self.assertEqual(self.decide("reply")["ops"],[])
        self.wait(lambda:not self.t.view(self.a)["waiting"])
        self.assertEqual(self.t.state()["clock"],0)

    def test_art_agent_requires_approval_for_its_own_tools(self):
        tracks=json.loads((ROOT/"examples"/"wolf.json").read_text())[0]["tracks"]
        def propose(call,stream):
            call("vesper_engine",dict(key="moon",brief="银月",target="p1"))
            call("vesper_reply",dict(text="银月。",ops=[dict(op="visual",key="moon",id="p1",design="moon")]))
        def build(call,stream):
            call("engine_validate",dict(tracks=tracks))
            self.answers.append(call("engine_deliver",dict(description="初稿")))
            call("engine_deliver",dict(description="第二稿"))
        self.script.extend([propose,build])
        self.start()
        self.t.declare(self.a,"arttest1","添加银月")
        self.decide("start")
        self.decide("tool")
        self.decide("reply")
        self.assertEqual(self.decide("engine")["tool"],"engine_validate")
        self.assertEqual(self.decide("engine","改一下说明")["tracks"],tracks)
        self.proposal("engine")
        self.assertEqual(self.answers[-1]["human_dm"],"改一下说明")
        self.assertFalse(self.t.state()["designs"]["moon"])
        self.decide("engine")
        self.wait(lambda:self.t.setting("atelier")["moon"]["status"]=="ready")
        self.assertEqual(self.t.setting("atelier")["moon"]["description"],"第二稿")

    def test_auto_approval_includes_background_workshop(self):
        tracks=json.loads((ROOT/"examples"/"wolf.json").read_text())[0]["tracks"]
        def propose(call,_):
            call("vesper_engine",dict(key="moon",brief="银月",target="p1"))
            call("vesper_reply",dict(text="银月。",ops=[dict(op="visual",key="moon",id="p1",design="moon")]))
        def build(call,_):
            call("engine_validate",dict(tracks=tracks))
            call("engine_deliver",dict(description="已完成"))
        self.script.extend([propose,build])
        self.start()
        self.desk.set_auto_approve(True)
        self.t.declare(self.a,"auto-art","添加银月")
        self.wait(lambda:(self.t.setting("atelier") or {}).get("moon",{}).get("status")=="ready")
        self.assertIsNone(self.desk.snapshot()["proposal"])
        self.assertEqual(self.t.setting("atelier")["moon"]["description"],"已完成")

    def test_confirmed_player_check_is_not_repeated_while_waiting(self):
        self.start()
        self.t.direct([dict(op="check",label="体操",expr="1d20+3",to="p1")])
        v=self.t.view(self.a)
        self.t.roll_check(self.a,"check111",v["rev"],v["ticket"]["id"])
        self.proposal("start")
        self.assertEqual(self.desk.snapshot()["queue"][0]["check"]["dice"]["total"],12)
        self.assertFalse(self.prompts)
        self.assertEqual(self.rolls,[20])

    def test_restart_and_disconnect_never_approve(self):
        self.start()
        self.script.append(lambda call,_:call("vesper_engine",dict(key="moon",target="p1",brief="银月")))
        self.t.declare(self.a,"restart1","开始制作")
        self.decide("start")
        old=self.proposal("tool")
        key=self.desk.key
        self.shutdown()
        self.assertFalse(self.t.setting("atelier"))
        self.start()
        self.assertFalse(self.desk.authorized(key))
        self.assertEqual(self.proposal("start")["qid"],old["qid"])
        with self.assertRaises(RuleError):
            self.desk.decide(old["ticket"],"")
        self.assertEqual(len(self.prompts),1)

    def test_stale_draft_and_agent_errors_require_new_start(self):
        self.start()
        def interrupted(*_):
            raise AgentError("network")
        self.script.extend([lambda *_:dumps(dict(audience="self",text="旧版本")),interrupted])
        self.t.declare(self.a,"stale001","这里有变化吗")
        self.decide("start")
        self.proposal("reply")
        self.t.direct([dict(op="clock",seconds=6)])
        self.decide("reply")
        self.assertEqual(self.decide("start")["error"],"stale")
        self.assertEqual(self.proposal("start")["error"],"network")
        self.assertEqual(len(self.prompts),2)
        self.assertNotIn("旧版本",dumps(self.t.state()))
        self.assertNotIn("handoff",self.t.state()["inbox"][-1])

    def test_host_only_launch_remembers_mode_and_rotates_private_link(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from types import SimpleNamespace
        from server.session import start
        keys=set()
        for choice,enabled in ((True,True),(None,True),(False,False),(None,False)):
            args=SimpleNamespace(serve=True,codex=True,co_dm=choice,bind="127.0.0.1",
                                 invites=0,model=None,voice="default",effort=None)
            with redirect_stdout(StringIO()):
                tokens,self.w=start(self.t,args,"http://127.0.0.1:8000")
            self.assertFalse(tokens)
            self.assertEqual(bool(self.w.review),enabled)
            if enabled:
                key=self.w.review.key
                self.assertNotIn(key,keys)
                keys.add(key)
            self.shutdown()
        self.assertEqual(self.t.state()["players"],["p1","p2"])
