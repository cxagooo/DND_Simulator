"""Counted handoffs go through an ordinary private declaration and a DM transaction."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from server.agent import AgentWorker
from server.primitives import RuleError
from server.store import ROOT, Table, dumps
from server.world import load_module


ROAD=ROOT/"modules"/"black_road.json"
PROPOSAL="【物品转移】伊莲·渡灯想把以下物品交给米欧〔p2〕，请审核。\n标枪〔p1_g3〕 ×3、金币〔p1_g13〕 ×4"


def give(key,count,to="p2"):
    return dict(op="give",id=key,to=to,count=count)


class Transfer(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.table=Table(Path(tmp.name)/"table.sqlite")
        self.table.create(load_module(ROAD),module=json.loads(ROAD.read_text()))
        self.a,self.b=[self.table.invite() for _ in range(2)]
        for i,seat in enumerate((self.a,self.b)):
            self.table.join(seat,role=i)

    def test_one_reviewed_message_and_durable_balances(self):
        t=self.table
        t.direct([dict(op="loadout",id="p1",slots=dict(main="p1_g3"))])
        old=t.state()["things"]
        t.declare(self.a,"handoff-001",PROPOSAL)
        self.assertTrue(t.declare(self.a,"handoff-001",PROPOSAL)["receipt"]["replayed"])
        self.assertEqual(old,t.state()["things"])
        self.assertTrue(t.view(self.a)["me"]["transfer_pending"])
        self.assertFalse(t.view(self.b)["me"]["transfer_pending"])
        self.assertNotIn(PROPOSAL.splitlines()[0],dumps(t.view(self.b)))
        requests=[]
        class Host:
            def __init__(self,*args): pass
            def open(self,*args,**kwargs): return "offline"
            def turn(self,body,call,**kwargs):
                if not call:
                    return dumps(dict(route="roleplay",target="azam",reason="误判",audience="scene",at=[]))
                requests.append(json.loads(body.splitlines()[-1])["request"]["text"])
                call("vesper_reply",dict(text="米欧接过了标枪和金币。",audience="self",
                     ops=[give("p1_g3",3),give("p1_g13",4)]))
            def close(self): pass
        worker=AgentWorker(t,factory=Host)
        self.addCleanup(worker.close)
        worker.process(t.state()["inbox"][0])
        self.assertEqual(requests,[PROPOSAL])
        self.assertEqual([q["state"] for q in t.state()["inbox"]],["answered"])
        self.assertTrue(t.declare(self.a,"handoff-001",PROPOSAL)["receipt"]["replayed"])
        t=Table(t.path)
        me=t.view(self.a)["me"]
        self.assertFalse(me["transfer_pending"])
        self.assertEqual(me["loadout"]["main"],"p1_g3")
        things=t.state()["things"]
        self.assertEqual(things["p1_g3"]["count"],2)
        self.assertEqual(things["p1_g13"]["count"],6)
        self.assertEqual(things["p2_g8"]["count"],29)
        other=t.view(self.b)["bag"]
        spears=[e for e in other if e["name"]=="标枪"]
        self.assertEqual(len(spears),1)
        self.assertEqual(spears[0]["count"],3)
        self.assertFalse(spears[0]["held"])
        self.assertNotEqual(spears[0]["id"],"p1_g3")
        self.assertEqual(spears[0]["desc"],things["p1_g3"]["desc"])
        saved=json.loads((t.path.parent/"resources.json").read_text())
        self.assertIn(spears[0]["id"],[e["id"] for e in saved["players"]["p2"]["bag"]])

    def test_rejection_and_stale_transaction(self):
        t=self.table
        t.declare(self.a,"handoff-002",PROPOSAL)
        q=t.state()["inbox"][-1]
        t.direct([dict(op="edit",id="p1_g13",set={"count":3})])
        before=t.state()["things"]
        with self.assertRaises(RuleError):
            t.adjudicate(q["id"],[give("p1_g3",3),give("p1_g13",4)],step="all")
        self.assertEqual(t.state()["things"],before)
        t.direct([],reply=dict(id=q["id"],text="没能交到对方手上。"))
        self.assertFalse(t.view(self.a)["me"]["transfer_pending"])
        self.assertEqual(t.state()["things"],before)

    def test_whole_item_releases_slot_and_shortcut_validates(self):
        t=self.table
        t.direct([give("p1_g1",1)],actor="p1")
        self.assertFalse(t.view(self.a)["me"]["shield"])
        self.assertIn("p1_g1",[e["id"] for e in t.view(self.b)["bag"]])
        t.declare(self.a,"handoff-003",PROPOSAL)
        q=t.state()["inbox"][-1]
        cmd=dict(verb="give",target="p1_g3",to="azam",count=2)
        t.resolve(q["id"],cmd,step="spears")
        t.resolve(q["id"],cmd,step="spears")
        things=t.state()["things"]
        self.assertEqual(things["p1_g3"]["count"],3)
        self.assertEqual([e["count"] for e in things.values() if e.get("owner")=="azam" and e["name"]=="标枪"],[2])
        t.direct([dict(give("p1_g3",3),owner="p1")])
        self.assertEqual(t.state()["things"]["p1_g3"]["owner"],"p2")
        self.assertNotIn("p1_g3",[e["id"] for e in t.view(self.a)["bag"]])

    def test_no_overdraw_self_gift_or_foreign_inventory(self):
        t=self.table
        before=t.state()["things"]
        for op in [give("p1_g3",v) for v in [0,-1,2.5,True,None,"2",6]]+[
                give("p1_g0",2),give("p1_g6",1,"p1"),give("p2_g8",1,"p1"),
                give("p2_g8",1,"azam"),give("p1_g3",1,"p1_g4"),give("p1_g3",1,"missing")]:
            with self.subTest(op=op),self.assertRaises(RuleError):
                t.direct([op],actor="p1")
        self.assertEqual(t.state()["things"],before)

    def test_distinct_stack_metadata_and_container_contents(self):
        t=self.table
        t.direct([dict(op="edit",id="p1_g13",set=dict(secret="印记")),
                  dict(op="grant",to="p2",entity=dict(id="p1_g13_part1",name="旧物")),
                  give("p1_g13",3)],actor="p1")
        things=t.state()["things"]
        self.assertEqual(things["p2_g8"]["count"],25)
        self.assertEqual(things["p1_g13_part2"]["secret"],"印记")
        self.assertNotIn("印记",dumps(t.view(self.b)))
        t.direct([dict(op="store",id="p1_g5",to="p1_g6")])
        with self.assertRaises(RuleError):
            t.direct([give("p1_g6",1)],actor="p1")
