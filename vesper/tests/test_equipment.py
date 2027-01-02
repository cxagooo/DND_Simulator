"""One declaration, seat-private source labels, and explicit host-side equipment edits."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from server.agent import AgentWorker
from server.director import validate_world
from server.game import Game
from server.primitives import RuleError
from server.store import DEFAULT, ROOT, Table, dumps
from server.world import load_module


ROAD=ROOT/"modules"/"black_road.json"


def sources(me):
    return {r["key"]:r["parts"] for r in me["bonuses"]}


class Equipment(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.table=Table(Path(tmp.name)/"table.sqlite")
        self.table.create(load_module(ROAD),module=json.loads(ROAD.read_text()))
        self.a,self.b,self.c=[self.table.invite() for _ in range(3)]
        for i,seat in enumerate((self.a,self.b,self.c)):
            self.table.join(seat,role=i)

    def test_old_card_and_known_formulae(self):
        g=Game(self.table.state())
        for p in g.party():
            p.pop("source_profile")
        elaine,meo,giff=[g.view(pid)["me"] for pid in g.players]
        self.assertEqual(elaine["loadout"],{"body":"p1_g0","off":"p1_g1"})
        self.assertEqual(sources(elaine)["ac"],{"锁子甲":16,"防御风格":1,"提灯圣徽盾":2})
        self.assertEqual(sources(meo)["游说"],{"魅力":4,"熟练":2,"专精":2})
        self.assertEqual(sources(meo)["体质豁免"],{"体质":2,"熟练":2})
        self.assertEqual(sources(meo)["ac"],{"金龙血脉":13,"敏捷":2})
        self.assertEqual(sources(giff)["hit"],{"智力":4,"熟练":2,"武器附魔":1})
        self.assertEqual(sources(giff)["ac"],{"鳞甲":14,"敏捷":2,"增强防御":1,"盾牌":2})
        self.assertEqual(sources(giff)["dc"],{"基础":8,"智力":4,"熟练":2})
        self.assertNotIn("source_profile",elaine)
        self.assertNotIn("known_sources",g.player("p1"))
        # An unexplained total is never attributed to an invented effect.
        g.player("p2")["talents"]["游说"]=11
        self.assertFalse(sources(g.view("p2")["me"])["游说"])

    def test_reviewed_batch_preserves_declaration_and_retries(self):
        table=self.table
        text="【装备调整】伊莲·渡灯想一起调整以下装备，请审核。\n主手（main） 空 → 长剑〔p1_g2〕\n副手（off） 提灯圣徽盾〔p1_g1〕 → 空"
        old=table.state()["things"]
        result=table.declare(self.a,"gear-123",text)
        self.assertTrue(table.declare(self.a,"gear-123",text)["receipt"]["replayed"])
        self.assertEqual(table.state()["things"],old)
        self.assertTrue(result["view"]["me"]["gear_pending"])
        self.assertNotIn(text, dumps(table.view(self.b)))
        requests=[]
        class Host:
            def __init__(self,*args): pass
            def open(self,instructions,tools,tid=None,**opts):
                return "offline"
            def turn(self,body,call,**opts):
                if not call:  # Even an incorrect shortcut recommendation needs DM review.
                    return dumps(dict(route="roleplay",target="azam",reason="误判",audience="scene",at=[]))
                requests.append(json.loads(body.splitlines()[-1]))
                call("vesper_reply",dict(text="你收起了盾，拔出长剑。",audience="self",ops=[
                    dict(op="loadout",id="p1",slots=dict(main="p1_g2",off=None)),
                    dict(op="stat",id="p1",set=dict(ac=17))]))
            def close(self): pass
        worker=AgentWorker(table,factory=Host)
        self.addCleanup(worker.close)
        worker.process(table.state()["inbox"][-1])
        self.assertEqual(len(requests),1)
        self.assertEqual(requests[0]["request"]["text"],text)
        self.assertEqual(requests[0]["seat_view"]["me"]["loadout"]["off"],"p1_g1")
        self.assertEqual(len(table.state()["inbox"]),1)
        self.assertEqual(table.state()["inbox"][0]["state"],"answered")
        me=Table(table.path).view(self.a)["me"]
        self.assertFalse(me["gear_pending"])
        self.assertEqual(me["loadout"],dict(body="p1_g0",main="p1_g2"))
        self.assertEqual((me["equip"],me["ac"],me["shield"]),("p1_g2",17,False))
        self.assertEqual(sources(me)["ac"],{"锁子甲":16,"防御风格":1})
        saved=json.loads((table.path.parent/"resources.json").read_text())
        self.assertEqual(saved["players"]["p1"]["loadout"],me["loadout"])

    def test_known_only_swap_release_and_atomic_failure(self):
        table=self.table
        table.direct([dict(op="grant",to="p2",entity=dict(id="ice",name="凉玉",model="relic",
                            gear_slot="ring1",secret="白昼诅咒",bonuses={"智力":7})),
                      dict(op="loadout",id="p2",slots=dict(ring1="ice",ring2="p2_g5"))])
        me=table.view(self.b)["me"]
        self.assertFalse(sources(me)["智力"])
        self.assertNotIn("白昼诅咒",dumps(table.view(self.b)))
        self.assertNotIn("凉玉",dumps(table.view(self.a)))
        table.direct([dict(op="loadout",id="p2",slots=dict(ring1="p2_g5",ring2="ice"),
                           sources={"智力":{"@ice":1,"旅途祝福":-1}})])
        me=table.view(self.b)["me"]
        self.assertEqual(sources(me)["智力"],{"凉玉":1,"旅途祝福":-1})
        self.assertNotIn("旅途祝福",dumps(table.view(self.a)))
        for slot in ({"ring1":"ice"},{"main":"p1_g0"},{"missing":None}):
            with self.assertRaises(RuleError):
                table.direct([dict(op="stat",id="p2",set=dict(ac=77)),dict(op="loadout",id="p2",slots=slot)])
            self.assertEqual(table.view(self.b)["me"],me)
        table.direct([dict(op="give",id="ice",to="p1"),dict(op="remove",id="p2_g5")])
        me=table.view(self.b)["me"]
        self.assertFalse(me["loadout"])
        self.assertEqual(sources(me)["智力"],{"旅途祝福":-1})
        self.assertNotIn("旅途祝福",dumps(table.view(self.a)))
        table.direct([dict(op="loadout",id="p2",sources={"智力":None})])
        self.assertFalse(sources(table.view(self.b)["me"])["智力"])

    def test_legacy_shield_cape_attachment_and_fitted_armor(self):
        g=Game(load_module(DEFAULT,"reprise"))
        g.add_player()
        def change(*ops):
            g.apply_ops(list(ops))
            validate_world(g.s)
            return g.view("p1")["me"]
        me=change(dict(op="attach",id="hat",to="p1",socket="head"))
        self.assertEqual(me["loadout"],dict(off="@shield",back="cape",head="hat"))
        self.assertIn("hat",[v["id"] for v in me["gear_options"]])
        hidden=change(dict(op="display",id="hat",to="p1",visible=False))
        self.assertNotIn("hat",hidden["loadout"].values())
        self.assertNotIn("hat",[v["id"] for v in hidden["gear_options"]])
        me=change(dict(op="display",id="hat",to="p1",visible=True),
                  dict(op="loadout",id="p1",slots=dict(head=None,back=None,off=None)))
        self.assertEqual(me["loadout"],{})
        self.assertFalse(me["shield"])
        self.assertNotIn("cloak",me["effects"])
        self.assertEqual(g.things["hat"]["owner"],"p1")
        me=change(dict(op="loadout",id="p1",slots=dict(head="hat",off="@shield")),
                  dict(op="fit",id="bow0",to="p1",ac=21))
        self.assertEqual(me["loadout"]["body"],"bow0")
        me=change(dict(op="loadout",id="p1",slots=dict(body=None)))
        self.assertNotIn("body",me["loadout"])
        self.assertEqual(me["ac"],21)  # The DM did not request a stat change.
        self.assertNotIn("armor",g.player("p1"))
        self.assertNotIn("armor_adjustment",g.player("p1"))
