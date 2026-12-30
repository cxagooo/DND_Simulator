"""Continuous movement uses the same per-seat geometry for previews and execution."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from server import layout
from server.director import validate_world
from tools.replay.game import Game
from server.store import DEFAULT, Table
from server.world import load_module
from tools.replay.bridge import context,rule_command
from server.primitives import RuleError, dist, Dice

def game(start="foyer"):
    g=Game(load_module(DEFAULT,start),Dice(lambda faces:faces))
    g.add_player(role=0)
    return g

def act(g,verb,target=None,**kwargs):
    g.act("p1",dict(verb=verb,**({"target":target} if target else {}),**kwargs))

class Floor(unittest.TestCase):
    def test_all_82_directions_have_clear_continuous_landings(self):
        g=game()
        p=g.player("p1")
        levels,origins,paths=layout.geometry(g)
        self.assertEqual((len(origins),len(set(levels.values())),len(paths)),(42,6,82))
        taken=set()
        for name,room in g.rooms.items():
            w,h=room["size"]
            for x in range(w):
                for z in range(h):
                    if [x,z] not in room.get("void",[]):
                        cell=(levels[name],*layout.add(origins[name],[x,z]))
                        self.assertNotIn(cell,taken,name)
                        taken.add(cell)
        for key,way in paths.items():
            with self.subTest(door=key):
                door=g.things[key]
                twin=g.things[door["pair"]]
                a,b=door["room"],twin["room"]
                self.assertEqual(levels[a],levels[b])
                self.assertEqual(paths[twin["id"]],way[::-1])
                self.assertEqual(way[0],layout.add(origins[a],door["at"]))
                self.assertEqual(way[1],layout.add(way[0],layout.NORMAL[door["wall"]]))
                for (x,z),(u,v) in zip(way,way[1:]):
                    self.assertEqual(abs(x-u)+abs(z-v),1)
                if key<twin["id"]:
                    for xy in way[1:-1]:
                        cell=(levels[a],*xy)
                        self.assertNotIn(cell,taken)
                        taken.add(cell)
                p.update(room=a,visited=[a],known=[key],at=g.landing(door))
                door["open"]=twin["open"]=True
                dest=g.landing(twin)
                trace=g.preview("p1",dict(at=dest,room=b))
                self.assertEqual(trace["map_path"],way+[layout.add(origins[b],dest)])
                self.assertEqual(trace["cost"],len(trace["map_path"])*5)
                trial=Game(deepcopy(g.s),g.dice)
                before=next(l for l in layout.connected(trial,trial.player("p1"))[1] if l["door"]==key)
                act(trial,"move",room=b,at=dest)
                validate_world(trial.s)
                self.assertEqual(trial.player("p1")["room"],b)
                self.assertEqual(trial.player("p1")["at"],dest)
                self.assertEqual([c for e in trial.events for c in e.get("map_path",[])],trace["map_path"])
                reverse=next((l for l in layout.connected(trial,trial.player("p1"))[1]
                              if l["door"]==twin["id"]),None)
                if reverse:
                    self.assertEqual(before["fixture"],reverse["fixture"])
                door["open"]=twin["open"]=False

    def test_open_door_reveals_only_public_pieces_and_hides_again(self):
        g=game()
        p=g.player("p1")
        plan=lambda:g.view("p1")["floorplan"]
        self.assertEqual([r["id"] for r in plan()["rooms"]],["foyer"])
        g.things["panel"]["hidden"]=True
        g.things["hearth"]["concealed"]=True
        act(g,"open","foyer_hall")
        layout_now=plan()
        self.assertEqual(p["visited"],["foyer"])
        self.assertEqual([r["id"] for r in layout_now["rooms"]],["foyer","hall"])
        other={e["id"]:e for e in layout_now["others"]}
        self.assertNotIn("panel",other)
        self.assertNotIn("hearth",other)
        self.assertNotIn("hall_foyer",other)
        self.assertIn("hanger",other)
        self.assertFalse(any("detail" in q or "close_parts" in q or "commands" in q or "outlook" in q for q in other.values()))
        with self.assertRaises(RuleError):
            act(g,"inspect","panel")
        self.assertEqual(p["room"],"foyer")
        act(g,"close","foyer_hall")
        self.assertEqual(plan()["others"],[])
        self.assertRaises(RuleError,g.preview,"p1",dict(at=[4,5],room="hall"))
        self.assertRaises(RuleError,act,g,"move",room="hall",at=[4,5])

    def test_click_after_open_is_text_first_and_preview_matches_motion(self):
        g=game()
        act(g,"open","foyer_hall")
        plan=g.view("p1")["floorplan"]
        target=dict(verb="move",room="hall",at=[4,5])
        before=deepcopy(g.s)
        preview=g.preview("p1",target)
        self.assertEqual(g.s,before)
        q=g.declare("p1","岚舟走到红石大厅的第 5 列第 6 行。")
        self.assertEqual(g.player("p1")["room"],"foyer")
        options=context(g,q)
        self.assertNotIn("floorplan",options["player"])
        self.assertEqual([r["id"] for r in options["player"]["connected"]],["hall"])
        self.assertRaises(RuleError,rule_command,g,q,dict(target,room="kitchen"))
        self.assertRaises(RuleError,rule_command,g,q,dict(target,at=[999,999]))
        n=len(g.events)
        g.ruling(q["id"],rule_command(g,q,target))
        self.assertEqual(preview["map_path"],[xy for e in g.events[n:] for xy in e.get("map_path",[])])
        self.assertEqual(g.player("p1")["at"],[4,5])
        self.assertEqual(g.player("p1")["room"],"hall")
        self.assertEqual(plan["links"][0]["cells"][::-1],g.view("p1")["floorplan"]["links"][0]["cells"])
        self.assertEqual(q["channel"],"outcome")

    def test_remote_interaction_and_multiple_rooms(self):
        g=game()
        act(g,"open","foyer_hall")
        act(g,"open","hall_kitchen")
        self.assertEqual(g.player("p1")["room"],"hall")
        hall=lambda:next(r for r in g.view("p1")["floorplan"]["rooms"] if r["id"]=="hall")
        self.assertEqual(hall()["corners"],{"N":[0,2]})
        act(g,"move",room="kitchen",at=[3,4])
        self.assertEqual(g.player("p1")["room"],"kitchen")
        self.assertEqual(hall()["corners"],{"N":[0,2]})
        target=dict(at=[2,3],room="foyer")
        path=g.preview("p1",target)["map_path"]
        self.assertTrue(all(dist(a,b)==5 for a,b in zip(path,path[1:])))
        n=len(g.events)
        act(g,"move",**target)
        self.assertEqual(path,[c for e in g.events[n:] for c in e.get("map_path",[])])
        self.assertEqual(g.player("p1")["at"],[2,3])
        self.assertEqual(g.player("p1")["room"],"foyer")

    def test_observer_sees_same_path_without_unrelated_speech_or_checks(self):
        g=game()
        g.add_player(role=1)
        g.add_player(role=2)
        g.add_player(role=3)
        act(g,"open","foyer_hall")
        g.player("p2").update(room="hall",visited=["hall"],at=[3,3])
        g.player("p3").update(room="upper",visited=["upper"],at=[3,3])
        start=g.s["seq"]
        g.log("个人暗号","foyer","player",actor="p1")
        act(g,"move",room="hall",at=[5,3])
        def events(who):
            return [e for e in g.view(who)["events"] if e["n"]>start]
        def steps(who):
            return [cell for e in events(who) for cell in e.get("map_path",[])]
        self.assertTrue(steps("p1"))
        self.assertEqual(steps("p1"),steps("p2"))
        self.assertEqual(steps("p1"),steps("p4"))
        self.assertFalse(steps("p3"))
        self.assertNotIn("个人暗号",str(g.view("p2")))
        motions=[e for e in events("p2") if e["kind"]=="motion"]
        self.assertTrue(motions)
        for e in motions:
            self.assertEqual(e["text"],"")
            self.assertEqual(set(e),{"n","t","kind","actor","map_path","level","text"})
        act(g,"close","hall_foyer")
        start=g.s["seq"]
        act(g,"move",room="hall",at=[2,4])
        self.assertTrue(steps("p2"))
        self.assertFalse(steps("p4"))

    def test_different_floor_is_never_click_through(self):
        g=game()
        act(g,"open","foyer_hall")
        act(g,"enter","foyer_hall")
        self.assertNotIn("upper",[r["id"] for r in g.view("p1")["floorplan"]["rooms"]])
        self.assertRaises(RuleError,g.preview,"p1",dict(room="upper",at=[2,3]))
        act(g,"enter","hall_upper")
        self.assertEqual(g.view("p1")["floorplan"]["level"],"upper")

    def test_host_can_place_or_autoalign_new_rooms(self):
        for custom in (True,False):
            with self.subTest(explicit_origin=custom):
                g=game()
                annex=dict(id="annex",name="侧厅",size=[4,4],floor="一层",intro="长桌上有火漆。")
                if custom:
                    annex["origin"]=[7,14]
                doors=[("foyer","annex","W",[0,3]),("annex","foyer","E",[3,2])]
                g.apply_ops([dict(op="room",area=annex),*[
                    dict(op="spawn",entity=dict(id=f"{a}_{b}",name="窄门",room=a,wall=side,
                                                kind="door",model="door",open=True,at=xy))
                    for a,b,side,xy in doors],dict(op="link",id="foyer_annex",other="annex_foyer")],g.player("p1"))
                validate_world(g.s)
                snap=layout.host_layout(g,"annex")
                self.assertEqual(snap["level"],"house")
                self.assertEqual(snap["origin"],[7 if custom else 8,14])
                self.assertEqual(snap["passages"]["annex_foyer"],[[10,16],[11,16],[12,16]][0 if custom else 1:])
                act(g,"move",room="annex",at=[2,2])
                self.assertEqual(g.player("p1")["room"],"annex")
                g.rooms["annex"].update(origin=[12,13])
                self.assertRaisesRegex(RuleError,"重叠",validate_world,g.s)
                g.rooms["annex"].update(origin=[2,1],map_level="new_floor")
                validate_world(g.s)
                self.assertEqual(layout.host_layout(g,"annex")["passages"],{})
                g.rooms["annex"].update(origin=[-2,-7])
                validate_world(g.s)
                self.assertEqual(layout.host_layout(g,"annex")["origin"],[-2,-7])

    def test_guide_unavailable_does_not_veto_direct_placement(self):
        with TemporaryDirectory() as base:
            t=Table(Path(base)/"table.sqlite")
            t.create(load_module(DEFAULT,"foyer"))
            seat=t.invite()
            t.join(seat)
            t.direct([dict(op="edit",id="foyer_hall",set=dict(open=True))])
            before=t.state()
            blocked=dict(verb="move",room="hall",at=[7,4])
            self.assertIsNone(t.preview(seat,blocked)["cost"])
            self.assertEqual(t.state(),before)
            t.direct([dict(op="relocate",id="p1",room="hall",at=[7,4])])
            self.assertEqual(t.view(seat)["me"]["at"],[7,4])
            before=t.state()
            self.assertRaisesRegex(RuleError,"过道",t.direct,[
                dict(op="room",area=dict(id="wall",name="夹间",floor="一层",intro="空房。",
                                         size=[3,3],origin=[18,1]))])
            self.assertEqual(t.state(),before)

    def test_fog_is_a_marker_and_hidden_passage_stays_private(self):
        g=game()
        act(g,"open","foyer_hall")
        g.apply_ops([dict(op="zone",kind="fog",at=[4,7],radius=10,id="mist",room="hall")],g.player("p1"))
        self.assertTrue(g.view("p1")["floorplan"]["links"])
        g=game()
        g.player("p1").update(room="attic",visited=["attic"],at=[3,3])
        g.things["attic_helix"]["open"]=g.things["helix_attic"]["open"]=True
        self.assertNotIn("helix",layout.connected(g,g.player("p1"))[0])
