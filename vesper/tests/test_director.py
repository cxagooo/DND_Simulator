import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from tools.replay.bridge import dispatch, invoke, context
from tools.replay.game import Game
from server.primitives import Dice, RuleError
from server.store import DEFAULT, ROOT, dumps
from tools.replay.table import Table
from server.world import load_module
from server.tools import compose, rpc, host_call
from server.director import validate_world

class HostTools(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.temp=Path(tmp.name)
        self.t=Table(self.temp/"table.db")
        self.t.create(load_module(DEFAULT,"bedroom"))
        self.p=self.t.invite()
        self.q=self.t.invite()
        self.t.join(self.p)
        self.t.join(self.q,role=1)

    def test_review(self):
        intent={"verb":"open","target":"wardrobe"}
        cmd=dict(verb="consult",intent=intent,label="打开")
        reply=self.t.act(self.p,"offer-1",cmd)
        self.assertFalse(self.t.state()["things"]["wardrobe"].get("open",False))
        self.assertEqual(self.t.state()["clock"],957)
        self.assertRaises(RuleError,self.t.act,self.p,"another",dict(verb="move",at=[6,1]))
        ticket=reply["view"]["ticket"]["id"]
        self.t.act(self.p,"cancel1",dict(verb="cancel",ticket=ticket))
        req=reply["receipt"]["request"]
        self.assertRaises(RuleError,self.t.direct,[],reply=dict(id=req,text="晚到的回复",approve=True))
        reply=self.t.act(self.p,"offer-2",cmd)
        host_call(self.t,"reply",dict(id=reply["receipt"]["request"],text="铰链响了一下。",approve=True))
        self.assertTrue(self.t.state()["things"]["wardrobe"]["open"])
        self.assertFalse(self.t.view(self.p)["ticket"])
        self.assertNotIn("铰链响了一下",dumps(self.t.view(self.q)))

    def test_held_portrait_and_carried_check(self):
        def elder(token):
            return next(e for e in self.t.view(token)["bag"] if e["id"]=="elder")
        self.t.direct([dict(op="spawn",entity=dict(id="visitor",name="旅人",kind="npc",
                     model="villager",room="bedroom",at=[5,2]))])
        self.assertNotIn("show",elder(self.p)["extra"])
        cmd=dict(verb="custom",target="elder",key="show",confirm=True)
        self.assertRaises(RuleError,self.t.act,self.p,"show-early",cmd)
        self.t.act(self.p,"equip-elder",dict(verb="equip",target="elder"))
        self.assertIn("show",elder(self.p)["extra"])
        self.t.act(self.p,"show-now",cmd)
        self.assertIn("画布在半空展开",dumps(self.t.view(self.q)))
        self.assertIn("领口",dumps(self.t.state()["memory"]["visitor"]))
        self.t.direct([dict(op="bind",id="elder",key="listen",command=dict(label="侧耳倾听",scope="carried",
            ops=[dict(op="check",to="$actor",label="听画布里面的声音",expr="1d20+5",dc=12)]))])
        act=dict(verb="custom",target="elder",key="listen")
        self.t.act(self.p,"ear-ask",act)
        ticket=self.t.view(self.p)["ticket"]["id"]
        self.t.direct([dict(op="give",id="elder",to="p2")])
        self.assertRaises(RuleError,self.t.act,self.p,"late-roll",dict(verb="answer",ticket=ticket,choice="roll"))
        self.t.act(self.p,"stop-ear",dict(verb="cancel",ticket=ticket))
        self.assertRaises(RuleError,self.t.act,self.p,"early-owner",act)
        self.assertNotIn("show",elder(self.q)["extra"])
        self.assertIn("listen",elder(self.q)["extra"])
        self.t.act(self.q,"new-owner",act)
        self.t.act(self.q,"answer-new",dict(verb="answer",ticket=self.t.view(self.q)["ticket"]["id"],choice="roll"))
        self.assertNotIn("听画布里面的声音",dumps(self.t.view(self.p)["events"][-1]))

    def test_potion_to_unconscious_ally(self):
        self.t.direct([dict(op="grant",to="p1",entity=dict(id="vial",name="救急药",model="bottle",use="potion")),
                       dict(op="effect",id="p2",key="damage",value=12)])
        self.assertFalse(self.t.view(self.q)["me"]["hp"])
        self.assertTrue(any(e.get("aid_ally") for e in self.t.view(self.p)["bag"]))
        self.t.act(self.p,"heal-ally",dict(verb="use",target="vial",to="p2"))
        self.assertGreater(self.t.view(self.q)["me"]["hp"],0)
        self.assertFalse(any(e["id"]=="vial" for e in self.t.view(self.p)["bag"]))

    def test_frame_only_reads_seat(self):
        from unittest.mock import patch
        from server.render import settings
        old=self.t.state()
        view=self.t.view(self.p)
        self.assertEqual(settings(view,dict(mode="inspect",target="mirror"))["target"],"mirror")
        self.assertNotIn("detail",next(e for e in view["here"] if e["id"]=="mirror"))
        self.assertRaises(RuleError,host_call,self.t,"frame",dict(player="p1",mode="inspect",target="bedroom_attic"))
        self.assertRaises(RuleError,host_call,self.t,"frame",dict(player="p1",target="bedroom_attic"))
        self.assertRaises(RuleError,host_call,self.t,"frame",dict(player="p1",yaw=529))
        self.assertEqual(settings(self.t.view(self.p),dict(mode="inspect",target="elder"))["target"],"elder")
        def capture(view,params):
            self.assertNotIn("bedroom_attic",dumps(view))
            self.assertTrue(any(e["id"]=="sample" for e in view["here"]))
            return b"PNG"
        with patch("server.render.render",side_effect=capture):
            call=dict(method="tools/call",id=9,params=dict(name="vesper_frame",arguments=dict(player="p1",
                 ops=[dict(op="spawn",entity=dict(id="sample",name="红茶",at=[3,3],model="bottle"))])))
            content=rpc(self.t,call)["result"]["content"]
        self.assertEqual(content[-1],dict(type="image",mimeType="image/png",data="UE5H"))
        self.assertEqual(old,self.t.state())

    def test_outcome_across_host_process(self):
        self.t.narrate=True
        r=self.t.act(self.p,"ask-review",dict(verb="consult",intent={"verb":"open","target":"wardrobe"}))
        self.assertEqual(len(self.t.state()["inbox"]),1)
        host=Table(self.t.path)
        result=host.direct([],reply=dict(id=r["receipt"]["request"],approve=True),uid="approved")
        q=host.state()["inbox"][-1]
        self.assertEqual(q["channel"],"outcome")
        self.assertEqual(q["id"],result["request"])
        self.assertIn("打开了木衣柜",q["text"])
        self.assertNotIn("暗骰",q["text"])
        dispatch(host,q["id"],lambda _:dict(reply="门轴轻响。",ops_json="[]"))
        self.assertFalse(self.t.view(self.p)["waiting"])
        self.assertNotIn("门轴轻响",dumps(self.t.view(self.q)))
        self.assertEqual(len(host.state()["inbox"]),2)

    def test_natural_language_suggestions(self):
        data=dict(verb="chat",text="我想打开衣柜。")
        r=self.t.act(self.p,"chat-open",data)
        req=r["receipt"]["request"]
        for bad in ({"verb":"remove","id":"wardrobe"},{"verb":"attack","target":"shade"},{"verb":"give","target":"p2_g0","to":"p1"}):
            value={"reply":"操作建议","ops_json":dumps([dict(op="suggest",command=bad)])}
            self.assertRaises(RuleError,dispatch,self.t,req,lambda _:value)
        def suggest(_):
            return dict(reply="可以。",ops_json=dumps([dict(op="suggest",command=dict(verb="open",target="wardrobe",actor="p2",ops=[{"op":"remove","id":"p1"}]))]))
        dispatch(self.t,req,suggest)
        ticket=self.t.view(self.p)["ticket"]
        self.assertNotIn("command",ticket)
        self.assertIn("木衣柜",ticket["label"])
        self.assertFalse(self.t.state()["things"]["wardrobe"].get("open"))
        self.t.act(self.q,"team-45",dict(verb="chat",channel="team",text="我也看看。"))
        self.t.act(self.p,"accept-1",dict(verb="answer",choice="yes",ticket=ticket["id"]))
        self.assertTrue(self.t.state()["things"]["wardrobe"]["open"])
        self.t.direct([dict(op="suggest",to="p1",command=dict(verb="close",target="wardrobe"))])
        ticket=self.t.view(self.p)["ticket"]
        self.t.act(self.q,"close123",dict(verb="close",target="wardrobe"))
        self.assertRaises(RuleError,self.t.act,self.p,"accept-2",dict(verb="answer",choice="yes",ticket=ticket["id"]))
        self.t.act(self.p,"decline2",dict(verb="cancel",ticket=ticket["id"]))
        self.assertFalse(self.t.view(self.p)["ticket"])

    def test_cli_adapter_boundary(self):
        exe=self.temp/"codex-stand-in"
        exe.write_text('''#!/usr/bin/env python3
import json, pathlib, sys
a=sys.argv
assert "--no-subagents" in a and "--ephemeral" in a and "read-only" in a
assert "--disable" in a and "shell_tool" in a
assert "玩家的数据" not in " ".join(a)
assert json.loads(pathlib.Path(a[a.index("--output-schema")+1]).read_text())["additionalProperties"]==False
value=sys.stdin.read()
assert "玩家的数据" in value and "不应送出" not in value
pathlib.Path(a[a.index("--output-last-message")+1]).write_text(json.dumps(dict(reply="可以。",ops_json='[{"op":"allow"}]')))
''')
        exe.chmod(0o700)
        self.t.act(self.q,"team-msg",dict(verb="chat",channel="team",text="不应送出"))
        r=self.t.act(self.p,"open999",dict(verb="consult",label="玩家的数据",intent={"verb":"open","target":"wardrobe"}))
        dispatch(self.t,r["receipt"]["request"],lambda data:invoke(data,str(exe),timeout=5))
        self.assertTrue(self.t.state()["things"]["wardrobe"]["open"])
        self.assertFalse(self.t.view(self.p)["waiting"])

    def test_agent_proposal_limits(self):
        r=self.t.act(self.p,"draw001",dict(verb="chat",text="摆一朵纸花。"))
        offer={"op":"offer","label":"在地上放个小道具","ops":[{"op":"spawn","entity":{
            "id":"flower","name":"纸花","model":"scroll","at":[4,4],"desc":"一朵纸花。",
            "on":{"inspect":[{"op":"remove","id":"wardrobe"}]},"kind":"foe","hp":999,"block":True}}]}
        dispatch(self.t,r["receipt"]["request"],lambda _:dict(reply="确认放下吗？",ops_json=dumps([offer])))
        self.assertNotIn("flower",self.t.state()["things"])
        self.t.act(self.p,"confirm1",dict(verb="answer",ticket=self.t.view(self.p)["ticket"]["id"],choice="yes"))
        prop=self.t.state()["things"]["flower"]
        self.assertNotIn("on",prop)
        self.assertFalse(prop["block"])
        self.assertEqual(prop["kind"],"prop")
        self.assertFalse(self.t.view(self.p)["ticket"])

    def test_observers(self):
        self.t.direct([dict(op="relocate",room="bedroom",id="p2",at=[1,1]),
                       dict(op="perceive",id="bedroom_nursery",range=15,text="脚步声。")])
        self.assertIn("脚步声",dumps(self.t.view(self.p)))
        self.assertNotIn("脚步声",dumps(self.t.view(self.q)))
        self.t.direct([dict(op="camera",to="p2",at=[3,2],zoom=2.4,grid=True)])
        self.assertNotIn('"camera"',dumps(self.t.view(self.p)))
        self.assertTrue(self.t.view(self.q)["events"][-1]["camera"]["grid"])

    def test_prompt_no_secrets(self):
        v=self.t.act(self.p,"ask004",dict(verb="chat",target="elder",text="我手里的画有苹果的痕迹吗？"))
        g=Game(self.t.state())
        q=g.s["inbox"][0]
        self.assertEqual(q["target"],"elder")
        data=dumps(context(g,q))
        self.assertNotIn("虹膜",data)
        self.assertNotIn("drain",data)
        self.assertNotIn("试着",data)
        self.assertIn("苹果汁",data)
        self.assertRaises(RuleError,self.t.act,self.p,"enemy-9",dict(verb="chat",target="shade",text="提前知道敌人？"))

    def test_public_dialogue_and_earshot(self):
        self.t.direct([dict(op="spawn",entity=dict(id="maid",name="女管家",kind="npc",room="bedroom",at=[4,3],model="villager")),
                       dict(op="annotate",id="mirror",to="p1",label="调查",text="不能广播的个人线索。")])
        self.t.act(self.p,"quiet11",dict(verb="chat",channel="dm",text="低声询问"))
        self.t.act(self.p,"speak11",dict(verb="chat",channel="say",text="我来过这里。"))
        g=Game(self.t.state())
        seen=g.s["memory"]["maid"]
        self.assertEqual(len(seen),1)
        self.assertIn("未经核实",seen[0])
        public=dumps(context(g,g.s["inbox"][-1]))
        self.assertNotIn("个人线索",public)
        self.assertNotIn("苹果汁",public)
        self.assertNotIn("低声询问",public)
        self.assertIn("我来过这里",public)
        self.assertIn("个人线索",dumps(context(g,g.s["inbox"][0])))

    def test_live_prop_and_module(self):
        ops=json.loads((ROOT/"examples"/"clock.json").read_text())
        new=self.temp/"new.json"
        result=compose(DEFAULT,[ops],new)
        self.assertEqual(result["entities"],len(load_module(DEFAULT)["things"])+1)
        self.assertRaises(RuleError,compose,DEFAULT,[ops],new)
        from server.game import Game as Board
        g=Board(load_module(new,"foyer"),Dice(lambda _:20))
        g.add_player()
        self.assertNotIn("close_parts",dumps(g.view("p1")))
        g.act("p1",{"verb":"custom","target":"clockwork","key":"wind"})
        self.assertIn("摆锤",g.answer["reference"]["suggestion"])
        self.assertFalse(g.s["memory"])
        g.act("p1",{"verb":"inspect","target":"clockwork"})
        self.assertNotIn("close_parts",dumps(g.view("p1")))
        clue=g.answer["reference"]["clues"][0]
        g.apply_ops([dict(op="annotate",id="clockwork",to="p1",text=clue["text"],close_parts=clue["close_parts"])])
        self.assertIn("close_parts",dumps(g.view("p1")))
        validate_world(g.s)
        self.t.direct(ops)
        before=self.t.state()
        invalid=[{"shape":"picture","at":[0,1,0],"size":[1,1,.2],"image":"../other"}]
        self.assertRaises(RuleError,self.t.direct,[{"op":"edit","id":"clockwork","set":{"parts":invalid}}])
        self.assertEqual(self.t.state(),before)

    def test_guard_handoff(self):
        self.t.direct([dict(op="offer",to="p1",label="放下画",ops=[dict(op="detach",id="elder",room="bedroom",at=[4,2])])])
        ticket=self.t.view(self.p)["ticket"]
        self.t.direct([dict(op="give",id="elder",to="p2")])
        self.assertRaises(RuleError,self.t.act,self.p,"wrong001",dict(verb="answer",ticket=ticket["id"],choice="yes"))
        self.assertEqual("p2",self.t.state()["things"]["elder"]["owner"])
        self.assertTrue(self.t.view(self.p)["ticket"])

    def test_mcp_stdio(self):
        messages=[dict(jsonrpc="2.0",id=1,method="initialize",params=dict(protocolVersion="2025-06-18")),
                  dict(jsonrpc="2.0",method="notifications/initialized"),
                  dict(jsonrpc="2.0",id=2,method="tools/list")]
        proc=subprocess.run([str(ROOT/"dm"),"mcp"],input="\n".join(map(dumps,messages))+"\n",capture_output=True,text=True,check=True)
        hello,tools=map(json.loads,proc.stdout.splitlines())
        self.assertEqual(hello["result"]["serverInfo"]["name"],"vesper")
        self.assertIn("vesper_apply",[x["name"] for x in tools["result"]["tools"]])
