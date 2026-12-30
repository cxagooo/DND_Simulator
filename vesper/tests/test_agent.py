"""Persistent DM, request boundaries, private journals and delegated engine effects."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest

from server.agent import AgentWorker,claim,safe_ops,trace
from server.agent_context import Library,history
from server.agent_rpc import AgentError,MissingThread
from server.appearance import validate_tracks
from server.primitives import RuleError,Dice
from server.store import ROOT,DEFAULT,Table,dumps
from server.tools import host_call
from server.world import load_module
from tools.agent_live import scene

WOLF=json.loads((ROOT/"examples/wolf.json").read_text(encoding="utf-8"))


class Actors:
    def __init__(self):
        self.turns=[]
        self.opened=[]
        self.prompts=[]
        self.closed=0
        self.missing=False

    def factory(self,*args):
        fixture=self
        class Client:
            def open(self,instructions,tools,tid=None,*,temporary=False,base_instructions=None):
                if not tools and temporary:
                    self.route=True
                    return "router"
                fixture.opened.append((instructions,[t["name"] for t in tools],tid,temporary))
                if tid and fixture.missing:
                    fixture.missing=False
                    raise MissingThread("missing_thread")
                return tid or "thread-"+str(len(fixture.opened))
            def turn(self,text,callback,**opts):
                if getattr(self,"route",False):
                    return json.dumps(dict(route="dm",target="",at=[],reason="需要主主持"))
                fixture.prompts.append(text)
                fn=fixture.turns.pop(0)
                fn(callback)
            def close(self):
                if not getattr(self,"route",False):
                    fixture.closed+=1
        return Client()


def finish(text,**fields):
    return lambda call:call("vesper_reply",dict(text=text,**fields))


class TableTest(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir=Path(tmp.name)
        self.rolls=[]
        self.t=Table(self.dir/"table.sqlite",Dice(lambda n:self.rolls.append(n) or 9))
        mod=scene()
        from server.world import blank
        self.t.create(blank(mod),module=mod)
        self.p1=self.t.invite()
        self.p2=self.t.invite()
        self.t.join(self.p1)
        self.t.join(self.p2,role=1)
        self.fixture=Actors()
        self.worker=self.new()
        self.n=0

    def new(self,**kwargs):
        w=AgentWorker(self.t,factory=self.fixture.factory,**kwargs)
        self.addCleanup(w.close)
        return w

    def speak(self,text,fn=None,*,worker=None,seat=None):
        self.n+=1
        if fn:
            self.fixture.turns.append(fn)
        self.t.declare(seat or self.p1,"speech"+str(self.n),text)
        return self.process(worker)

    def process(self,worker=None):
        (worker or self.worker).process(self.t.state()["inbox"][-1])
        return self.t.state()["inbox"][-1]

    def test_effort_applies_to_next_declaration_on_same_thread(self):
        self.worker.dm_effort="high"
        levels=[]
        def observe(call):
            levels.append(self.worker.client.effort)
            self.worker.dm_effort="low"
            if len(levels)>1:
                finish("静悄悄的。")(call)
        self.fixture.turns.append(observe)
        self.speak("我听门外。",observe)
        self.speak("再听一次。",observe)
        self.assertEqual(levels,["high","high","low"])
        self.assertEqual(len(self.fixture.opened),1)
        self.assertEqual(self.t.setting("host")["effort"],"low")

    def test_context_skills_history_and_restart(self):
        self.t.direct([dict(op="journal",to="p1",text="黄昏前来取银冠。")])
        for i in range(8):
            self.t.direct([dict(op="journal",to="p1",text="旧团志第"+str(j)) for j in range(65)])
        self.assertNotIn("银冠",dumps(self.t.state()["events"]))
        def opening(call):
            found=call("vesper_read",dict(source="journal",query="银冠",player="p1"))
            self.assertEqual(found[0]["delivered_to"],["p1"])
            self.assertFalse(call("vesper_read",dict(source="journal",query="银冠",player="p2")))
            self.assertTrue("raven" in call("vesper_read",dict(source="module"))["text"])
            call("vesper_reply",dict(text="你记得这件事。",
                 pages=[dict(id="gm",key="执念",text="不希望他卖掉银冠。"),
                        dict(id="p1",key="家族",text="祖母是钟表匠。")],
                 ops=[dict(op="stat",id="p1",set=dict(slots=1))]))
        self.assertEqual(self.speak("我答应过什么？",opening)["state"],"answered")
        first=self.fixture.opened[0]
        self.assertIn("vesper_engine",first[1])
        self.assertIn("vesper-dm",first[0])
        self.assertIn("dnd-dm",first[0])
        self.assertIn("vesper-voice",first[0])
        self.assertIn("银鸦工坊",self.fixture.prompts[0])
        self.assertIn("祖母",dumps(self.t.view(self.p1)["me"]))
        for secret in ("不希望他","祖母","你记得这件事"):
            self.assertNotIn(secret,dumps(self.t.view(self.p2)))
        self.assertNotIn("不希望他",dumps(self.t.view(self.p1)))
        self.assertIn("不希望他",(self.dir/"dm-notes.md").read_text())
        self.assertIn("祖母",(self.dir/"character-p1.md").read_text())
        self.assertIn("你记得这件事",(self.dir/"journal.md").read_text())
        self.assertNotIn("不希望他",(self.dir/"journal.md").read_text())
        self.assertEqual(host_call(self.t,"character",{"player":"p1"})["slots"],1)
        self.assertIn("执念",host_call(self.t,"notes",{}))
        self.speak("我继续等。",finish("天色渐晚。"))
        self.assertEqual(len(self.fixture.opened),1)
        self.worker.close()
        resumed=self.new()
        self.speak("我往外看。",finish("门外还没有人。"),worker=resumed)
        self.assertEqual(self.fixture.opened[-1][2],"thread-1")
        self.assertIn("不希望他",self.fixture.prompts[-1])
        self.assertIn("天色渐晚",self.fixture.prompts[-1])
        self.assertNotIn("## module ·",self.fixture.prompts[-1])
        self.assertTrue(trace(self.t)["resumed"])
        self.assertNotIn("thread",trace(self.t))
        resumed.close()
        self.fixture.missing=True
        self.speak("我再等等。",finish("一只燕子飞过。"),worker=self.new())
        self.assertIsNone(self.fixture.opened[-1][2])
        self.assertIn("## module ·",self.fixture.prompts[-1])
        self.assertIn("祖母",self.fixture.prompts[-1])

    def test_changed_skills_and_guide_refresh_in_existing_thread(self):
        self.speak("问好",finish("早。"))
        self.worker.close()
        guide=self.dir/"house.md"
        guide.write_text("自定义方言与地名")
        source=self.dir/"book.txt"
        source.write_text("第七章 望楼")
        new=self.new(extra=[guide],book=source,voice="continuity")
        self.speak("这是什么地方",finish("望楼。"),worker=new)
        self.assertIn("自定义方言",self.fixture.opened[-1][0])
        self.assertIn("第七章",self.fixture.prompts[-1])
        self.assertEqual(self.fixture.opened[-1][2],"thread-1")
        self.assertIn("house",trace(self.t)["skills"])

    def test_oversized_notebooks_remain_searchable_without_flooding_later_turns(self):
        full="旧日笔记"*2500+"松木盒的钥匙在井台旁。"
        self.t.direct([dict(op="page",id=pid,key="旧承诺",text=full) for pid in ("gm","p1")])
        def check(call):
            self.assertNotIn(full,self.fixture.prompts[0])
            self.assertIn("旧承诺",self.fixture.prompts[0])
            for who in ("gm","p1"):
                self.assertIn("井台旁",call("vesper_read",dict(source="notes",player=who,query="松木盒"))["text"])
            self.assertIn("force_inside",call("vesper_read",dict(source="actions",query="force_inside"))["text"])
            call("vesper_reply",dict(text="在井台旁。"))
        self.assertEqual(self.speak("钥匙在哪？",check)["state"],"answered")
        self.assertEqual(self.t.view(self.p1)["me"]["notes"]["旧承诺"],full)

    def test_actual_check_and_retry_awaits_dm_consequences(self):
        def ask(call):
            call("vesper_reply",dict(text="先来一次灵巧检定。",ops=[
                 dict(op="check",to="p1",label="修理",expr="1d20+3",dc=12,
                      pass_ops=[dict(op="stat",id="p1",set=dict(slots=1))],success="修好了。",failure="没修好。")]))
        self.speak("修扣子",ask)
        v=self.t.view(self.p1)
        self.t.roll_check(self.p1,"rolled-once",v["rev"],v["ticket"]["id"])
        self.fixture.turns.append(lambda _:(_ for _ in ()).throw(AgentError("network")))
        q=self.process()
        self.assertIn("facts",q)
        self.assertEqual(q["handoff_reason"],"network")
        self.assertEqual(len(self.rolls),1)
        self.t.retry(self.p1,self.t.state()["rev"])
        def narrate(call):
            self.assertNotIn("passed",q["check"])
            self.assertEqual(self.t.view(self.p1)["me"]["slots"],2)
            call("vesper_reply",dict(text="扣子合上了。",ops=[dict(op="stat",id="p1",set=dict(slots=1))],pages=[dict(id="gm",key="修补",text="已完成")]))
        self.fixture.turns.append(narrate)
        self.assertEqual(self.process()["state"],"answered")
        self.assertEqual(len(self.rolls),1)
        self.assertEqual(self.t.state()["things"]["p1"]["slots"],1)
        self.assertNotIn("扣子合上了",dumps(self.t.view(self.p2)))

    def test_arbitrary_ruling_is_durable_on_network_failure(self):
        def commit(call):
            call("vesper_adjudicate",{"ops":[dict(op="roll",expr="1d20",to="p1"),
                                           dict(op="stat",id="p1",set=dict(slots=1))]})
            raise AgentError("timeout")
        q=self.speak("我来试试。",commit)
        self.assertTrue(q["facts"])
        self.assertEqual(len(self.rolls),1)
        self.assertTrue(self.t.view(self.p1)["interruption"]["narration"])
        self.t.retry(self.p1,self.t.state()["rev"])
        self.fixture.turns.append(finish("螺钉松了。"))
        self.assertEqual(self.process()["state"],"answered")
        self.assertEqual(len(self.rolls),1)
        self.assertEqual(self.t.view(self.p1)["me"]["slots"],1)

    def test_actual_dice_can_inspire_a_new_decoration_without_new_rules(self):
        def after_roll(call):
            call("vesper_resolve",dict(cmd=dict(verb="roll",expr="1d20")))
            result=call("vesper_engine",dict(target="raven",key="cold_glint",brief="在甲片上闪过一缕蓝光"))
            with self.assertRaises(RuleError):
                call("vesper_reply",dict(text="重复裁定",ops=[result["apply"],dict(op="roll",expr="1d20")]))
            self.assertNotIn("cold_glint",self.t.state().get("designs",{}))
            call("vesper_reply",dict(text="一缕蓝光闪过甲片。",ops=[result["apply"]]))
        before=self.t.view(self.p1)["me"]["slots"]
        q=self.speak("投一个 d20 看看甲片闪什么光。",after_roll)
        self.assertEqual(q["state"],"answered")
        self.assertIn("facts",q)
        self.assertEqual(self.t.state()["things"]["raven"]["layers"]["cold_glint"],"cold_glint")
        self.assertEqual(self.rolls,[20])
        self.assertEqual(self.t.view(self.p1)["me"]["slots"],before)
        self.assertFalse(history(self.t,query="重复裁定"))
        self.assertEqual(len(history(self.t,query="一缕蓝光闪过甲片")),1)

    def test_separate_engine_delivery_equip_take_off_reuse(self):
        tracks=WOLF[0]["tracks"]
        def designer(call):
            with self.assertRaises(RuleError):
                call("vesper_reply",dict(text="不应发布"))
            self.assertTrue(call("engine_validate",dict(tracks=tracks))["valid"])
            self.assertTrue(self.t.view(self.p1)["rendering"])
            self.assertNotIn("rendering",self.t.view(self.p2))
            call("engine_deliver",dict(description="银灰狼盔"))
        def dress(call):
            prep=dict(target="p1",key="silver",brief="一件银灰装束")
            first=call("vesper_engine",prep)
            self.assertFalse(first["reused"])
            self.assertTrue(call("vesper_engine",prep)["reused"])
            self.assertFalse(self.t.state().get("designs"))
            ops=[dict(op="fit",id="raven",to="p1",design=first["key"],ac=20,seconds=600)]
            self.assertTrue(call("vesper_simulate",dict(ops=ops))["preview"])
            self.assertEqual(self.t.view(self.p1)["me"]["ac"],18)
            self.assertEqual(call("vesper_adjudicate",dict(ops=ops))["card"]["ac"],20)
            call("vesper_reply",dict(text="甲带扣好了。"))
        self.fixture.turns.extend([dress,designer])
        self.assertEqual(self.speak("我的暗号是三月。试穿！")["state"],"answered")
        self.assertEqual(self.t.state()["designs"]["silver"],[])
        before=self.t.state()["world_rev"]
        self.assertTrue(self.worker.artwork.process())
        self.assertEqual(self.t.state()["world_rev"],before)
        self.assertTrue(self.fixture.opened[-1][3])
        self.assertNotIn("vesper_reply",self.fixture.opened[-1][1])
        self.assertNotIn("三月",self.fixture.prompts[-1])
        self.assertNotIn("silver_fitting",self.fixture.prompts[-1])
        self.assertEqual(self.t.state()["things"]["raven"]["owner"],"p1")
        self.assertEqual(self.t.state()["clock"],600)
        self.assertTrue(next(e for e in self.t.view(self.p2)["here"] if e["id"]=="p1")["visuals"])
        self.t.direct([dict(op="play",actor="p1",command=dict(verb="use",target="raven"))])
        self.assertEqual(self.t.view(self.p1)["me"]["ac"],18)
        self.assertNotIn("visuals",next(e for e in self.t.view(self.p2)["here"] if e["id"]=="p1"))
        self.t.direct([dict(op="play",actor="p1",command=dict(verb="use",target="raven"))])
        self.t.direct([dict(op="play",actor="p1",command=dict(verb="drop",target="raven"))])
        # Moving an object clears its attachment. Only an explicit equipment
        # or stat operation changes the DM's recorded AC.
        self.assertEqual(self.t.view(self.p1)["me"]["ac"],20)
        self.assertNotIn("armor",self.t.state()["things"]["p1"])
        self.assertTrue(self.t.state()["things"]["raven"]["room"])

    def test_sequence_and_read_only_frames_do_not_change_world(self):
        def act(call):
            before=self.t.state()["rev"]
            self.assertIn("room",call("vesper_view",{}))
            self.assertEqual(self.t.state()["rev"],before)
            result=call("vesper_resolve",dict(steps=[dict(verb="approach",target="raven"),
                       dict(verb="roll",expr="1d20"),dict(verb="roll",expr="1d20")]))
            self.assertEqual(len(self.rolls),2)
            self.assertTrue(result["facts"])
            extra=call("vesper_adjudicate",dict(ops=[dict(op="roll",expr="1d20")],step="third"))
            self.assertTrue(extra["resolved"])
            self.assertEqual(len(self.rolls),3)
            call("vesper_reply",dict(text="骰子停了。"))
        self.assertEqual(self.speak("走到板甲旁边，投骰。",act)["state"],"answered")

    def test_refuse_stale_ruling_accept_concurrent_speech(self):
        def concurrent(call):
            self.t.declare(self.p2,"speaker-two","等一等。")
            call("vesper_reply",dict(text="我听见了。",audience="scene"))
        self.speak("你听见了吗？",concurrent)
        self.assertIn("我听见了",dumps(self.t.view(self.p2)))
        def stale(call):
            self.t.direct([dict(op="stat",id="p1",set=dict(slots=1))])
            call("vesper_reply",dict(text="过时",ops=[dict(op="stat",id="p1",set=dict(slots=0))]))
        self.assertEqual(self.speak("这么做",stale)["handoff_reason"],"stale")
        self.assertEqual(self.t.view(self.p1)["me"]["slots"],1)
        self.assertNotIn("过时",dumps(self.t.view(self.p1)))

    def test_missing_response_reconsider_and_no_unfiltered_fallback(self):
        self.fixture.turns.extend([lambda _:None,lambda _:None])
        q=self.speak("等候")
        self.assertEqual(q["handoff_reason"],"no_reply")
        self.assertEqual(self.t.view(self.p1)["waiting"],1)
        self.assertNotIn("vesper_reply",dumps(self.t.view(self.p1)))
        self.assertEqual(len(self.fixture.opened),1)
        self.assertEqual(len(self.fixture.prompts),2)

    def test_failures_and_isolation(self):
        for bad in ([{"parts":[dict(shape="mesh",at=[0,0,0],vertices=[[1,0,0]]*3)]}],
                    [{"parts":[dict(shape="model",at=[0,0,0],model="assembly")]}],
                    [{"parts":[dict(shape="model",at=[0,0,0],model="helm",parts=[])]}],
                    [dict(WOLF[0]["tracks"][0],period=0)]):
            with self.assertRaises(RuleError):
                validate_tracks(bad)
        with self.assertRaises(RuleError):
            self.t.direct([dict(op="page",id="p1",key="不该保存",text="无法写入"),
                           dict(op="fit",id="raven",to="p1",design="no_such_design",ac=20)])
        self.assertNotIn("无法写入",dumps(self.t.state()))
        self.assertEqual(host_call(self.t,"character",{"player":"p1"})["ac"],18)
        self.assertEqual(len(history(self.t,query="无法写入")),0)

    def test_delayed_ops_respect_host_boundaries_and_dice(self):
        nested=[dict(op="once",key="only",ops=[dict(op="roll",expr="1d20")])]
        self.assertRaises(RuleError,safe_ops,nested,reply=True)
        self.assertRaises(RuleError,safe_ops,nested)
        deferred=[dict(op="check",to="p1",pass_ops=nested)]
        self.assertEqual(safe_ops(deferred,reply=True),deferred)
        for name in ("dice_policy","play","action"):
            self.assertRaises(RuleError,safe_ops,[dict(op=name)])
        for name in ("journal","note"):
            self.assertTrue(safe_ops([dict(op=name,to="p1",text="一声钟响。")]))
        self.assertRaises(RuleError,safe_ops,[dict(op="design",key="fake",pending=True,tracks=[])])
        current=self.t.state()["rev"]
        self.assertIsNone(self.t.changes_since(current))
        self.t.declare(self.p1,"fresh-speech","继续。")
        self.assertEqual(self.t.changes_since(current)["inbox"][-1]["text"],"继续。")

    def test_missing_engine_does_not_force_transfer(self):
        def dm(call):
            call("vesper_engine",dict(target="p1",brief="银甲",key="moon"))
            call("vesper_reply",dict(text="你系好了甲带。",ops=[dict(op="fit",id="raven",to="p1",design="moon",ac=18,seconds=600)]))
        self.fixture.turns.extend([dm,lambda _:(_ for _ in ()).throw(AgentError("timeout"))])
        self.assertEqual(self.speak("穿上盔甲。")["state"],"answered")
        self.assertTrue(self.worker.artwork.process())
        self.assertEqual(trace(self.t)["atelier"]["moon"]["status"],"failed")
        self.assertEqual(self.t.state()["things"]["p1"]["armor"],"raven")

    def test_original_house_complete_module(self):
        table=Table(self.dir/"another"/"house.sqlite")
        table.create(load_module(DEFAULT))
        lib=Library(table)
        self.assertEqual(len(lib.module["rooms"]),42)
        self.assertEqual(len(lib.module["things"]),249)
        self.assertIn(lib.corpus["module"],lib.prepare())
        self.assertIn("vesper-dm",lib.instructions())
        self.assertNotIn("dnd-dm",dumps(self.t.view(self.p1)))

    def test_dm_receives_available_hidden_commands_but_seats_do_not(self):
        from server.game import Game
        table=Table(self.dir/"street"/"house.sqlite")
        table.create(load_module(DEFAULT))
        seat=table.invite()
        table.join(seat)
        table.declare(seat,"spoken-1","我过去和他们说话。")
        g=Game(table.state())
        lib=Library(table)
        def packet():
            return json.loads(lib.now(g,g.s["inbox"][-1]))
        data=packet()
        self.assertTrue(any(k["target"]=="thorn" and k["key"]=="force_inside" for k in data["dm_commands"]))
        self.assertNotIn("force_inside",dumps(data["seat_view"]))
        self.assertNotIn("force_inside",dumps(table.view(seat)))
        g.s["flags"]["depart"]=True
        self.assertIn("force_inside",dumps(packet()["dm_commands"]))
        self.assertTrue(packet()["board"]["flags"]["depart"])

    def test_queued_armor_is_transferred_before_worker_returns(self):
        def plan(call):
            call("vesper_engine",dict(target="p1",key="wings",brief="银翼"))
            call("vesper_reply",dict(text="穿上了。",ops=[dict(op="fit",id="raven",to="p1",design="wings",ac=18)]))
        self.speak("试穿",plan)
        self.worker.close()
        restarted=self.new()
        entered=Event()
        release=Event()
        def slow(call):
            entered.set()
            release.wait(5)
            call("engine_deliver",dict(description="全新造型",tracks=WOLF[0]["tracks"]))
        self.fixture.turns.append(slow)
        restarted.artwork.start()
        try:
            self.assertTrue(entered.wait(3))
            self.assertTrue(self.t.view(self.p1)["rendering"])
            self.assertEqual(self.speak("现在几点了？",finish("时近正午。"),worker=restarted)["state"],"answered")
            self.t.direct([dict(op="play",actor="p1",command=dict(verb="use",target="raven"))])
            self.t.direct([dict(op="play",actor="p1",command=dict(verb="give",target="raven",to="p2"))])
            self.t.direct([dict(op="play",actor="p2",command=dict(verb="use",target="raven"))])
            self.assertEqual(self.t.view(self.p2)["me"]["ac"],18)
            version=self.t.state()["world_rev"]
            before=self.t.state()["clock"]
            release.set()
            for _ in range(80):
                if trace(self.t)["atelier"]["wings"]["status"]=="ready":
                    break
                restarted.stop.wait(.03)
            self.assertEqual(trace(self.t)["atelier"]["wings"]["status"],"ready")
            self.assertEqual(self.t.state()["world_rev"],version)
            self.assertEqual(self.t.state()["clock"],before)
            here={x["id"]:x for x in self.t.view(self.p1)["here"]}
            self.assertFalse(here["p1"].get("visuals"))
            self.assertEqual(here["p2"]["visuals"],WOLF[0]["tracks"])
        finally:
            release.set()
            restarted.stop.set()
            restarted.artwork.join(4)

    def test_only_one_automatic_host_and_owner_bound_sessions(self):
        with claim(self.t):
            self.assertRaises(RuleError,claim,self.t)
        self.worker.start()
        try:
            self.assertRaises(RuleError,self.new().start)
        finally:
            self.worker.stop.set()
            self.worker.join(5)
        with claim(self.t):
            self.assertFalse(self.worker.is_alive())
        self.t.save_setting("host",dict(owner="another-table",thread="T",schema=self.worker.schema))
        self.speak("接着走",finish("石径通向山脚。"),worker=self.new())
        self.assertIsNone(self.fixture.opened[-1][2])

    def doorway(self,face=7,opened=True):
        # Fresh module data only. No user table is read, copied or run.
        s=load_module(DEFAULT,"bedroom")
        s["start"]=dict(room="landing",at=[1,2])
        for door in ("landing_bedroom","bedroom_landing"):
            s["things"][door]["open"]=opened
        hook=s["things"]["bedroom_nursery"]["on"]["open"][0]["ops"]
        target=next(o["entity"] for o in hook if o["op"]=="spawn_near")
        s["things"]["shade"]=dict(target,room="bedroom",at=[4,0])
        self.t=Table(self.dir/"doors"/"table.sqlite",Dice(lambda n:self.rolls.append(n) or min(face,n)))
        self.t.create(s)
        self.p1=self.t.invite()
        self.t.join(self.p1)
        self.worker=self.new()

    def test_host_can_resolve_across_the_door_on_original_retry(self):
        self.doorway()
        cmd=dict(verb="flame",target="shade")
        # There is no seat-side action channel. Only a DM may request a calculator.
        self.assertFalse(hasattr(self.t,"act"))
        text="岚舟对西侧卧室的苍白的女子施放圣火术。"
        self.t.declare(self.p1,"old-flame",text)
        original=self.t.state()["inbox"][-1]["id"]
        self.t.handoff(original,"invalid")
        self.t.retry(self.p1,self.t.state()["rev"])
        def cast(call):
            view=json.loads(self.fixture.prompts[-1].splitlines()[-1])["seat_view"]
            self.assertEqual(view["me"]["map_at"],[9,11])
            obj=next(v for v in view["nearby"] if v["id"]=="shade")
            self.assertEqual((obj["map_at"],obj["grid_ft"]),([4,8],25))
            self.assertTrue(any(l["cells"]==[[8,11],[7,11]] for l in view["open_links"]))
            result=call("vesper_resolve",dict(cmd=cmd))
            self.assertTrue(result["resolved"])
            self.assertEqual(result["dm_events"][0]["dice"]["total"],9)
            self.assertEqual(self.t.state()["things"]["shade"]["hp"],22)
            call("vesper_adjudicate",dict(ops=[dict(op="roll",key="flame",expr="1d8")]))
            hit=call("vesper_adjudicate",dict(ops=[dict(op="damage",id="shade",roll_key="flame")]))
            self.assertEqual(hit["dm_events"][0]["amount"],7)
            raise AgentError("network")
        self.fixture.turns.append(cast)
        q=self.process()
        self.assertEqual(q["channel"],"outcome")
        self.t.retry(self.p1,self.t.state()["rev"])
        self.fixture.turns.append(finish("白光在她肩头绽开。"))
        q=self.process(self.new())
        self.assertEqual((q["id"],q["state"]),(original,"answered"))
        s=self.t.state()
        self.assertEqual(self.rolls,[20,8])
        self.assertEqual(s["things"]["shade"]["hp"],15)
        self.assertEqual(s["things"]["p1"]["at"],[1,2])
        self.assertEqual(s["things"]["p1"]["room"],"landing")
        self.assertFalse(s["pending"] or s["fights"])
        self.assertEqual(len(history(self.t,query=text)),1)

    def test_doorway_save_success_and_no_auto_hit(self):
        self.doorway(face=19)
        def cast(call):
            result=call("vesper_resolve",dict(steps=[dict(verb="flame",target="shade")]))
            self.assertEqual(result["dm_events"][0]["dice"]["total"],21)
            self.assertNotIn("避开",dumps(result["facts"]))
            call("vesper_reply",dict(text="她闪开了。"))
        self.assertEqual(self.speak("圣火术",cast)["state"],"answered")
        self.assertEqual(self.rolls,[20])
        self.assertEqual(self.t.state()["things"]["shade"]["hp"],22)

    def test_unavailable_calculator_returns_control_to_dm_same_turn(self):
        self.doorway(opened=False)
        def blocked(call):
            view=json.loads(self.fixture.prompts[-1].splitlines()[-1])["seat_view"]
            self.assertNotIn("shade",[v["id"] for v in view["nearby"]])
            before=self.t.state()
            self.assertEqual(call("vesper_measure",dict(id="p1",target="shade"))["grid_ft"],25)
            result=call("vesper_resolve",dict(cmd=dict(verb="flame",target="missing")))
            self.assertFalse(result["committed"] or result["resolved"])
            self.assertEqual(before,self.t.state())
            call("vesper_reply",dict(text="门板挡住了你的视线。"))
        q=self.speak("我能瞄准她吗？",blocked)
        self.assertEqual(q["state"],"answered")
        self.assertFalse(self.rolls)
        self.assertFalse(self.t.view(self.p1)["handoff"])

    def test_dm_decides_after_real_dice_even_on_restart(self):
        save=dict(op="roll",key="save",expr="1d20+2",label="私密豁免")
        initial=self.t.state().get("world_rev")
        def first(call):
            refused=call("vesper_resolve",dict(cmd=dict(verb="unlisted")))
            self.assertFalse(refused["committed"])
            d=call("vesper_adjudicate",dict(ops=[save]))
            self.assertFalse(d["resolved"])
            self.assertEqual(d["dm_rolls"]["save"]["dice"]["total"],11)
            self.assertEqual(initial,self.t.state()["world_rev"])
            raise AgentError("timeout")
        q=self.speak("我想把它震下来。",first)
        self.assertNotIn("facts",q)
        self.t.retry(self.p1,self.t.state()["rev"])
        def finish_ruling(call):
            self.assertIn("dm_rolls",self.fixture.prompts[-1])
            def judge(*ops):
                return call("vesper_adjudicate",dict(ops=list(ops)))
            self.assertTrue(judge(save)["replayed"])
            self.assertFalse(judge(dict(save,expr="1d20+9"))["committed"])
            self.assertFalse(judge(dict(save,to="scene"))["committed"])
            self.assertFalse(judge(dict(op="damage",id="p1",roll_key="missing"))["committed"])
            judge(dict(op="roll",key="impact",expr="1d10",to="self"))
            impact=dict(op="damage",id="p1",roll_key="impact")
            preview=call("vesper_simulate",dict(ops=[impact]))
            self.assertEqual(preview["events"][0]["amount"],9)
            self.assertEqual(self.t.view(self.p1)["me"]["hp"],10)
            result=judge(impact,dict(op="stat",id="p1",set=dict(slots=1)))
            self.assertTrue(result["resolved"])
            self.assertTrue(judge(save)["replayed"])
            call("vesper_reply",dict(text="铁架歪倒，擦过你的肩膀。"))
        self.fixture.turns.append(finish_ruling)
        self.assertEqual(self.process(self.new())["state"],"answered")
        self.assertEqual(self.rolls,[20,10])
        self.assertEqual(self.t.view(self.p1)["me"]["hp"],1)
        for token in (self.p1,self.p2):
            self.assertNotIn("私密豁免",dumps(self.t.view(token)))
        self.assertNotIn("impact",dumps(self.t.view(self.p2)))
        self.assertEqual(len([e for e in self.t.view(self.p1)["events"] if "dice" in e]),1)

    def test_free_ruling_after_unknown_move_keeps_hidden_consequences(self):
        self.doorway(opened=False)
        def rule(call):
            attempted=call("vesper_resolve",dict(cmd=dict(verb="ring")))
            self.assertFalse(attempted["committed"])
            result=call("vesper_adjudicate",dict(ops=[dict(op="damage",id="shade",amount=5),
                                                      dict(op="spend",id="$actor",cost="action")]))
            self.assertTrue(result["resolved"])
            self.assertFalse(result["facts"])
            raise AgentError("network")
        q=self.speak("我摇响驱邪铃。",rule)
        self.assertEqual(q["dm_facts"][0]["amount"],5)
        self.assertNotIn("苍白的女子",dumps(self.t.view(self.p1)))
        self.t.retry(self.p1,self.t.state()["rev"])
        self.fixture.turns.append(finish("门后传来一声闷响。"))
        self.assertEqual(self.process(self.new())["state"],"answered")
        self.assertEqual(self.t.state()["things"]["shade"]["hp"],17)
        self.assertFalse(self.rolls)

    def test_movement_consent_does_not_require_magic_words(self):
        def advance(call):
            data=call("vesper_resolve",dict(cmd=dict(verb="move",at=[4,3],confirm=True)))
            self.assertTrue(data["resolved"])
            call("vesper_reply",dict(text="你冲过去了。"))
        q=self.speak("挨这一下我也要冲过去。",advance)
        self.assertTrue(q["command"]["confirm"])
        self.assertEqual(self.t.view(self.p1)["me"]["at"],[4,3])

    def test_reconnect_preserves_legacy_database_until_player_retry(self):
        from argparse import Namespace
        from unittest.mock import patch
        from server import session
        self.doorway()
        # Legacy tables lack the stored module, host thread and exported pages.
        seat=self.t.path.parent/"local-1.key"
        seat.write_text(self.p1)
        self.t.declare(self.p1,"recover-existing","圣火术")
        self.t.handoff(self.t.state()["inbox"][-1]["id"],"invalid")
        initial=self.t.path.read_bytes()
        args=Namespace(table="doors",start=None,codex=True,reconnect=True,bind="127.0.0.1",
                       serve=False,local=1,invites=0,voice="default",model=None,effort=None)
        with patch("server.session.campaign",return_value=self.t.path), \
             patch("server.session.shutil.which",side_effect=lambda k:"codex" if k=="codex" else None):
            table=session.prepare(args)
            tokens,w=session.start(table,args,"http://127.0.0.1")
            try:
                self.assertEqual(tokens,[self.p1])
                self.assertTrue(w.is_alive())
                self.assertIsNone(w.client)
                self.assertTrue(table.view(self.p1)["interruption"]["retry"])
                self.assertEqual(initial,self.t.path.read_bytes())
            finally:
                w.stop.set()
                w.join(5)

    def test_pre_upgrade_handoff_retries_once_with_original_actor_and_item(self):
        self.t=Table(self.dir/"second"/"table.sqlite")
        self.t.create(load_module(DEFAULT,"gallery"))
        self.p1=self.t.invite()
        self.t.join(self.p1)
        self.t.direct([dict(op="play",actor="p1",command=dict(verb="approach",target="suit2"))])
        self.t.declare(self.p1,"old-declare","那我穿我身上试试")
        q=self.t.state()["inbox"][-1]
        self.t.handoff(q["id"],"ruling")
        host=self.new()
        self.assertTrue(self.process(host)["handoff"])
        self.t.retry(self.p1,self.t.state()["rev"])
        def answer(call):
            self.assertIn("wolf_steel",call("vesper_read",dict(source="designs")))
            call("vesper_adjudicate",dict(ops=[dict(op="fit",id="suit2",to="p1",ac=18,seconds=600,design="wolf_steel")]))
            call("vesper_reply",dict(text="搭扣合上了。"))
        self.fixture.turns.append(answer)
        answered=self.process(host)
        self.assertEqual(answered["state"],"answered")
        self.assertEqual(answered["id"],q["id"])
        self.assertEqual(self.t.state()["things"]["suit2"]["owner"],"p1")
        self.assertNotIn("owner",self.t.state()["things"]["suit0"])
        self.assertEqual(len(history(self.t,query=q["text"])),1)
        self.assertEqual(len(self.fixture.opened),1)
