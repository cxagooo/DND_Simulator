"""Areas, hearing and concentration use a fresh game every time."""
import unittest
from tools.replay.game import Game
from server.primitives import Dice, RuleError
from server.store import DEFAULT,dumps
from server.world import load_module
from server.director import validate_world

class AreaTests(unittest.TestCase):
    def game(self,start="bedroom"):
        g=Game(load_module(DEFAULT,start),Dice(lambda sides:sides))
        g.add_player()
        return g

    def answer(self,g):
        ticket=g.view("p1")["ticket"]
        g.act("p1",dict(verb="answer",ticket=ticket["id"],choice="roll"))
        validate_world(g.s)

    def test_cloud_position_and_expiry(self):
        g=self.game("main")
        p=g.player("p1")
        g.act("p1",dict(verb="cloud",at=[5,4],confirm=True))
        self.assertEqual(g.view("p1")["me"]["focus"],"云雾术")
        self.assertFalse(g.clear(p,g.things["rose"]))
        self.assertRaises(RuleError,g.act,"p1",dict(verb="flame",target="rose",confirm=True))
        self.assertEqual(p["slots"],1)
        g.act("p1",dict(verb="move",at=[5,6]))
        self.assertTrue(g.view("p1")["me"]["obscured"])
        self.assertEqual(g.view("p1")["zones"][0]["at"],[5,4])
        g.act("p1",dict(verb="cloud",at=[4,7],confirm=True))
        self.assertEqual(len(g.zones("street")),1)
        g.advance(3600)
        self.assertFalse(g.zones("street"))
        self.assertFalse(g.view("p1")["me"]["focus"])

    def test_concentration_and_opportunity(self):
        g=self.game()
        results=iter([2,18,15,1,1,1,16,2])
        g.dice=Dice(lambda _:next(results))
        g.act("p1",dict(verb="open",target="bedroom_nursery"))
        self.answer(g)
        self.assertTrue(g.preview("p1",{"at":[4,3]})["danger"])
        g.act("p1",dict(verb="cloud",at=[5,1],confirm=True))
        self.assertFalse(g.preview("p1",{"at":[4,3]})["danger"])
        g.act("p1",dict(verb="end"))
        self.assertEqual(g.s["pending"]["p1"]["kind"],"drain")
        self.answer(g)
        self.assertEqual(g.s["pending"]["p1"]["kind"],"concentration")
        self.answer(g)
        self.assertFalse(g.zones("bedroom"))
        self.assertEqual(g.s["pending"]["p1"]["kind"],"wrath")
        t=g.s["pending"]["p1"]
        g.act("p1",dict(verb="answer",ticket=t["id"],choice="pass"))
        self.assertEqual(g.s["fights"]["bedroom"]["round"],2)

    def test_host_areas_and_senses(self):
        g=self.game()
        self.assertFalse(g.lit(g.player("p1")))
        g.apply_ops([dict(op="zone",id="gleam",room="bedroom",at=[6,3],kind="light",radius=10),
                     dict(op="zone",id="smog",room="bedroom",at=[6,2],kind="fog",radius=5)])
        self.assertTrue(g.lit(g.player("p1")))
        g.apply_ops([dict(op="perceive",id="bedroom_nursery",text="只能看见的事物"),
                     dict(op="perceive",id="bedroom_nursery",text="只能听见的事物",hearing=True)])
        self.assertIn("只能听见",dumps(g.view("p1")))
        self.assertNotIn("只能看见",dumps(g.view("p1")))
        g.apply_ops([dict(op="unzone",id="smog")])
        self.assertTrue(g.clear(g.player("p1"),g.things["bedroom_nursery"]))
        validate_world(g.s)

    def test_observed_routes_not_shared(self):
        g=self.game()
        g.add_player(role=1)
        g.act("p1",dict(verb="enter",target="bedroom_landing"))
        self.assertEqual(g.view("p1")["routes"]["bedroom"]["first"],"landing_bedroom")
        self.assertNotIn("landing",g.view("p2")["routes"])
        self.assertFalse(g.view("p2")["routes"]["bedroom"]["links"])
        self.assertEqual(g.view("p2")["party"][0]["location"],"远处")
