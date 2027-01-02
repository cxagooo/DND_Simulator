"""Quick slots describe this seat; choosing an action never changes a game record."""
from copy import deepcopy
import unittest

from server.agent_packet import seat_view
from server.game import Game
from server.store import ROOT
from server.world import load_module


def party(name):
    game=Game(load_module(ROOT/"modules"/(name+".json")))
    for i in range(len(game.roles)):
        game.add_player(role=i)
    return game


class QuickBar(unittest.TestCase):
    def test_every_card_has_two_personal_pages_and_complete_menu(self):
        for module,checks in [
            ("black_road",[("神圣感知","至圣斩"),("游说","冷冻射线"),("神导术","力场撕咬")]),
            ("death_house",[("光亮术","风暴之怒"),("隐匿","长弓"),("奥秘","魔法飞弹"),("威吓","回气")])]:
            g=party(module)
            before=deepcopy(g.s)
            for pid,(explore,combat) in zip(g.players,checks,strict=True):
                with self.subTest(module=module,seat=pid):
                    view=g.view(pid)
                    me=view["me"]
                    bar=me["quickbar"]
                    entries=bar["entries"]
                    for page,want in [("explore",explore),("combat",combat)]:
                        self.assertEqual(len(set(bar[page])),8)
                        self.assertIn(want,[entries[k]["label"] for k in bar[page]])
                    labels=[e["label"] for e in entries.values()]
                    self.assertEqual(len(set(labels)),len(labels))
                    for key in me["spells"]+me.get("cantrips",[]):
                        self.assertTrue(key in entries or key in labels,key)
                    self.assertTrue(set(me["talents"])<=set(labels))
                    for key,e in entries.items():
                        self.assertIn(e["mode"],("target","direct","point"))
                        if "words" in e:
                            self.assertEqual("{target}" in e["words"],e["mode"]!="direct",key)
                    self.assertNotIn("quickbar",seat_view(dict(view,nearby=[]))["me"])
            self.assertEqual(g.s,before)

    def test_roles_not_seat_order_and_unprepared_spells_removed(self):
        g=Game(load_module(ROOT/"modules/black_road.json"))
        g.add_player(name="旅人",role=1)
        def current():
            return g.view("p1")["me"]["quickbar"]
        bar=current()
        self.assertEqual(bar["entries"]["skill-游说"]["badge"],"+8")
        self.assertEqual(bar["entries"]["q-迷踪步"]["mode"],"point")
        self.assertEqual(bar["entries"]["q-护盾术"]["mode"],"direct")
        self.assertEqual(bar["entries"]["q-魅惑人类"]["mode"],"target")
        self.assertNotIn("q-圣疗",bar["entries"])
        p=g.player("p1")
        p["spells"].remove("迷踪步")
        p["cantrips"].remove("次级幻影")
        p["spells"].append("自选法术")
        p["talents"]["游说"]=9
        p["prone"]=True
        bar=current()
        self.assertNotIn("q-次级幻影",bar["entries"])
        self.assertNotIn("q-迷踪步",bar["entries"])
        self.assertEqual(bar["entries"]["q-自选法术"]["words"],"施放自选法术。")
        self.assertEqual(bar["entries"]["skill-游说"]["badge"],"+9")
        for page in ["explore","combat"]:
            self.assertIn("stand",bar[page])
            self.assertEqual(len(set(bar[page])),8)

    def test_inventory_companion_and_current_charges(self):
        g=party("black_road")
        def entries(pid):
            return g.view(pid)["me"]["quickbar"]["entries"]
        g.apply_ops([dict(op="resource",id="p1",key="圣疗",value=0),
                     dict(op="give",id="p1_g3",to="p2",count=4)],g.player("p1"))
        self.assertEqual(entries("p1")["q-圣疗"]["badge"],"0")
        self.assertEqual(entries("p1")["q-投标枪"]["badge"],"1")
        g.apply_ops([dict(op="give",id="p1_g3",to="p2"),dict(op="give",id="p3_g8",to="p1"),
                     dict(op="display",id="p3_companion",to="p3",visible=False)])
        self.assertNotIn("q-投标枪",entries("p1"))
        self.assertNotIn("q-开锁",entries("p3"))
        self.assertNotIn("q-指挥卫士",entries("p3"))
        self.assertNotIn("q-力场撕咬",entries("p3"))
        self.assertIn("q-开锁",entries("p1"))

    def test_equipped_ranged_weapon_on_old_card(self):
        g=party("death_house")
        bow=next(item for item in g.bag("p1") if item.get("model")=="crossbow")
        g.apply_ops([dict(op="loadout",id="p1",slots=dict(main=bow["id"]))])
        bar=g.view("p1")["me"]["quickbar"]
        self.assertEqual(bar["entries"]["shoot"]["label"],bow["name"])
        self.assertIn("shoot",bar["combat"])
        self.assertIn("shoot",bar["explore"])
