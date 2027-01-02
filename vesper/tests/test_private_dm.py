"""Exercise DM-directed tools on a disposable Black Road table without any player request."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from server.agent import AgentWorker, PrivateTurn
from server.primitives import Dice,RuleError
from server.store import Table,dumps
from server.world import load_module
from tools.black_road import MODULE


class PrivateDM(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.rolls=[]
        self.t=Table(Path(tmp.name)/"table.sqlite",Dice(lambda n:self.rolls.append(n) or min(n,7)))
        self.t.create(load_module(MODULE,"ridge"),module=json.loads(MODULE.read_text()))
        self.seats=[self.t.invite() for _ in range(3)]
        for role,token in enumerate(self.seats):
            self.t.join(token,role=role)
        with patch("server.agent_context.BOOKS",{}):
            self.w=AgentWorker(self.t,co_dm=True)
        self.w.review.set_auto_approve(True)
        self.turn=PrivateTurn(self.w,dict(uid="private000",text="幕后安排，不给玩家看。"))

    def test_night_encounter_from_spawn_to_next_actor(self):
        turn=self.turn
        initial=json.loads(self.w.library.backstage(self.t.state(),turn.text))
        self.assertEqual(initial["resources"]["rooms"]["ridge"]["size"],[16,20])
        self.assertIn("azam",initial["resources"]["cast"])
        self.w.library.context.accept()
        order=["scout_a","scout_b","p1","p2","p3"]
        spawn=[dict(op="spawn",entity=dict(id=key,kind="foe",name="夜巡兵",model="guard",
                  hp=16,maximum=16,ac=14,room="ridge",at=[x,13],hidden=True)) for key,x in zip(order,[7,9])]
        setup=dict(step="arrival",ops=[dict(op="clock",seconds=60),*spawn,
            *[dict(op="display",id=key,to=["p3"],visible=True) for key in order[:2]],
            dict(op="track",room="ridge",order=order,active="scout_a",round=1,to=["p3"])])
        result=turn("vesper_adjudicate",setup)
        views=result["seat_views"]
        self.assertEqual(views["p3"]["active"],"scout_a")
        self.assertIn("scout_a",views["p3"]["visible_cast"])
        self.assertNotIn("scout_a",views["p1"]["visible_cast"])
        self.assertEqual(views["p1"]["round"],0)
        self.assertTrue(turn("vesper_adjudicate",setup)["replayed"])
        with self.assertRaises(RuleError):
            turn("vesper_adjudicate",dict(step="arrival",ops=[dict(op="clock",seconds=99)]))
        self.assertEqual(self.t.state()["clock"],initial["resources"]["clock"]+60)
        hit=dict(step="strike",steps=[dict(verb="move",actor="scout_a",at=[8,17]),
                                     dict(verb="attack",actor="scout_a",target="p3",expr="1d20+20")])
        result=turn("vesper_resolve",hit)
        self.assertEqual(result["events"][-1]["dice"]["total"],27)
        self.assertTrue(turn("vesper_resolve",hit)["replayed"])
        self.assertEqual(self.t.state()["things"]["scout_a"]["at"],[8,17])
        roll=dict(ops=[dict(op="roll",key="strike",expr="1d8+2")])
        self.assertEqual(turn("vesper_adjudicate",roll)["dm_rolls"]["strike"]["dice"]["total"],9)
        self.assertTrue(turn("vesper_adjudicate",roll)["replayed"])
        self.assertEqual(self.rolls,[20,8])
        hp=self.t.state()["things"]["p3"]["hp"]
        loss=dict(op="damage",id="p3",by="scout_a",roll_key="strike")
        self.assertTrue(turn("vesper_simulate",dict(ops=[loss]))["preview"])
        self.assertEqual(self.t.state()["things"]["p3"]["hp"],hp)
        prompt="晨星锤砸向你，现在要使用反应吗？"
        turn("vesper_reply",dict(audience="p3",text=prompt,ops=[loss]))
        self.assertEqual(self.t.state()["things"]["p3"]["hp"],hp-9)
        self.assertEqual(self.t.dialogue(self.seats[2])[-1]["text"],prompt)
        self.assertNotIn(prompt,dumps(self.t.view(self.seats[0])))
        result=turn("vesper_reply",dict(audience="team",text="哨声响起，第二名巡逻兵冲上来。",
            ops=[*[dict(op="display",id=key,to="team",visible=True) for key in order[:2]],
                 dict(op="track",room="ridge",active="scout_b",to="team")]))
        self.assertEqual(result["delivered_to"],["p1","p2","p3"])
        for token in self.seats:
            view=self.t.view(token)
            self.assertEqual((view["round"],view["active"]),(1,"scout_b"))
            self.assertEqual(view["waiting"],0)
            self.assertNotIn(turn.text,dumps(view))
            self.assertEqual(result["seat_views"][view["me"]["id"]]["order"],order)
        self.assertEqual(self.t.state()["inbox"],[])
        follow=json.loads(self.w.library.backstage(self.t.state(),"继续"))
        self.assertIn("scout_b",follow["changes"]["cast"]["set"])
        self.assertEqual(follow["resources"]["seat_views"]["p1"]["active"],"scout_b")

    def test_npc_and_story_staged_atomic_and_addressed(self):
        turn=self.turn
        before=self.t.state()
        turn("vesper_resolve",dict(cmd=dict(actor="azam",verb="move",at=[6,17])))
        staged=dict(text="",ops=[dict(op="clock",seconds=120),dict(op="flag",key="evening",value=True),
            dict(op="memory",id="azam",text="他邀请了三人。")],
            pages=[dict(id="gm",key="线索",text="下一站是旅店。")])
        self.assertTrue(turn("vesper_reply",staged)["prepared"])
        self.assertEqual(self.t.state()["clock"],before["clock"])
        line="阿扎姆抬手招呼：「该上路了。」"
        turn("vesper_reply",dict(text=line,audience="team"))
        state=self.t.state()
        self.assertEqual(state["clock"],before["clock"]+120)
        self.assertEqual(state["things"]["azam"]["at"],[6,17])
        self.assertTrue(state["flags"]["evening"])
        self.assertEqual(state["memory"]["azam"][-1],"他邀请了三人。")
        self.assertEqual(state["pages"]["gm"]["线索"],"下一站是旅店。")
        for token in self.seats:
            self.assertEqual(self.t.dialogue(token)[-1]["text"],line)
            self.assertNotIn("下一站是旅店",dumps(self.t.view(token)))
        direct=dict(text="再走两步。",audience="p1,p2")
        turn("vesper_reply",direct)
        self.assertTrue(turn("vesper_reply",direct)["replayed"])
        self.assertEqual(turn.sent,dict(p1=2,p2=2,p3=1))
        self.assertEqual(self.t.dialogue(self.seats[-1])[-1]["text"],line)

    def test_invalid_private_scope_never_inherits_a_player_ticket_or_identity(self):
        self.t.direct([dict(op="check",to="p1",label="我来掷",expr="1d20")])
        before=self.t.state()
        turn=PrivateTurn(self.w,dict(uid="private001",text="检查"))
        for scope in ("","self","scene","gm","p9"):
            with self.assertRaises(RuleError):
                turn("vesper_reply",dict(text="不应发出",audience=scope))
        turn("vesper_reply",dict(text="",audience="p1",ops=[dict(op="clock",seconds=20)]))
        with self.assertRaises(RuleError):
            turn("vesper_reply",dict(text="不能扩大收信范围",audience="team"))
        for cmd in (dict(verb="move",at=[5,5]),dict(verb="cancel",actor="p1"),
                    dict(verb="answer",actor="p1",choice="roll")):
            with self.assertRaises(RuleError):
                turn("vesper_resolve",dict(cmd=cmd))
        for op in (dict(op="share",to="team"),dict(op="play",actor="p1",command={}),
                   dict(op="damage",id="p1",roll_key="strike")):
            with self.assertRaises(RuleError):
                turn("vesper_adjudicate",dict(ops=[op]))
        self.assertEqual(before,self.t.state())
        self.assertEqual(self.rolls,[])
