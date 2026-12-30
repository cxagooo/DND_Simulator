"""All tests use fresh snapshots in memory or temporary directories."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tempfile
import unittest
from server.primitives import Dice, RuleError, parse_roll, walk, clear_line
from tools.replay.game import Game
from server.world import load_module
from server.store import DEFAULT, dumps
from tools.replay.table import Table
from server.director import validate_world
from tools.replay.bridge import context, dispatch
from server.tools import rpc, validate

def draws(*values):
    it=iter(values)
    return Dice(lambda sides:next(it))

def game(start="bedroom",players=1):
    g=Game(load_module(DEFAULT,start))
    for i in range(players):
        g.add_player(role=i)
    return g

def act(g,verb,target=None,pid="p1",**kw):
    if target:
        kw["target"]=target
    g.act(pid,dict(verb=verb,**kw))
    validate_world(g.s)

def respond(g,key="roll",pid="p1"):
    act(g,"answer",pid=pid,ticket=g.s["pending"][pid]["id"],choice=key)

class Exploration(unittest.TestCase):
    def test_dice_and_geometry(self):
        self.assertEqual(draws(4,20).roll("d20+2",1)["total"],22)
        self.assertEqual(draws(1,12).roll("1d20-1",-1)["total"],0)
        self.assertEqual(draws(1,8).roll("1d8+2",crit=True)["total"],11)
        for bad in ("1d101","0d20","9d6-100","100d2","d1","2d6import"):
            self.assertRaises(RuleError,parse_roll,bad)
        self.assertRaises(RuleError,walk,{"size":[2,2]},{(0,1),(1,0)},[0,0],[[1,1]])
        self.assertFalse(clear_line([0,0],[3,3],{(1,0),(0,1)}))

    def test_module(self):
        self.assertGreaterEqual(validate(DEFAULT)["rooms"],38)
        g=game("main")
        seen={"street"}
        while True:
            before=len(seen)
            seen.update([g.things[e["pair"]]["room"] for e in g.things.values() if e["kind"]=="door" and e["room"] in seen])
            if before==len(seen):
                break
        self.assertSetEqual(seen,set(g.rooms))
        # Every pair of exits can be reached from the same connected floor.
        p=g.player("p1")
        for key in g.rooms:
            exits=[e for e in g.here(key) if e["kind"]=="door"]
            self.assertTrue(exits,key)
            p["room"]=key
            p["at"]=g.free_at(key,exits[0]["at"],exclude="p1",adjacent=True)
            for door in exits:
                with self.subTest(door=door["id"]):
                    g.path(p,near=door)

    def test_opening(self):
        g=game("main")
        self.assertEqual(30,next(e["feet"] for e in g.view("p1")["here"] if e["id"]=="rose"))
        g.dice=draws()
        act(g,"flame","rose",confirm=True)
        self.assertEqual(g.s["clock"],6)
        self.assertFalse(any(e["id"] in ("rose","thorn") for e in g.view("p1")["here"]))
        for door in ["street_porch","porch_foyer","foyer_hall","hall_kitchen"]:
            if door=="foyer_hall":
                act(g,"take","elder")
            act(g,"open",door)
            act(g,"enter",door)
        act(g,"open","pantry")
        act(g,"take","apple")
        act(g,"custom","bench",key="feed")
        self.assertEqual(g.things["elder"]["owner"],"p1")
        self.assertTrue(g.s["flags"]["fed"])
        act(g,"equip","elder")
        act(g,"drop","elder")
        self.assertFalse(g.player("p1")["equip"])
        self.assertEqual(g.things["elder"]["at"],g.player("p1")["at"])
        act(g,"take","elder")
        self.assertNotIn("at",g.things["elder"])

    def test_separate_knowledge(self):
        g=game(players=2)
        self.assertNotIn("虹膜",dumps(g.view("p1")))
        g.dice=draws(17,18,1,1,2,2,1,1)
        act(g,"inspect","mirror")
        self.assertIn("虹膜",dumps(g.view("p1")))
        self.assertNotIn("虹膜",dumps(g.view("p2")))
        act(g,"inspect","mirror",pid="p2")
        self.assertNotIn("虹膜",dumps(g.view("p2")))
        g.dice=draws()
        act(g,"inspect","mirror",pid="p2")
        self.assertNotIn("虹膜",dumps(g.view("p2")))
        self.assertNotIn("secret",dumps(g.view("p2")))
        act(g,"light")
        g.dice=draws(20,20)
        act(g,"inspect","mirror",pid="p2")
        self.assertIn("虹膜",dumps(g.view("p2")))
        self.assertIn("bedroom_attic",dumps(g.view("p2")))
        g.apply_ops([dict(op="recall",to="p2",id="mirror")])
        g.dice=draws(1,1)
        act(g,"inspect","mirror",pid="p2")
        def mirror_variant(pid):
            return next(e for e in g.view(pid)["here"] if e["id"]=="mirror").get("variant")
        self.assertFalse(mirror_variant("p2"))
        self.assertEqual(mirror_variant("p1"),"carved")
        self.assertNotIn("bedroom_attic",[e["id"] for e in g.view("p2")["here"]])

    def test_allies_can_pass_but_not_stack(self):
        g=game(players=4)
        p=g.player("p1")
        self.assertRaises(RuleError,g.path,p,g.player("p2")["at"])
        route=g.preview("p1",{"target":"wardrobe"})
        self.assertTrue(route["ok"])
        act(g,"open","wardrobe")
        self.assertTrue(g.things["wardrobe"]["open"])
        self.assertEqual(len({tuple(q["at"]) for q in g.party()}),4)
        self.assertEqual(walk({"size":[3,1]},set(),[0,0],[[2,0]],crowded={(1,0)}),[[1,0],[2,0]])
        self.assertEqual(g.path_costs(p,[g.player("p2")["at"],[4,3]]),[10,5])

    def test_gaze_does_not_walk_or_probe_for_seams(self):
        g=game("reprise")
        p=g.player("p1")
        old=p["at"][:]
        g.dice=draws(20,20)
        self.assertEqual(g.preview("p1",dict(verb="gaze",target="mirror"))["path"],[])
        act(g,"gaze","mirror")
        self.assertEqual(p["at"],old)
        self.assertEqual(g.s["clock"],16*60+3)
        self.assertEqual(p["observed"]["mirror"]["variant"],"carved")
        self.assertNotIn("draft",p["known"])
        self.assertNotIn("bedroom_attic",p["known"])
        self.assertNotIn("搭扣",dumps(g.view("p1")))
        g.dice=draws()
        act(g,"gaze","mirror")
        g.dice=draws(20,20)
        act(g,"inspect","mirror")
        self.assertNotEqual(p["at"],old)
        self.assertIn("bedroom_attic",p["known"])

    def test_carved_details_only_in_observer_projection(self):
        for target,variant in (("panel","masks"),("shelf","hinge"),("upper_music","grip"),
                               ("frieze","flee"),("ivory","bones")):
            with self.subTest(target=target):
                g=game(players=2)
                e=g.things[target]
                for p in g.party():
                    p.update(room=e["room"],at=g.free_at(e["room"],e["at"],adjacent=True),visited=[e["room"]])
                def detail(pid):
                    return next(v for v in g.view(pid)["here"] if v["id"]==target)
                self.assertNotIn("variant",detail("p1"))
                g.dice=Dice(lambda n:n)
                act(g,"inspect",target)
                g.dice=Dice(lambda n:1)
                act(g,"inspect",target,pid="p2")
                self.assertEqual(detail("p1")["variant"],variant)
                self.assertNotIn("variant",detail("p2"))

    def test_shelf_slots_ignore_hidden_items(self):
        g=game()
        e=g.things["locker"]
        g.player("p1").update(room="hunt",at=[5,5],visited=["hunt"])
        e["locked"]=False
        g.things["bow1"]["hidden"]=True
        act(g,"open","locker")
        def slots():
            return [e["shelf_index"] for e in g.view("p1")["here"] if e.get("parent")=="locker"]
        self.assertEqual(slots(),[0,1,2])
        act(g,"take","bow0")
        self.assertEqual(slots(),[0,1])
        self.assertFalse(any("shelf_index" in e for e in g.view("p1")["bag"]))
        act(g,"close","locker")
        self.assertFalse(slots())
        act(g,"open","locker")
        self.assertEqual(slots(),[0,1])

    def test_fire(self):
        g=game("gallery")
        act(g,"ignite","family",confirm=True)
        self.assertEqual(g.things["family"]["fire"],1)
        g.advance(62)
        self.assertEqual(g.things["family"]["fire"],2)
        act(g,"douse","family")
        self.assertFalse(g.things["p1_g1"].get("empty"))
        respond(g,"cancel")
        self.assertFalse(g.things["p1_g1"].get("empty"))
        act(g,"douse","family")
        g.dice=draws(18)
        respond(g)
        self.assertTrue(g.things["p1_g1"]["empty"])
        self.assertFalse(g.things["family"]["fire"])
        g.advance(61)
        self.assertFalse(g.things["family"]["fire"])
        act(g,"ignite","family",confirm=True)
        self.assertRaises(RuleError,act,g,"douse","family")

    def test_doorway_slice(self):
        g=game(players=2)
        key="bedroom_nursery"
        p=g.player("p1")
        p["at"]=[6,1]
        p2=g.player("p2")
        p2["at"]=[4,4]
        def sight(pid="p1"):
            return next(e for e in g.view(pid)["here"] if e["id"]==key).get("outlook")
        self.assertIsNone(sight())
        copied=p["visited"][:]
        g.dice=Dice(lambda n:10)
        p2["display"]={"nursery":False}
        act(g,"open",key)
        self.assertIsNone(sight("p2"))
        p2["display"]={}
        self.assertTrue(sight("p2"))
        self.assertNotIn("婴儿床",dumps(g.view("p2")["events"]))
        self.assertIn("10 尺处的婴儿床",dumps(g.view("p1")["events"]))
        self.assertEqual(p["visited"],copied)
        self.assertEqual(p["room"],"bedroom")
        self.assertEqual(len(sight()["objects"]),1)
        obj=sight()["objects"][0]
        self.assertEqual((obj["name"],obj["feet"],obj["right"]),("婴儿床",10,0))
        self.assertFalse({"id","actions","detail","room","clues","on"}.intersection(obj))
        g.things["cradle"]["hidden"]=True
        self.assertFalse(sight()["objects"])
        g.things["cradle"]["hidden"]=False
        g.apply_ops([dict(op="zone",id="mist",room="nursery",kind="fog",radius=5,at=[2,2])])
        self.assertTrue(sight()["objects"])
        p["display"]={"cradle":False}
        self.assertFalse(sight()["objects"])
        p["display"]={}
        g.apply_ops([dict(op="unzone",id="mist"),dict(op="zone",id="smoke",room="bedroom",kind="fog",radius=5,at=[6,0])])
        self.assertTrue(sight())
        g.apply_ops([dict(op="unzone",id="smoke"),dict(op="edit",id=key,set=dict(sight=0))])
        self.assertIsNone(sight())

    def test_party(self):
        g=game(players=2)
        act(g,"give","elder",to="p2")
        self.assertFalse(any(e["id"]=="elder" for e in g.view("p1")["bag"]))
        self.assertTrue(any(e["id"]=="elder" for e in g.view("p2")["bag"]))
        act(g,"rest",kind="short")
        self.assertTrue(g.s["vote"])
        act(g,"vote",pid="p2",ticket=g.s["vote"]["id"],yes=True)
        self.assertFalse(g.s["vote"])
        self.assertGreater(g.s["clock"],3600)
        act(g,"chat",channel="team",text="队内商量要不要离开")
        self.assertFalse(g.s["inbox"])
        act(g,"enter","bedroom_landing",pid="p2")
        act(g,"chat",channel="say",text="只给屋里的人听")
        self.assertNotIn("只给屋里的人听",dumps(g.view("p2")))
        self.assertNotIn("队内商量",dumps(context(g,g.s["inbox"][0])))

    def test_douse_is_atomic_for_two_players(self):
        g=game("gallery",players=2)
        act(g,"ignite","family",confirm=True)
        g.advance(60)
        act(g,"douse","family")
        act(g,"douse","family",pid="p2")
        g.dice=draws(20)
        respond(g,pid="p2")
        self.assertRaises(RuleError,respond,g)
        self.assertTrue(g.things["p2_g1"]["empty"])
        self.assertFalse(g.things["p1_g1"].get("empty"))

    def test_withdraw_rest(self):
        g=game("gallery",players=2)
        act(g,"rest",kind="short")
        act(g,"ignite","family",pid="p2",confirm=True)
        act(g,"vote",ticket=g.s["vote"]["id"],yes=False)
        self.assertFalse(g.s["vote"])

    def test_custom_check(self):
        g=game()
        g.apply_ops([dict(op="check",to="p1",expr="1d20+1",label="空翻",dc=15,
                      fail_ops=[dict(op="stat",id="$actor",set=dict(prone=True))])])
        self.assertFalse(g.player("p1")["prone"])
        g.dice=draws(11)
        respond(g)
        self.assertTrue(g.player("p1")["prone"])
        act(g,"stand")
        g.apply_ops([dict(op="offer",to="p1",label="试着踹门",ops=[dict(op="effect",id="p1",key="noise",value=True)])])
        respond(g,"cancel")
        self.assertFalse(g.player("p1")["effects"])

class Battle(unittest.TestCase):
    def start(self,dice=(),players=1):
        g=game(players=players)
        g.dice=draws(2,19,*dice)
        act(g,"open","bedroom_nursery")
        self.assertIn("initiative",dumps(g.s["pending"]))
        respond(g)
        return g

    def test_timing(self):
        g=self.start([14],2)
        self.assertFalse(g.s["fights"]["bedroom"]["active"])
        respond(g,pid="p2")
        self.assertEqual("p1",g.s["fights"]["bedroom"]["active"])
        self.assertRaises(RuleError,act,g,"attack","shade",pid="p2",confirm=True)
        act(g,"equip","elder")
        self.assertRaises(RuleError,act,g,"flame","shade",confirm=True)
        act(g,"drop","elder")
        g.dice=draws(10,8)
        act(g,"flame","shade",confirm=True)
        self.assertEqual(g.things["shade"]["hp"],14)
        self.assertRaises(RuleError,act,g,"flame","shade",confirm=True)
        act(g,"end")
        self.assertEqual("p2",g.s["fights"]["bedroom"]["active"])

    def test_natural20_stand_die(self):
        g=self.start()
        p=g.player("p1")
        p["hp"]=4
        g.dice=draws(16,2,2,3,1,6,20,10,8,15,2,6,2)
        act(g,"end")
        self.assertEqual(g.s["pending"]["p1"]["kind"],"drain")
        respond(g)
        self.assertEqual(p["maximum"],3)
        self.assertEqual(g.s["pending"]["p1"]["kind"],"death")
        respond(g)
        self.assertEqual(p["saves"],[0,1])
        respond(g)
        self.assertEqual((p["saves"],p["hp"],p["prone"]),([0,0],1,True))
        act(g,"stand")
        self.assertEqual(p["turn"]["move"],15)
        act(g,"flame","shade",confirm=True)
        act(g,"end")
        self.assertTrue(g.s["ended"] and p["dead"])
        self.assertFalse(g.s["pending"])

    def test_wrath(self):
        g=self.start((16,1,1,1,20,1,4,4))
        act(g,"end")
        respond(g)
        self.assertEqual(g.s["pending"]["p1"]["kind"],"wrath")
        respond(g,"thunder")
        self.assertEqual(g.things["shade"]["hp"],18)
        self.assertEqual(g.player("p1")["wrath"],2)
        self.assertTrue(g.player("p1")["turn"]["react"])

    def test_move_risk(self):
        g=self.start()
        path=g.preview("p1",dict(at=[4,3]))
        self.assertTrue(path["danger"])
        self.assertRaises(RuleError,act,g,"move",at=[4,3])
        act(g,"disengage")
        self.assertFalse(g.preview("p1",dict(at=[4,3]))["danger"])
        act(g,"move",at=[4,3])

    def test_armor_interrupts(self):
        g=game("gallery")
        act(g,"enter","upper_landing")
        act(g,"approach","black")
        self.assertEqual(g.s["pending"]["p1"]["kind"],"initiative")
        self.assertEqual(g.things["black"]["kind"],"foe")

    def test_interrupt_pending_and_external_damage(self):
        g=self.start((15,),2)
        respond(g,pid="p2")
        act(g,"consult",intent=dict(verb="equip",target="elder"))
        g.apply_ops([dict(op="effect",id="p1",key="damage",value=10)])
        self.assertEqual(g.s["inbox"][-1]["state"],"withdrawn")
        self.assertEqual(g.s["fights"]["bedroom"]["active"],"p2")
        g.dice=draws(1)
        act(g,"end",pid="p2")
        self.assertEqual(g.s["pending"]["p1"]["kind"],"death")
        g.apply_ops([dict(op="effect",id="p1",key="heal",value=4)])
        self.assertFalse(g.s["pending"])
        self.assertTrue(g.player("p1")["prone"])
        act(g,"stand")

    def test_finish_policy_changes_tactics(self):
        g=self.start((15,),2)
        respond(g,pid="p2")
        g.apply_ops([dict(op="tactic",id="shade",strategy="finish"),dict(op="effect",id="p1",key="damage",value=10)])
        g.dice=draws(14,18,1,1,1,1,1,1,20)
        act(g,"end",pid="p2")
        self.assertEqual(g.player("p1")["saves"],[0,2])
        self.assertEqual(g.s["pending"]["p1"]["kind"],"drain")
        respond(g)
        self.assertEqual(g.s["pending"]["p1"]["kind"],"death")

class Persistence(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.table=Table(Path(tmp.name)/"table.sqlite")
        self.table.create(load_module(DEFAULT,"bedroom"))
        self.token=self.table.invite()
        self.table.join(self.token)

    def test_replay_and_rollback(self):
        t=self.table
        t.dice=draws(4,20)
        c=dict(verb="roll",expr="1d20+3",mode=1)
        a=t.act(self.token,"abc0123",c)
        b=Table(t.path,draws()).act(self.token,"abc0123",c)
        self.assertEqual(a["receipt"]["dice"],b["receipt"]["dice"])
        self.assertTrue(b["receipt"]["replayed"])
        before=t.state()
        self.assertRaises(RuleError,t.direct,[dict(op="remove",id="mirror"),dict(op="remove",id="p1")])
        self.assertEqual(before,t.state())
        self.assertRaises(RuleError,t.act,self.token,"stale-0",{"verb":"open","target":"wardrobe"},rev=0)
        self.assertEqual(before,t.state())
        self.assertRaises(RuleError,t.view,"abcdefgh")
        self.assertEqual(t.join(self.token)["me"]["id"],"p1")
        self.assertEqual(1,len(t.state()["players"]))
        dst=t.path.with_name("backup.sqlite")
        t.export(dst)
        self.assertEqual(Table(dst).state(),t.state())

    def test_race(self):
        t=self.table
        second=t.invite()
        t.join(second,role=1)
        t.act(self.token,"putdown",dict(verb="drop",target="elder"))
        def race(token):
            try:
                t.act(token,"pickup",dict(verb="take",target="elder"))
                return True
            except RuleError:
                return False
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(1,sum(pool.map(race,[self.token,second])))
        self.assertIn(t.state()["things"]["elder"]["owner"],["p1","p2"])
        self.assertEqual(t.state()["seq"],len(t.history()))

    def test_bridge(self):
        t=self.table
        req=t.act(self.token,"question",dict(verb="chat",text="我想后空翻。"))["receipt"]["request"]
        bad=lambda data:{"reply":"修改结果","ops_json":'[{"op":"remove","id":"mirror"}]'}
        self.assertRaises(RuleError,dispatch,t,req,bad)
        self.assertEqual(t.state()["inbox"][0]["state"],"open")
        check=dict(op="check",label="体操",expr="1d20+1",mode=0,dc=15,success="站稳了。",failure="跌坐在地。")
        dispatch(t,req,lambda data:dict(reply="请投骰。",ops_json=dumps([check])))
        view=t.view(self.token)
        self.assertEqual(view["waiting"],0)
        self.assertEqual(view["ticket"]["kind"],"check")
        self.assertNotIn("跌坐",dumps(view))
        t.dice=draws(11)
        t.act(self.token,"answer1",dict(verb="answer",choice="roll",ticket=view["ticket"]["id"]))
        self.assertIn("跌坐",dumps(t.view(self.token)))

    def test_tools(self):
        t=self.table
        e=dict(id="twig",name="树枝",room="bedroom",at=[3,2],model="relic",kind="item")
        t.direct([dict(op="spawn",entity=e),dict(op="attach",id="twig",to="p1",socket="hand")])
        t.act(self.token,"moved1",dict(verb="move",at=[4,2]))
        self.assertEqual(t.state()["things"]["twig"]["at"],[4,2])
        t.direct([dict(op="detach",id="twig",room="bedroom",at=[5,2]),dict(op="remove",id="twig")])
        self.assertNotIn("twig",dumps(t.view(self.token)["here"]))
        self.assertTrue(rpc(t,dict(method="tools/list",id=5))["result"]["tools"])
        r=rpc(t,dict(method="tools/call",id=6,params=dict(name="vesper_view",arguments={"player":"p1"})))
        self.assertFalse(r["result"]["isError"])
        self.assertNotIn("虹膜",r["result"]["content"][0]["text"])

if __name__=="__main__":
    unittest.main()
