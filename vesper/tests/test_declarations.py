"""The public table only knows the last text in the player's editor."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools.replay.bridge import dispatch
from server.primitives import Dice, RuleError
from server.store import Table, DEFAULT, ROOT, dumps
from server.tools import host_call
from server.world import load_module


def say(text,*ops):
    return dict(reply=text,ops_json=dumps(ops))


def use(verb,**args):
    return say("",dict(op="play",command=dict(verb=verb,**args)))


class Declarations(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)
        self.draws=[]
        def one(sides):
            self.draws.append(sides)
            return min(sides,11)
        self.t=Table(self.path/"table.sqlite",Dice(one))
        self.t.create(load_module(DEFAULT,"bedroom"))
        self.a,self.b=self.t.invite(),self.t.invite()
        self.t.join(self.a)
        self.t.join(self.b,role=1)
        self.i=0

    def submit(self,text,token=None):
        self.i+=1
        return self.t.declare(token or self.a,f"test-{self.i}",text)["receipt"]["request"]

    def files(self):
        card=json.loads((self.path/"resources.json").read_text())
        journal=(self.path/"journal.md").read_text()
        self.assertEqual(card["rev"],self.t.state()["rev"])
        self.assertIn(f'<!-- rev {card["rev"]} -->',journal)
        return card["players"],journal

    def test_declaration_no_side_effects(self):
        before=self.t.state()
        qid=self.submit("岚舟用战锤佯攻，先别出手。\n我想看她怎么反应。")
        after=self.t.state()
        for field in ("things","pending","clock","fights","flags","memory","vote"):
            self.assertEqual(before[field],after[field],field)
        self.assertFalse(self.draws)
        q=after["inbox"][0]
        self.assertNotIn("intent",q)
        self.assertNotIn("command",q)
        self.assertEqual("p1",q["actor"])
        self.assertIn("先别出手",q["text"])
        self.assertNotIn("先别出手",dumps(self.t.view(self.b)))
        self.assertNotIn("虹膜",dumps(self.t.view(self.a)))
        self.t.direct([dict(op="share",to="scene")],reply=dict(id=qid,to="scene",text="她退了一步，盯着你的手。"))
        self.assertFalse(self.draws)
        self.assertEqual(self.t.state()["things"],before["things"])
        for key in (self.a,self.b):
            rows=self.t.dialogue(key)
            self.assertEqual([r["speaker"] for r in rows],["dm","player","dm"])
            self.assertEqual(rows[-2]["name"],"岚舟")
            self.assertEqual(rows[-2]["text"],q["text"])
            self.assertEqual(rows,self.t.view(key)["dialogue"])
        cards,log=self.files()
        self.assertIn("岚舟用战锤佯攻",log)
        self.assertIn("她退了一步",log)
        self.assertNotIn("加入冒险",log)
        self.assertNotIn("席位码",log)
        self.assertEqual(cards["p1"]["hp"],10)
        self.assertEqual(cards["p1"]["slots"],2)
        self.assertIn("elder",[entry["id"] for entry in cards["p1"]["bag"]])

    def test_dice_once_even_after_interruption(self):
        req=self.submit("我想投 1d20+2。")
        self.assertFalse(self.draws)
        def abort(data):
            if data["request"]["channel"]=="declare":
                return use("roll",expr="1d20+2")
            self.assertIn("13",dumps(data["request"]["facts"]))
            self.assertEqual(data["actions"],{})
            raise TimeoutError
        self.assertRaises(TimeoutError,dispatch,self.t,req,abort)
        self.assertEqual(self.draws,[20])
        table=Table(self.t.path,Dice(lambda _: self.fail("rerolled")))
        self.assertEqual(host_call(table,"inbox",{})[0]["channel"],"outcome")
        self.assertRaises(RuleError,dispatch,table,req,lambda _:use("roll",expr="1d20"))
        self.assertTrue(table.resolve(req,dict(verb="roll",expr="1d20+2",mode=0))["replayed"])
        dispatch(table,req,lambda _:say("骰面十一，加二一共十三。"))
        self.assertEqual(self.t.view(self.a)["waiting"],0)
        self.assertEqual(len(self.t.dialogue(self.a)),3)
        self.assertNotIn("骰面十一",dumps(self.t.dialogue(self.b)))
        self.assertEqual(len([e for e in table.history() if e["kind"]=="roll"]),1)

    def test_open_only_after_agent_and_only_dm_prose(self):
        req=self.submit("我打开木衣柜。")
        self.assertFalse(self.t.state()["things"]["wardrobe"].get("open"))
        def dm(ctx):
            msg=ctx["request"]
            if msg["channel"]=="declare":
                self.assertEqual(msg["text"],"我打开木衣柜。")
                return use("open",target="wardrobe",actor="p2",ops=[{"op":"remove","id":"mirror"}])
            self.assertEqual(msg["facts"],[])
            self.assertNotIn("苹果汁",dumps(ctx))
            return say("柜门吱呀一声开了，里面空空荡荡。")
        dispatch(self.t,req,dm)
        self.assertTrue(self.t.state()["things"]["wardrobe"]["open"])
        self.assertFalse(self.t.state()["things"]["mirror"].get("removed"))
        self.assertFalse([e for e in self.t.history() if e["kind"]=="move"])
        self.assertEqual(len(self.t.dialogue(self.b)),1)
        _,book=self.files()
        self.assertNotIn("移动 10 尺",book)
        self.assertNotIn("里面是空的",book)
        self.assertIn("柜门吱呀",book)

    def test_plain_questions_checks_and_physical_dice(self):
        self.t.direct([dict(op="dice_policy",physical=True)])
        req=self.submit("我隔着门听脚步。")
        check=dict(op="check",label="辨认脚步",expr="1d20+1",mode=0,dc=10,success="很轻的脚步",failure="风声")
        dispatch(self.t,req,lambda _:say("请投察觉。",check))
        self.assertFalse(self.draws)
        self.assertEqual(self.t.dialogue(self.a)[-1]["text"],"请投察觉。")
        self.assertEqual(len(self.t.dialogue(self.a)),3)
        self.assertNotIn("请投察觉",dumps(self.t.dialogue(self.b)))
        ticket=self.t.view(self.a)["ticket"]
        self.assertEqual(ticket["report_count"],1)
        r=self.submit("我的实体骰点数为 12")
        self.assertRaises(RuleError,dispatch,self.t,r,lambda _:use("answer",choice="roll",reported=[20]))
        def dm(data):
            if data["request"]["channel"]=="declare":
                return use("answer",choice="roll",reported=[12])
            self.assertNotIn("很轻的脚步",dumps(data["request"]["facts"]))
            self.assertEqual(data["request"]["check"]["dice"]["total"],13)
            return say("你分辨出一串很轻的脚步。")
        dispatch(self.t,r,dm)
        self.assertFalse(self.draws)
        self.assertFalse(self.t.view(self.a)["ticket"])
        self.assertNotIn("很轻的脚步",dumps(self.t.dialogue(self.b)))
        self.assertIn("很轻的脚步",dumps(self.t.dialogue(self.a)))

    def test_confirm_rolls_before_the_agent_with_private_structured_result(self):
        text="我翻个跟头。"
        qid=self.submit(text)
        check=dict(op="check",label="体操检定",expr="1d20+2",mode=1,dc=14,
                   success="站稳了。",failure="摔坐在地。")
        dispatch(self.t,qid,lambda _:say("请投体操。",check))
        v=self.t.view(self.a)
        ticket=v["ticket"]["id"]
        self.assertTrue(v["ticket"]["roll_now"])
        self.assertFalse(self.draws)
        # Someone at the same table can speak while this popup is visible.
        self.submit("我在旁边看。",self.b)
        args=(self.a,"auto-01",v["rev"],ticket)
        first=self.t.roll_check(*args)
        self.assertEqual(self.draws,[20,20])
        self.assertEqual(first["receipt"]["dice"]["total"],13)
        self.assertFalse(first["view"]["ticket"])
        request=first["receipt"]["request"]
        self.assertTrue(self.t.roll_check(*args)["receipt"]["replayed"])
        self.assertRaises(RuleError,self.t.roll_check,self.a,"auto-02",first["view"]["rev"],ticket)
        self.assertRaises(RuleError,self.t.declare,self.a,"auto-01","投")
        self.assertNotIn("体操检定",dumps(self.t.view(self.b)))
        self.assertNotIn("摔坐在地",dumps(self.t.view(self.b)))
        # Only the outcome is queued, even after a host restart.
        table=Table(self.t.path,self.t.dice)
        received=[]
        def dm(data):
            received.append(data)
            self.assertEqual(data["actions"],{})
            req=data["request"]
            self.assertEqual(req["channel"],"outcome")
            self.assertEqual(req["check"],dict(label="体操检定",attempt=text,dc=14,
                             dice=first["receipt"]["dice"],choice="roll",ticket=ticket,requested_by=qid))
            self.assertNotIn("摔坐在地",dumps(req["facts"]))
            self.assertNotIn("站稳了",dumps(data))
            return say("你没站稳，一屁股坐在了地上。")
        self.assertRaises(RuleError,dispatch,table,request,lambda _:use("roll",expr="1d20"))
        dispatch(table,request,dm)
        self.assertEqual(len(received),1)
        self.assertEqual(table.dialogue(self.a)[-1]["speaker"],"dm")
        self.assertNotIn("没站稳",dumps(table.dialogue(self.b)))
        self.assertEqual(table.view(self.a)["waiting"],0)
        self.assertTrue(table.roll_check(*args)["receipt"]["replayed"])
        self.assertEqual(self.draws,[20,20])

    def test_check_confirmation_rejects_stale_or_other_kinds_without_logging(self):
        self.t.direct([dict(op="offer",to="p1",label="开柜",ops=[])])
        v=self.t.view(self.a)
        self.assertNotIn("roll_now",v["ticket"])
        self.assertRaises(RuleError,self.t.roll_check,self.a,"bad-01",v["rev"],v["ticket"]["id"])
        self.t.direct([dict(op="dismiss",to="p1",ticket=v["ticket"]["id"])])
        self.t.direct([dict(op="check",to="p1",label="翻找",expr="1d20",dc=10,
                            target="wardrobe",expect={"open":True})])
        v=self.t.view(self.a)
        args=(v["rev"],v["ticket"]["id"])
        before=self.t.state()
        self.assertRaises(RuleError,self.t.roll_check,self.b,"bad-02",*args)
        self.assertRaises(RuleError,self.t.roll_check,self.a,"bad-03",v["rev"]-1,args[1])
        self.assertRaises(RuleError,self.t.roll_check,self.a,"bad-04",v["rev"],"different")
        self.assertEqual(before,self.t.state())
        self.assertFalse(self.draws)
        # A legacy 'expect' condition cannot prevent a valid roll.
        self.t.roll_check(self.a,"valid-05",*args)
        self.assertEqual(self.draws,[20])

    def test_change_of_hands_and_manual_reply(self):
        r=self.submit("把老祖宗交给琥珀。")
        result=host_call(self.t,"resolve",dict(id=r,cmd=dict(verb="give",target="elder",to="p2"),uid="once-001"))
        self.assertEqual(result["request"],r)
        self.assertTrue(self.t.resolve(r,dict(verb="give",target="elder",to="p2"),uid="once-001")["replayed"])
        self.t.direct(reply=dict(id=r,text="琥珀接过了画像。"))
        cards,md=self.files()
        self.assertNotIn("elder",dumps(cards["p1"]["bag"]))
        self.assertIn("elder",dumps(cards["p2"]["bag"]))
        self.assertIn("琥珀接过了画像。",md)
        q=self.submit("我把药水喝了。")
        self.t.direct([dict(op="stat",id="p1",set=dict(hp=8,slots=1))],reply=dict(id=q,text="伤口愈合了些。"))
        cards,md=self.files()
        self.assertEqual((cards["p1"]["hp"],cards["p1"]["slots"]),(8,1))
        self.assertIn("伤口愈合了些。",md)

    def test_invalid_action_is_explained_by_dm_not_run(self):
        r=self.submit("我打开这面镜子。")
        before=self.t.state()["things"]
        # The DM decides a mirror cannot be opened and commits only speech.
        self.t.direct(reply=dict(id=r,text="木框里没看到能打开的柜门。"))
        self.assertEqual(self.t.state()["things"],before)
        self.assertIn("木框里",self.t.dialogue(self.a)[-1]["text"])
        self.assertFalse(self.draws)

    def test_replay_and_failed_dm(self):
        q=self.submit("把钟倒过来。")
        self.assertTrue(self.t.declare(self.a,"test-1","把钟倒过来。")["receipt"]["replayed"])
        self.assertRaises(RuleError,self.t.declare,self.a,"test-1","另一条发言")
        self.assertRaises(RuleError,self.t.declare,self.a,"test-2"," ")
        self.assertRaises(RuleError,dispatch,self.t,q,lambda _:say("好了",{"op":"stat","id":"p1","set":{"hp":1}}))
        self.t.handoff(q)
        self.assertTrue(self.t.view(self.a)["handoff"])
        self.assertFalse(self.t.view(self.b)["handoff"])
        self.assertEqual(len(self.t.dialogue(self.a)),2)
        self.assertEqual(self.t.view(self.a)["me"]["hp"],10)
        self.t.direct(reply=dict(id=q,text="你想怎么固定它？"))
        self.assertFalse(self.t.view(self.a)["handoff"])

    def test_sync_retry_and_rollback(self):
        self.submit("我留下一封信。")
        before=self.files()
        self.assertRaises(RuleError,self.t.direct,[dict(op="remove",id="mirror"),dict(op="remove",id="p1")])
        self.assertEqual(before,self.files())
        with patch("server.store.publish",side_effect=OSError("模拟写入中断")):
            self.submit("我拿起信封。")
        host_call(self.t,"sync",{})
        self.assertIn("我拿起信封。",self.files()[1])
        self.assertEqual(self.t.dialogue(self.a,after=0,limit=2)[1]["text"],"我留下一封信。")
        after=self.t.dialogue(self.a)[-2]["n"]
        self.assertEqual(self.t.dialogue(self.a,after=after)[0]["text"],"我拿起信封。")

    def test_two_speakers_do_not_invalidate_each_other(self):
        first=self.submit("我要开衣柜。")
        before=self.t.state()["rev"]
        second=self.submit("我先在旁边看着。",self.b)
        self.assertRaises(RuleError,self.t.resolve,first,dict(verb="open",target="wardrobe"),rev=before)
        self.t.resolve(first,dict(verb="open",target="wardrobe"),rev=before,allow_speech=True)
        self.assertTrue(self.t.state()["things"]["wardrobe"]["open"])
        # A genuinely stale world can never be approved as just another message.
        self.assertRaises(RuleError,self.t.resolve,second,dict(verb="close",target="wardrobe"),
                          rev=before,allow_speech=True)
        self.assertEqual([r["name"] for r in self.t.dialogue(self.a) if r["speaker"]=="player"],["岚舟"])

    def test_one_followup_even_with_old_module_check(self):
        q=self.submit("我趴下听听。")
        self.t.direct([dict(op="check",to="p1",expr="1d20+1",dc=10,followup=True,label="辨认脚步")],
                      reply=dict(id=q,text="请投察觉。",to="p1"))
        q=self.submit("投")
        self.t.resolve(q,dict(verb="answer",ticket=self.t.view(self.a)["ticket"]["id"],choice="roll"))
        open_requests=host_call(self.t,"inbox",{})
        self.assertEqual([r["id"] for r in open_requests],[q])
        self.assertNotIn("成功",dumps(open_requests[0]["facts"]))
        self.assertEqual(open_requests[0]["check"]["dice"]["total"],12)
        self.t.direct(reply=dict(id=q,text="你听见了细微的脚步。"))
        self.assertEqual(self.draws,[20])
        self.assertFalse(self.t.view(self.a)["waiting"])
        self.assertNotIn("辨认脚步",self.files()[1])

    def test_declared_target_turn_and_roll_cannot_be_substituted(self):
        r=self.submit("我试试能不能推开门。")
        for response in (use("open",target="bedroom_attic"),use("chat",channel="team"),
                         use("consult",intent=dict(verb="open",target="wardrobe")),
                         use("answer",choice="roll",ticket="guessed")):
            self.assertRaises(RuleError,dispatch,self.t,r,lambda _:response)
        self.assertFalse(self.draws)
        self.assertEqual(self.t.view(self.a)["waiting"],1)
        self.assertEqual(self.t.state()["inbox"][-1]["channel"],"declare")

    def test_separate_rooms_and_visible_transcript(self):
        position=self.t.view(self.b)["me"]["at"]
        self.t.direct([dict(op="relocate",room="foyer",id="p2",at=[1,1])])
        q=self.submit("我说给在场的人听。")
        self.t.direct([dict(op="relocate",room="bedroom",id="p2",at=position)])
        self.t.direct(reply={"id":q,"text":"原来的听众都听见了。"})
        self.assertNotIn("在场的人",dumps(self.t.dialogue(self.b)))
        self.assertNotIn("原来的听众",dumps(self.t.dialogue(self.b)))
        self.assertIn("原来的听众",dumps(self.t.dialogue(self.a)))

    def test_only_one_declaration_editor_in_production_client(self):
        code="\n".join(f.read_text() for folder in ("ui","scripts","world") for f in (ROOT/"client"/folder).glob("*.gd"))
        notes=(ROOT/"client/ui/journal_actions.gd").read_text()
        self.assertEqual(code.replace(notes,"").count("TextEdit.new()"),1)
        self.assertEqual(notes.count("TextEdit.new()"),1)
        self.assertNotIn(".declare(",notes)
        self.assertNotIn('"/declare"',notes)
        self.assertNotIn("LineEdit.new()",code)
        self.assertEqual(code.count("client.declare("),1)
        self.assertNotIn('"/act"',code)
        for old in ("问主持","私询 DM","行动直接结算","行动先裁定","就此询问","队聊","当众说","团桌地址栏"):
            self.assertNotIn(old,code)
