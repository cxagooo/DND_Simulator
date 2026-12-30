"""Live board contracts. All cases run against isolated module snapshots, never a saved campaign."""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from server.agent import AgentWorker,Turn
from server.agent_context import history
from server.game import Game
from server.primitives import Dice,RuleError
from server.store import DEFAULT,Table,dumps
from server.tools import host_call,rpc
from server.world import blank,load_module
from tools.board_live import scene


class BoardTest(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)
        self.draws=[]
        self.dice=Dice(lambda n:self.draws.append(n) or min(n,11))
        self.t=Table(self.path/"market.sqlite",self.dice)
        self.t.create(blank(scene()),module=scene())
        self.a,self.b,self.c=[self.t.invite() for _ in range(3)]
        for i,token in enumerate((self.a,self.b,self.c)):
            self.t.join(token,role=i)
        self.t.direct([dict(op="relocate",id="p2",room="market",at=[1,3]),
                       dict(op="relocate",id="p3",room="office",at=[2,3])])

    def turn(self,text="我仔细打量。"):
        self.t.declare(self.a,"intent-A",text)
        return self.resume()

    def resume(self):
        w=AgentWorker(self.t)
        self.addCleanup(w.close)
        g=Game(self.t.state())
        return Turn(w,g,g.s["inbox"][-1])

    def packet(self,token):
        return self.t.view(token,watch="")

    def test_whisper_does_not_fan_out_in_room_or_in_stream(self):
        turn=self.turn("暗号是竹叶，别让旁边那位知道。")
        qid=turn.qid
        for token in (self.b,self.c):
            self.assertNotIn("竹叶",dumps(self.packet(token)))
            self.assertNotIn("竹叶",dumps(self.t.recap(token=token)))
            self.assertNotIn("竹叶",dumps(self.t.dialogue(token)))
        turn("vesper_reply",dict(text="",ops=[dict(op="share",to=["p3"]),
             dict(op="journal",text="你看见她俯下身。",to="p2")]))
        receive=self.t.speech.consumer(turn,"dm")
        receive('{"audience":"p1,p3","text":"竹叶')
        self.assertEqual(self.packet(self.a)["stream"],"竹叶")
        self.assertEqual(self.packet(self.c)["stream"],"竹叶")
        self.assertNotIn("stream",self.packet(self.b))
        self.assertNotIn("竹叶",dumps(self.t.dialogue(self.c)))
        turn("vesper_reply",dict(text="竹叶。知道了。",audience="p1,p3"))
        self.assertNotIn("竹叶",dumps(self.packet(self.b)))
        self.assertIn("俯下身",dumps(self.t.dialogue(self.b)))
        self.assertEqual([r["speaker"] for r in self.t.dialogue(self.c)[-2:]],["player","dm"])
        self.assertEqual((self.path/"journal.md").read_text().count("别让旁边"),1)
        self.assertEqual(len(history(self.t,player="p3",query="别让旁边")),1)
        self.assertEqual(self.t.state()["inbox"][-1]["id"],qid)
        self.assertEqual(self.t.state()["memory"],{})

    def test_closed_door_measurements_do_not_reveal_or_answer_perception(self):
        before=self.t.state()
        for obj in ("measure","witnesses"):
            if obj=="measure":
                out=host_call(self.t,obj,dict(id="p1",target="p3"))
                self.assertEqual((out["grid_ft"],out["straight_ft"]),(40,40))
                self.assertEqual(out["delta"],[8,0])
                self.assertIn("case",[a["id"] for a in out["intersections"]])
                self.assertFalse(out["doors"][0]["open"])
                other=host_call(self.t,"measure",dict(id="p1",room="office",at=[2,3]))
                self.assertEqual(out["segment"],other["segment"])
            else:
                out=host_call(self.t,obj,dict(id="p1",hearing=True))
                self.assertIn("p3",[e["id"] for e in out])
            self.assertNotIn("hearing",dumps(out))
            self.assertNotIn("sight",dumps(out))
        self.assertEqual(before,self.t.state())
        self.assertNotIn("office",dumps(self.packet(self.a)["floorplan"]))
        self.assertRaises(RuleError,self.t.preview,self.a,dict(target="p3"))
        self.assertFalse(self.draws)

    def test_dm_grants_detail_across_rooms_only_for_the_named_seat(self):
        from server.browser import relief,details
        from server.render import settings
        t=Table(self.path/"mirror"/"table.sqlite")
        t.create(load_module(DEFAULT,"bedroom"))
        a,b=t.invite(),t.invite()
        t.join(a)
        t.join(b,role=1)
        t.direct([dict(op="relocate",id=pid,room="landing",at=[0,2]) for pid in ("p1","p2")])
        def mirror(token):
            return next(o for o in t.view(token)["floorplan"]["others"] if o["id"]=="mirror")
        self.assertNotIn("detail",mirror(a))
        self.assertNotIn("variant",mirror(b))
        t.direct([dict(op="annotate",id="mirror",to="p1",text="镜框藏了一道刻痕。",variant="carved")])
        inspect=dict(mode="inspect",target="mirror")
        self.assertEqual(settings(t.view(a),inspect)["target"],"mirror")
        self.assertTrue(mirror(a)["remote"])
        self.assertIn("刻痕",mirror(a)["detail"])
        self.assertEqual(relief(t,a,"mirror")["model"],details()["mirror"])
        self.assertNotIn("刻痕",dumps(t.view(b)))
        self.assertRaises(RuleError,relief,t,b,"mirror")
        t.direct([dict(op="edit",id="landing_bedroom",set=dict(open=False))])
        self.assertRaises(RuleError,relief,t,a,"mirror")
        self.assertRaises(RuleError,settings,t.view(a),inspect)
        t.direct([dict(op="display",to="p1",id="bedroom",visible=True)])
        self.assertIn("刻痕",mirror(a)["detail"])
        self.assertFalse(t.view(b)["floorplan"]["others"])
        t.direct([dict(op="recall",id="mirror",to="p1")])
        self.assertNotIn("detail",mirror(a))
        self.assertRaises(RuleError,relief,t,a,"mirror")

    def test_door_mask_fog_low_hp_and_knowledge_are_independent(self):
        self.t.direct([dict(op="edit",id="hatch",set=dict(open=True)),
                       dict(op="display",id="office",to="p2",visible=False),
                       dict(op="zone",kind="fog",id="vapor",room="market",at=[7,3],radius=10),
                       dict(op="stat",id="p1",set=dict(hp=0,prone=False)),
                       dict(op="spawn",entity=dict(id="owl",name="雪鸮",kind="npc",model="villager",
                                                 room="office",at=[1,3],hidden=True)),
                       dict(op="display",id="owl",visible=True,to="p1")])
        v=self.packet(self.a)
        self.assertIn("雪鸮",dumps(v["floorplan"]))
        self.assertNotIn("雪鸮",dumps(self.packet(self.b)))
        self.assertNotIn("office",dumps(self.packet(self.b)))
        self.assertNotIn("雪鸮",dumps(self.packet(self.c)))
        self.assertFalse(v["me"]["prone"] or v["me"]["dead"])
        self.assertEqual(v["floorplan"]["others"][-1]["map_at"],[9,3])
        self.t.direct([dict(op="display",to="p1",id="owl",visible=None),
                       dict(op="edit",id="hatch",set=dict(open=False)),
                       dict(op="display",to="p2",id="office",visible=True)])
        self.assertNotIn("office",dumps(self.packet(self.a)["floorplan"]))
        self.assertNotIn("雪鸮",dumps(self.packet(self.b)))
        self.assertIn("office",dumps(self.packet(self.b)["floorplan"]))
        self.assertFalse(self.t.state()["memory"])

    def test_hit_and_net_damage_cannot_start_or_end_combat(self):
        self.t.direct([dict(op="spawn",entity=dict(id="watch",name="卫兵",kind="foe",model="guard",hp=2,maximum=3,
                                                 ac=14,room="office",at=[4,3],strategy="finish",resist=["fire"],
                                                 on=dict(defeat=[dict(op="flag",key="auto",value=True)]))),
                       dict(op="track",order=["p1","watch","p3"],active="watch",round=8,to=["p1","p3"]),
                       dict(op="stat",id="p1",set=dict(dead=True,hp=0,turn={"action":False}))])
        turn=self.turn("这次攻击能打到它吗？")
        req=dict(step="roll",cmd=dict(verb="attack",target="watch",expr="1d20+5"))
        strike=turn("vesper_resolve",req)
        self.assertEqual(strike["dm_events"][0]["margin"],2)
        self.assertEqual(self.t.state()["things"]["watch"]["hp"],2)
        self.assertEqual(self.packet(self.a)["active"],"watch")
        self.assertFalse(self.packet(self.b)["order"])
        self.assertTrue(turn("vesper_resolve",req)["replayed"])
        hit=dict(step="burn",ops=[dict(op="damage",id="watch",amount=2,type="fire")])
        turn("vesper_adjudicate",hit)
        self.assertTrue(turn("vesper_adjudicate",hit)["replayed"])
        self.assertFalse(turn("vesper_adjudicate",dict(hit,ops=[dict(op="damage",id="p1",amount=9)]))["committed"])
        w=self.t.state()
        self.assertEqual(w["things"]["watch"]["hp"],0)
        self.assertFalse(w["things"]["watch"].get("dead") or w["things"]["watch"].get("removed"))
        self.assertFalse(w["flags"].get("auto") or w["pending"])
        self.assertEqual(self.packet(self.a)["active"],"watch")
        turn("vesper_adjudicate",dict(step="mercy",ops=[
            dict(op="edit",id="watch",set=dict(kind="npc",hp=1)),
            dict(op="track",active="p3",round=9),
            dict(op="stat",id="p1",set=dict(hp=14,dead=False,slots=3,prone=True))]))
        self.assertEqual(self.packet(self.c)["active"],"p3")
        turn("vesper_reply",dict(text="守卫向后退开。",ops=[dict(op="remove",id="watch")]))
        self.assertEqual([r["id"] for r in self.packet(self.a)["order"]],["p1","p3"])
        self.assertEqual(self.t.state()["clock"],0)
        self.assertEqual(self.draws,[20])

    def test_counting_and_marker_expiry_never_infer_consequences(self):
        ops=[dict(op="edit",id="case",set=dict(fire=1,burn=0)),
             dict(op="stat",id="p1",set=dict(hp=0,stable=True,wake=4)),
             dict(op="zone",id="mist",kind="fog",room="office",at=[1,2],radius=3,focus="p1",duration=6),
             dict(op="zone",id="light",kind="light",room="market",at=[1,2],radius=10,focus="p1"),
             dict(op="effect",id="p1",key="沉默",value=10),
             dict(op="resource",id="p1",key="铜针",value=2),
             dict(op="resource",id="p1",key="铜针",delta=-1),
             dict(op="clock",seconds=90000)]
        self.t.direct(ops)
        s=self.t.state()
        self.assertEqual(len(s["zones"]),2)
        self.assertEqual(s["things"]["case"]["fire"],1)
        self.assertEqual(s["things"]["p1"]["hp"],0)
        self.assertEqual(self.packet(self.a)["me"]["effects"]["沉默"],10)
        cards=json.loads((self.path/"resources.json").read_text())
        self.assertEqual(cards["players"]["p1"]["resources"]["铜针"],1)
        self.t.direct([dict(op="clock",seconds=-89990),dict(op="unzone",id="mist")])
        self.assertEqual(self.t.state()["clock"],10)
        self.assertNotIn("mist",self.t.state()["zones"])
        self.assertFalse(self.draws)

    def test_change_rooms_stack_and_use_map_coordinates_with_pending_ticket(self):
        self.t.direct([dict(op="check",to="p1",expr="1d20+3",label="开锁",dc=12,
                            pass_ops=[dict(op="remove",id="case")],pay=[dict(op="damage",id="p1",amount=1)]),
                       dict(op="track",order=["p1","p2"],active="p2")])
        before=self.t.view(self.a)
        self.assertNotIn("dc",before["ticket"])
        self.t.direct([dict(op="relocate",id="p1",level="地面",map_at=[10,3])])
        v=self.t.view(self.a)
        self.assertEqual(v["me"]["at"],self.t.view(self.c)["me"]["at"])
        self.assertEqual(v["active"],"p2")
        args=self.a,"roll-first",v["rev"],v["ticket"]["id"]
        first=self.t.roll_check(*args)
        self.assertEqual(first["receipt"]["dice"]["total"],14)
        self.assertTrue(self.t.roll_check(*args)["receipt"]["replayed"])
        q=self.t.state()["inbox"][-1]
        self.assertNotIn("passed",q["check"])
        self.assertEqual(self.t.view(self.a)["me"]["hp"],10)
        self.assertFalse(self.t.state()["things"]["case"].get("removed"))
        self.assertFalse(self.t.view(self.a)["ticket"])
        self.t.adjudicate(q["id"],[dict(op="stat",id="p1",set=dict(slots=1))],step="cost")
        self.t.direct([dict(op="edit",id="case",set=dict(open=True))],reply=dict(id=q["id"],text="开了。"))
        self.assertTrue(self.t.state()["things"]["case"]["open"])
        self.assertEqual(self.draws,[20])

    def test_failed_edits_rollback_and_interruption_preserves_steps(self):
        turn=self.turn()
        run=dict(ops=[dict(op="damage",id="p1",amount=2)],step="one")
        turn("vesper_adjudicate",run)
        turn("vesper_adjudicate",dict(ops=[dict(op="roll",key="drop",expr="1d6")]))
        self.t.handoff(turn.qid,"network")
        self.t.retry(self.a,self.t.state()["rev"])
        self.t=Table(self.t.path,self.dice)
        resumed=self.resume()
        self.assertTrue(resumed("vesper_adjudicate",run)["replayed"])
        self.assertTrue(resumed("vesper_adjudicate",dict(ops=[dict(op="roll",key="drop",expr="1d6")]))["replayed"])
        prior=self.t.state()
        invalid=[dict(op="damage",id="p1",amount=1),dict(op="store",id="case",to="stone")]
        self.assertFalse(resumed("vesper_adjudicate",dict(ops=invalid))["committed"])
        self.assertEqual(prior,self.t.state())
        resumed("vesper_adjudicate",dict(ops=[dict(op="damage",id="p1",roll_key="drop")],step="two"))
        resumed("vesper_reply",dict(text="现在只剩两点生命。"))
        self.assertEqual(self.t.view(self.a)["me"]["hp"],2)
        self.assertEqual(self.draws,[6])

    def test_durable_idempotent_concurrent_dm_writes(self):
        q=self.turn().qid
        def put(_):
            return self.t.adjudicate(q,[dict(op="damage",id="p1",amount=3)],step="冲击")
        with ThreadPoolExecutor(max_workers=4) as pool:
            results=list(pool.map(put,range(4)))
        self.assertEqual(sum(bool(v.get("replayed")) for v in results),3)
        self.assertEqual(self.packet(self.a)["me"]["hp"],7)
        self.assertEqual(len(self.t.state()["inbox"][-1]["steps"]),1)

    def test_move_a_prop_to_an_npc_then_back_to_a_player_and_to_the_board(self):
        self.t.direct([dict(op="spawn",entity=dict(id="merchant",kind="npc",model="villager",room="market",
                                                 at=[1,1],name="商人")),
                       dict(op="give",id="case",to="merchant")])
        self.assertEqual(host_call(self.t,"world",dict(id="merchant"))["contents"],["case"])
        self.t.direct([dict(op="give",id="case",to="p1"),dict(op="edit",id="p1",set=dict(equip="case"))])
        self.assertEqual(self.packet(self.a)["me"]["equip"],"case")
        self.t.direct([dict(op="relocate",id="case",room="office",at=[2,3])])
        self.assertFalse(self.packet(self.a)["me"]["equip"])
        self.assertEqual(self.t.state()["things"]["stone"]["inside"],"case")
        self.assertNotIn("翡翠章",dumps(self.packet(self.c)))
        self.t.direct([dict(op="store",id="case",to="merchant")])
        with self.assertRaises(RuleError):
            self.t.direct([dict(op="store",id="merchant",to="stone")])

    def test_death_house_no_scripted_enemy_rolls_or_clock(self):
        table=Table(self.path/"house"/"house.sqlite",self.dice)
        table.create(load_module(DEFAULT,"bedroom"))
        player=table.invite()
        table.join(player)
        start=table.state()
        req=table.declare(player,"try-open","我把门推开一条缝。")["receipt"]["request"]
        table.resolve(req,dict(verb="open",target="bedroom_nursery"))
        s=table.state()
        self.assertTrue(s["things"]["nursery_bedroom"]["open"])
        self.assertNotIn("shade",s["things"])
        self.assertFalse(s["fights"] or s["pending"] or s["memory"])
        self.assertEqual(s["clock"],start["clock"])
        self.assertEqual(s["things"]["p1"],start["things"]["p1"])
        table.resolve(req,dict(verb="enter",target="bedroom_nursery"))
        self.assertEqual(table.view(player)["room"]["id"],"nursery")
        self.assertFalse(self.draws)
        self.assertEqual(table.dialogue(player)[-1]["speaker"],"player")

    def test_tools_expose_board_data_not_witness_or_tactic_policies(self):
        tools=rpc(self.t,dict(id=1,method="tools/list"))["result"]["tools"]
        self.assertIn("vesper_measure",[t["name"] for t in tools])
        turn=self.turn()
        ops=turn("vesper_catalog",{})["operations"]
        for key in ("perceive","tactic","milestone","once","dc","alert","action"):
            self.assertNotIn(key,ops)
        for key in ("track","resource","damage","hit","display","share","journal"):
            self.assertIn(key,ops)
        before=self.t.state()
        self.assertFalse(turn("vesper_adjudicate",dict(ops=[dict(op="perceive",id="case",text="有人看见了。")]))["committed"])
        self.assertEqual(before,self.t.state())

    def test_correction_after_prepare_can_only_narrow_delivery(self):
        turn=self.turn()
        turn("vesper_reply",dict(text="",audience="team",ops=[dict(op="clock",seconds=2)]))
        receive=self.t.speech.consumer(turn,"dm")
        receive('{"audience":"self","text":"私密')
        self.assertTrue(self.t.speech.current("p1"))
        self.assertFalse(self.t.speech.current("p2") or self.t.speech.current("p3"))
        turn("vesper_reply",dict(text="私密的话。",audience="self"))
        self.assertNotIn("私密",dumps(self.packet(self.b)))
        self.assertNotIn("私密",dumps(self.packet(self.c)))
        self.assertEqual(self.t.state()["clock"],2)

    def test_interrupted_during_board_edit_reads_latest_world_once(self):
        turn=self.turn("我掩上门。")
        self.t.handoff(turn.qid,"stale")
        self.t.direct([dict(op="relocate",id="p1",room="office",at=[4,2])])
        view=self.packet(self.a)
        self.assertTrue(view["interruption"]["retry"])
        self.t.retry(self.a,view["rev"])
        resumed=self.resume()
        g,q=resumed.read_current()
        self.assertEqual(q["room"],"market")
        self.assertEqual(g.player("p1")["room"],"office")
        self.assertEqual(resumed.worker.dispatcher.run(resumed,g,q)["route"],"dm")
        resumed("vesper_reply",dict(text="你已经到了门的另一侧。"))
        self.assertFalse(self.packet(self.a)["waiting"])
        self.assertEqual((self.path/"journal.md").read_text().count("我掩上门。"),1)

    def test_costume_registration_does_not_break_step_replay(self):
        self.t.save_setting("atelier",{"iron":dict(status="pending",tracks=[])})
        turn=self.turn()
        ops=[dict(op="fit",id="case",to="p1",design="iron",ac=16,seconds=60)]
        preview=turn("vesper_simulate",dict(ops=ops))
        self.assertEqual(preview["changed"]["things"]["p1"]["ac"],16)
        self.assertEqual(preview["changed"]["clock"],60)
        self.assertEqual(self.t.state()["clock"],0)
        saved=turn("vesper_adjudicate",dict(ops=ops))
        repeat=self.resume()("vesper_adjudicate",dict(ops=ops))
        self.assertTrue(repeat["replayed"])
        self.assertEqual(repeat["step"],saved["step"])
        self.assertEqual(self.t.state()["inbox"][-1]["steps"],[dict(key=saved["step"],ops=ops)])
        self.assertEqual(self.t.state()["clock"],60)

    def test_projection_masks_held_items_and_old_links_without_erasing_records(self):
        self.t.direct([dict(op="edit",id="hatch",set=dict(open=True)),
                       dict(op="edit",id="case",set=dict(detail="隔层里有一封信。")),
                       dict(op="give",id="case",to="p1"),
                       dict(op="edit",id="p1",set=dict(equip="case")),
                       dict(op="display",id="case",to="p2",visible=False)])
        self.assertNotIn("隔层",dumps(self.packet(self.a)))
        self.assertNotIn("铜匣",dumps(self.packet(self.b)))
        self.t.direct([dict(op="annotate",id="case",to="p1",text="看见一个隔层。")])
        self.assertIn("隔层",dumps(self.packet(self.a)))
        self.t.direct([dict(op="play",actor="p1",command=dict(verb="move",map_at=[11,3]))])
        self.assertEqual(self.packet(self.a)["me"]["map_at"],[11,3])
        self.assertEqual(self.packet(self.a)["routes"]["market"]["first"],"exit")
        self.assertTrue(any(e["kind"]=="motion" and not e["text"] for e in self.packet(self.b)["events"]))
        self.t.direct([dict(op="display",id="market",to="p1",visible=False)])
        self.assertNotIn("market",self.packet(self.a)["routes"])
        self.assertNotIn("棚下",self.packet(self.a)["places"])
        self.assertIn("market",self.t.state()["things"]["p1"]["visited"])
        self.assertIn("hatch",self.t.state()["things"]["p1"]["crossings"])
        self.assertFalse(self.t.state()["things"]["p3"]["crossings"])

    def test_map_measure_and_guides_respect_presentation_but_never_limit_placement(self):
        with self.assertRaises(RuleError):
            self.t.preview(self.a,dict(map_at=[11,3]))
        result=host_call(self.t,"measure",dict(source=dict(room="office",at=[3,3]),range=5))
        self.assertIn("p3",[v["id"] for v in result["nearby"]])
        self.assertRaises(RuleError,host_call,self.t,"measure",{})
        self.assertRaises(RuleError,host_call,self.t,"measure",dict(id="stone"))
        self.t.direct([dict(op="edit",id="hatch",set=dict(open=True)),
                       dict(op="display",id="office",to="p2",visible=False)])
        guide=self.t.preview(self.a,dict(map_at=[11,3]))
        self.assertEqual(guide["map_path"][-1],[11,3])
        self.t.direct([dict(op="play",actor="p1",command=dict(verb="move",map_at=[11,3]))])
        self.assertFalse(any(e["kind"]=="motion" for e in self.packet(self.b)["events"]))
        self.assertTrue(any(e["kind"]=="motion" for e in self.packet(self.c)["events"]))
        self.assertEqual(self.t.state()["things"]["p1"]["at"],[3,3])
        self.t.direct([dict(op="relocate",id="p2",map_at=[11,3])])
        self.assertEqual(self.packet(self.b)["me"]["at"],[3,3])
        self.assertFalse(self.t.state()["things"]["p2"]["crossings"])


    def test_null_durability_remains_unrecorded_until_dm_adds_a_counter(self):
        self.t.direct([dict(op="edit",id="stone",set=dict(durability=None))])
        t=Table(self.t.path)
        self.assertIsNone(t.state()["things"]["stone"]["durability"])
        self.assertRaises(RuleError,t.direct,[dict(op="damage",id="stone",amount=1)])
        t.direct([dict(op="edit",id="stone",set=dict(durability=4)),dict(op="damage",id="stone",amount=1)])
        self.assertEqual(t.state()["things"]["stone"]["durability"],3)

    def test_simultaneous_saves_do_not_stale_each_other_or_auto_apply_damage(self):
        keys=(self.a,self.b,self.c)
        self.t.direct([dict(op="check",to=pid,expr="1d20+2",label="避开碎石",dc=13)
                       for pid in ("p1","p2","p3")])
        prompts=[self.packet(token) for token in keys]
        # A legitimate intervening placement must not invalidate any ticket.
        self.t.direct([dict(op="relocate",id="case",at=[5,5])])
        before=self.t.state()
        def throw(i):
            view=prompts[i]
            return self.t.roll_check(keys[i],"respond-same",view["rev"],view["ticket"]["id"])
        with ThreadPoolExecutor(max_workers=3) as pool:
            result=list(pool.map(throw,[0,1,2,0,1,2]))
        self.assertEqual(sum(bool(r["receipt"].get("replayed")) for r in result),3)
        self.assertEqual(self.draws,[20]*3)
        s=self.t.state()
        self.assertFalse(s["pending"])
        self.assertEqual(s["things"],before["things"])
        self.assertEqual(s["world_rev"],before["world_rev"])
        self.assertEqual(len(s["inbox"]),3)
        for i,token in enumerate(keys):
            self.assertEqual(len([e for e in self.packet(token)["events"] if "dice" in e]),1)
            self.assertEqual(next(q for q in s["inbox"] if q["actor"]==f"p{i+1}")["check"]["dice"]["total"],13)

    def test_private_markers_do_not_change_other_seats_or_leak_through_open_doors(self):
        self.t.direct([dict(op="edit",id="hatch",set=dict(open=True)),
                       dict(op="zone",id="hidden_mist",room="market",kind="fog",at=[2,3],radius=20,
                            name="暗影",to="gm",focus="p1")])
        for token in (self.a,self.b,self.c):
            v=self.packet(token)
            self.assertNotIn("暗影",dumps(v))
            self.assertFalse(v["me"]["obscured"] or v["me"]["focus"])
        self.t.direct([dict(op="display",id="hidden_mist",to=["p1","p3"],visible=True)])
        self.assertTrue(self.packet(self.a)["me"]["obscured"])
        self.assertEqual(self.packet(self.a)["me"]["focus"],"暗影")
        self.assertNotIn("暗影",dumps(self.packet(self.b)))
        self.assertIn("暗影",dumps(self.packet(self.c)["floorplan"]))
        self.t.direct([dict(op="unzone",id="hidden_mist")])
        self.assertNotIn("hidden_mist",self.t.state()["things"]["p1"]["display"])

    def test_effects_are_optional_illustrations_without_damage_or_reveals(self):
        self.t.direct([dict(op="edit",id="case",set=dict(fire=1)),
                       dict(op="display",to="p2",id="case",visible=False)])
        turn=self.turn("我比划一下泼水的动作。")
        before=self.t.state()
        args=dict(step="gesture",ops=[dict(op="fx",actor="p1",target="case",fx="water",to="team")])
        result=turn("vesper_adjudicate",args)
        self.assertEqual(result["animations"],[dict(fx="water",to=["p1"])])
        self.assertTrue(turn("vesper_adjudicate",args)["replayed"])
        self.assertEqual(self.t.state()["things"],before["things"])
        self.assertEqual(self.t.state()["clock"],before["clock"])
        self.assertFalse(self.draws)
        self.assertEqual([e["fx"] for e in self.packet(self.a)["events"] if "fx" in e],["water"])
        for token in (self.b,self.c):
            self.assertFalse(any(e.get("fx") for e in self.packet(token)["events"]))
        self.assertNotIn("画面",dumps(self.t.dialogue(self.a)))

    def test_custom_board_composes_private_material_and_starting_sheet(self):
        from server.tools import compose
        data=scene()
        data["starts"]["main"]["first_stats"]={"0":{"ac":22,"speed":70,"resources":{"铜针":4},"level":8}}
        base=self.path/"empty.json"
        base.write_text(dumps(data))
        dest=self.path/"ready.json"
        ops=[dict(op="zone",id="sound",room="office",at=[3,3],radius=15,name="私密区域",to="gm"),
             dict(op="flag",key="key_owner",value="merchant"),
             dict(op="memory",id="case",text="以前曾被撬过。"),
             dict(op="page",id="gm",key="来历",text="铜匣是商人交付的。"),
             dict(op="spawn",entity=dict(id="ring",kind="item",name="指环",at=[1,2],room="market")),
             dict(op="store",id="ring",to="case")]
        compose(base,[ops],dest)
        board=Game(load_module(dest))
        pid=board.add_player()
        view=board.view(pid)
        self.assertEqual((view["me"]["ac"],view["me"]["level"],view["me"]["speed"]),(22,8,70))
        self.assertEqual(view["me"]["resources"],{"铜针":4})
        self.assertEqual(board.things["ring"]["inside"],"case")
        for secret in ("指环","私密区域","以前曾被","商人交付","key_owner"):
            self.assertNotIn(secret,dumps(view))
            self.assertIn(secret,dumps(board.s))
        self.assertFalse(board.s["inbox"])

    def test_restore_held_item_remembers_owner_without_equipping_it(self):
        self.t.direct([dict(op="play",actor="p1",command=dict(verb="equip",target="stone"))])
        before=self.packet(self.a)["me"]["ac"]
        self.t.direct([dict(op="remove",id="stone")])
        self.assertNotIn("stone",[e["id"] for e in self.packet(self.a)["bag"]])
        self.t.direct([dict(op="restore",id="stone")])
        view=self.packet(self.a)
        self.assertEqual(view["me"]["ac"],before)
        self.assertFalse(view["me"]["equip"])
        self.assertIn("stone",[e["id"] for e in view["bag"]])
