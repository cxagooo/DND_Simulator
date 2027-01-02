"""Black Road authoring and live board tests. Only use temporary tables."""
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from server.agent_context import Library
from server.director import validate_world
from server.game import Game
from server.lobby import preview
from server.measure import measure
from server.primitives import RuleError, footprint
from server.records import roster
from server.scenery import elevation
from server.store import Table, dumps
from server.tools import host_call, validate
from server.voice import role_notes
from server.world import load_module, role_choices
from tools.black_road import MODULE, VOICES, build, cast


class BlackRoad(unittest.TestCase):
    def game(self,start="main",count=2):
        game=Game(load_module(MODULE,start))
        for i in range(count):
            game.add_player(role=i%len(game.roles))
        return game

    def desk(self,start="main"):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        table=Table(Path(tmp.name)/"table.sqlite")
        table.create(load_module(MODULE,start),module=json.loads(MODULE.read_text()))
        seats=[table.invite() for _ in range(2)]
        for i,token in enumerate(seats):
            table.join(token,role=i)
        return table,*seats

    def test_authoring_and_starts(self):
        self.assertEqual(json.loads(MODULE.read_text()),build())
        self.assertEqual(json.loads(VOICES.read_text()),cast())
        self.assertEqual(len(validate(MODULE)["starts"]),7)
        g=self.game(count=7)
        for key,plan in g.s["meta"]["formations"].items():
            with self.subTest(board=key):
                fragment=self.game("main" if key=="oasis" else key,count=7)
                for pid in fragment.players:
                    self.assertEqual(fragment.things[pid]["at"],plan["marks"][pid])
                g.apply_ops([dict(op="formation",key=key,ids=list(plan["marks"]))])
                validate_world(g.s)
                occupied=set()
                for tag in plan["marks"]:
                    e=g.things[tag]
                    self.assertEqual(e["room"],key)
                    for cell in footprint(e):
                        self.assertNotIn(cell,occupied,(tag,cell))
                        occupied.add(cell)
                        if key=="gate":
                            self.assertEqual(elevation(g.rooms[key],cell),0,(tag,cell))
                self.assertEqual(g.view("p1")["room"]["id"],key)
                self.assertEqual(g.things["statue"]["inside"],"cart4")
        self.assertEqual(g.s["clock"],0)
        self.assertFalse(g.s["ended"])

    def test_party_cards_and_private_notes(self):
        for start in build()["starts"]:
            with self.subTest(start=start):
                game=self.game(start,count=3)
                self.assertEqual([(p["name"],p["role"],p["level"],p["hp"],p["ac"],p["hd_left"],p["hd"])
                                  for p in game.party()],
                                 [("伊莲·渡灯","圣武士",4,36,19,4,10),("米欧","术士",4,30,15,4,6),
                                  ("快乐的河马","奇械师",4,35,19,4,8)])
                a,b,c=[game.view(pid) for pid in game.players]
                self.assertEqual(a["me"]["resources"]["圣疗"],20)
                self.assertEqual(next(e["count"] for e in a["bag"] if e["name"]=="标枪"),5)
                self.assertEqual(c["me"]["abilities"]["shoot"][0],"燧发手枪")
                self.assertEqual(c["me"]["companion_state"]["hp"],26)
                self.assertNotIn("沙漠中的第十三人",dumps(a))
                self.assertNotIn("圣疗",dumps(b))
                self.assertNotIn("术法点",dumps(c))
                self.assertEqual({p["portrait"] for p in b["party"]},{"elaine","meo","giff"})
                self.assertTrue(all(set(r)=={"name","role","level","portrait"} for r in role_choices(game.s)))

    def test_preview_tracks_selected_seats_and_defenders(self):
        scene,groups=preview(build(),"main",3)
        self.assertFalse(any(e["kind"]=="player" or e["name"]=="gpt" for e in scene["here"]))
        for first,seats in enumerate(groups):
            g=self.game(count=0)
            shown={}
            for i,seat in enumerate(seats):
                g.add_player(role=(first+i)%3)
                shown.update((e["id"],e["at"]) for e in seat)
                actual={e["id"]:e["at"] for e in g.view("p1")["here"]
                        if e["kind"]=="player" or e["name"]=="gpt"}
                self.assertEqual(shown,actual)

    def test_meo_sorcerer_revision_and_saved_resources(self):
        table,_,seat=self.desk()
        me=table.view(seat)["me"]
        self.assertEqual(me["attributes"],dict(力量=8,敏捷=14,体质=14,智力=10,感知=12,魅力=18))
        self.assertEqual(me["saving_throws"],dict(力量=-1,敏捷=2,体质=4,智力=0,感知=1,魅力=6))
        self.assertEqual(me["talents"]["游说"],8)
        self.assertEqual(me["talents"]["表演"],6)
        self.assertEqual((me["slots"],me["spell_attack"],me["dc"],me["arrows"]),(4,6,14,20))
        self.assertEqual(me["abilities"]["shoot"][:2],["轻弩",80])
        self.assertIn("金龙血脉",me["notes"])
        self.assertIn("白鹅还礼",me["notes"]["小癖好 / 魅惑恶作剧"])
        self.assertIn("今晚有舞伴吗",me["notes"]["舞会上的米欧"])
        self.assertNotIn("魅惑人类的边界",me["notes"])
        self.assertIn("魅惑人类",me["notes"]["一环法术"])
        self.assertNotIn("shield",me)
        self.assertNotIn("second",me["spells"])
        self.assertFalse({"盾牌","刺剑","皮甲","长弓"} & {i["name"] for i in table.view(seat)["bag"]})
        table.direct([dict(op="resource",id="p2",key="二环法术位",delta=-1),
                      dict(op="resource",id="p2",key="术法点",delta=-2),
                      dict(op="stat",id="p2",set=dict(slots=3))])
        resumed=Table(table.path).join(seat,role=0)["me"]
        self.assertEqual(resumed["name"],"米欧")
        self.assertEqual(resumed["notes"],me["notes"])
        self.assertEqual(resumed["slots"],3)
        self.assertEqual(resumed["resources"],{"术法点":2,"二环法术位":2,"临时生命":0})
        saved=json.loads((table.path.parent/"resources.json").read_text())
        self.assertEqual(host_call(table,"character",{"player":"p2"}),saved["players"]["p2"])
        self.assertEqual(saved["players"]["p2"]["resources"],resumed["resources"])
        other=table.join(table.invite(),role=1)["me"]
        self.assertEqual((other["slots"],other["resources"]["术法点"],other["resources"]["二环法术位"]),(4,4,3))

    def test_giff_card_and_steel_defender(self):
        game=self.game(count=3)
        view=game.view("p3")
        me=view["me"]
        self.assertEqual(me["attributes"],dict(力量=8,敏捷=14,体质=16,智力=18,感知=10,魅力=8))
        self.assertEqual(me["saving_throws"],dict(力量=-1,敏捷=2,体质=5,智力=6,感知=0,魅力=-1))
        self.assertEqual({k:me["talents"][k] for k in me["trained"]},dict(运动=1,奥秘=6,调查=6,威吓=1))
        self.assertEqual((me["passive"],me["init"],me["speed"],me["proficiency"]),(10,2,30,2))
        self.assertEqual((me["hit"],me["damage"],me["abilities"]["shoot"][:2]),(7,"1d8+5",["燧发手枪",30]))
        self.assertIn("1d10+5",me["abilities"]["shoot"][3])
        self.assertEqual((me["slots"],me["dc"],me["spell_attack"]),(3,14,6))
        self.assertCountEqual(me["cantrips"],["修复术","神导术"])
        self.assertCountEqual([s for s in me["spells"] if s!="shoot"],
                              ["护盾术","英雄气概","疗伤术","妖火","吸收元素","滑腻术","鉴定术","羽落术","迷踪步","祝福术"])
        self.assertEqual(me["resources"],{"星界火花":2,"迷踪步（免费）":1,"祝福术（免费）":1,"激活注法":2})
        gear={i["name"]:i for i in view["bag"]}
        self.assertIn("火药与铅弹",gear)
        self.assertNotIn("金币",gear)
        self.assertEqual(me["ammo_label"],"")
        buddy=game.things[me["companion"]]
        self.assertEqual((buddy["master"],buddy["name"],buddy["hp"],buddy["ac"],buddy["speed"]),("p3","gpt",26,15,40))
        self.assertEqual((buddy["hit"],buddy["damage"],buddy["resources"]),(6,"1d8+2",{"修复":3}))
        self.assertEqual(buddy["saving_throws"],dict(敏捷=3,体质=4))
        self.assertEqual((buddy["talents"],buddy["passive"]),(dict(运动=4,察觉=4),14))

    def test_rotated_party_and_companion_in_temporary_campaign(self):
        from argparse import Namespace
        from server.session import start
        with TemporaryDirectory() as folder:
            table=Table(Path(folder)/"table.sqlite")
            table.create(load_module(MODULE))
            args=Namespace(bind="127.0.0.1",local=4,name="",role=2,codex=False,serve=False,invites=0)
            with patch("builtins.print"):
                tokens,_=start(table,args,"http://127.0.0.1")
            self.assertEqual([table.view(key)["me"]["name"] for key in tokens],
                             ["快乐的河马","伊莲·渡灯","米欧","快乐的河马·4"])
            table.direct([dict(op="formation",key="camp",ids=["p1","p1_companion"]),
                          dict(op="damage",id="p1_companion",amount=2),
                          dict(op="resource",id="p1_companion",key="修复",delta=-1)])
            saved=roster(table.state())
            self.assertEqual(saved["p1_companion"]["room"],"camp")
            self.assertEqual(saved["p1_companion"]["hp"],24)
            self.assertEqual(saved["p1_companion"]["resources"]["修复"],2)
            self.assertEqual(saved["p4_companion"]["hp"],26)
            self.assertEqual(saved["p4_companion"]["room"],"oasis")

    def test_legacy_table_keeps_original_cards(self):
        state=load_module(MODULE)
        state.pop("roles")
        game=Game(state)
        for i in range(4):
            game.add_player(role=i)
        self.assertEqual([p["name"] for p in game.party()],["岚舟","琥珀","霜翎","铜砧"])
        self.assertTrue(all(p["level"]==1 for p in game.party()))

    def test_resume_named_fragment_without_selecting_start_again(self):
        from argparse import Namespace
        from server.session import prepare
        t,a,_=self.desk("ridge")
        args=Namespace(table="西行",module=MODULE,start=None,codex=False,physical=False)
        with patch("server.session.campaign",return_value=t.path):
            self.assertEqual(prepare(args).view(a)["room"]["id"],"ridge")
            for other in ("main","camp"):
                args.start=other
                with self.assertRaises(RuleError):
                    prepare(args)

    def test_direct_start_keeps_own_table_names(self):
        from argparse import Namespace
        from server.session import prepare
        with TemporaryDirectory() as folder, patch("server.store.SAVES",Path(folder)):
            for start,name in ((None,"黑路"),("gate","黑路-gate")):
                args=Namespace(table=None,module=MODULE,start=start,codex=False,physical=False)
                self.assertEqual(prepare(args).path.parent.name,name)

    def test_ridge_animation_respects_private_reveal_and_leaves_damage_to_dm(self):
        g=self.game("ridge")
        hp=g.things["p1"]["hp"]
        path=[[6,z] for z in range(4,19)]
        g.apply_ops([dict(op="display",id="trunk1",to="p1",visible=True),
                     dict(op="route",id="trunk1",at=path[-1],path=path,animate=True)])
        self.assertEqual(g.view("p1")["events"][-1]["map_path"],path)
        self.assertNotIn("trunk1",dumps(g.view("p2")))
        self.assertIn(tuple(g.things["p1"]["at"]),footprint(g.things["trunk1"]))
        self.assertEqual(g.things["p1"]["hp"],hp)
        self.assertFalse(g.s["pending"])

    def test_map_scale_and_ground_ruler(self):
        g=self.game("camp")
        self.assertEqual(g.rooms["camp"]["size"],[16,20])
        self.assertEqual([g.things[f"cart{x}"]["at"] for x in range(1,5)],[[3,4],[9,4],[3,11],[9,11]])
        self.assertEqual(g.things["embers"]["at"],[6,8])
        base=dict(room="ridge",at=[8,18])
        dist=measure(g,dict(source=base,target=dict(room="ridge",at=[8,4])))
        self.assertEqual(dist["straight_ft"],70)
        self.assertEqual(dist["rise_ft"],33.75)  # row 4 centre lies on the slope
        self.assertEqual(dist["spatial_ft"],round(math.hypot(70,33.75),2))
        self.assertEqual(measure(g,dict(source=base,at=[8,3]))["rise_ft"],35)
        self.assertEqual(elevation(g.rooms["gate"],[7,7])*5,15)
        self.assertEqual(elevation(g.rooms["gate"],[0,0])*5,40)
        self.assertEqual(g.rooms["ridge"]["terrain"]["land"]["road"],[6,10])
        g.rooms["ridge"]["terrain"]["land"]["profile"].pop()
        with self.assertRaises(RuleError):
            validate_world(g.s)

    def test_no_auto_encounter_or_spoilers(self):
        g=self.game("gate")
        g.apply_ops([dict(op="clock",seconds=3600)])
        view=g.view("p1")
        self.assertFalse(g.s["fights"])
        self.assertFalse(g.s["pending"])
        for secret in ("木棍","假人","血鹰","情报","恶弗鲁尔","传信","箭术护腕","roster","dispatch"):
            self.assertNotIn(secret,dumps(view))
        guards=[p for p in view["here"] if p["id"].startswith("sentry")]
        self.assertEqual(len(guards),11)
        self.assertEqual(len({dumps({k:v for k,v in p.items() if k not in ("id","name","at","map_at","feet","offset")}) for p in guards}),1)
        g.apply_ops([dict(op="display",id="bird",to="p1",visible=True),
                     dict(op="annotate",id="sentry1",to="p1",text="铁甲里露出一截木头。")])
        self.assertIn("红褐色飞鸟",dumps(g.view("p1")))
        self.assertNotIn("红褐色飞鸟",dumps(g.view("p2")))
        self.assertNotIn("一截木头",dumps(g.view("p2")))
        self.assertNotIn("卷起的纸条",dumps(g.view("p1")))
        self.assertEqual(g.things["bird"]["hp"],7)

    def test_live_trip_retains_identity_split_seats_and_losses(self):
        t,a,b=self.desk()
        t.declare(a,"walk-0001","我牵住骆驼，留意风向。")
        before=t.state()
        q=before["inbox"][-1]["id"]
        self.assertEqual(before["things"]["p1"]["room"],"oasis")
        ops=[dict(op="formation",key="gale",ids=["azam","p1","cart4","camel7","camel8","driver3"])]
        t.adjudicate(q,ops,step="travel")
        self.assertTrue(t.adjudicate(q,ops,step="travel")["replayed"])
        self.assertEqual(t.view(b)["room"]["id"],"oasis")
        self.assertEqual(t.view(a)["room"]["id"],"gale")
        self.assertNotIn("沙墙",dumps(t.view(b)))
        self.assertFalse(t.state()["pending"])
        self.assertEqual(t.state()["clock"],0)
        t.adjudicate(q,[dict(op="damage",id="camel7",amount=5),
            dict(op="give",id="statue",to="p1"),dict(op="remove",id="camel8"),
            dict(op="page",id="gm",key="损失",text="车夫留在沙地。")],step="outcome")
        updated=t.state()
        for tag in ("statue","camel8","p3"):
            with self.assertRaises(RuleError):
                t.direct([dict(op="formation",key="gate",ids=["p1",tag])])
            self.assertEqual(t.state(),updated)
        t.direct([dict(op="formation",key="parnast",ids=["p1","azam","camel7","cart4"])],
                 reply=dict(id=q,text="你带着神像抵达了镇口。",to="p1"))
        t=Table(t.path)
        state=t.state()
        live=roster(state)
        self.assertEqual(live["camel7"]["hp"],10)
        self.assertTrue(live["camel8"]["removed"])
        self.assertEqual(live["driver3"]["room"],"gale")
        self.assertEqual(live["statue"]["owner"],"p1")
        self.assertEqual(t.view(a)["room"]["id"],"parnast")
        self.assertNotIn("带着神像抵达",dumps(t.view(b)))
        self.assertIn("带着神像抵达",(t.path.parent/"journal.md").read_text())
        self.assertEqual(json.loads((t.path.parent/"resources.json").read_text())["roster"],live)
        self.assertIn("车夫留在沙地",(t.path.parent/"dm-notes.md").read_text())

    def test_dm_context_and_cast_with_no_shelf(self):
        t,a,b=self.desk()
        with patch("server.agent_context.BOOKS",{}):
            lib=Library(t)
        self.assertFalse(lib.book)
        self.assertIn("vesper-black-road",lib.guides)
        self.assertIn("商队",lib.instructions())
        self.assertIn("dispatch",lib.prepare())
        self.assertNotIn('"vertices"',lib.prepare())
        g=Game(t.state())
        q=g.declare("p1","我先问问阿扎姆。")
        packet=json.loads(lib.now(g,q))
        self.assertEqual(packet["board"]["roster"]["statue"]["inside"],"cart4")
        self.assertNotIn("vertices",dumps(packet))
        self.assertIn("辛",role_notes("black_road","oasis",t.view(a)["here"])["hsing"])
        self.assertNotIn("sentry4",dumps(t.view(a)))
        self.assertNotIn("vesper-black-road",dumps(t.view(b)))
