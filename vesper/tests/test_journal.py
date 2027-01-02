"""Journal actions use only the authenticated seat's delivered speech."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from server.agent_context import Library, history
from server.game import Game
from server.primitives import RuleError
from server.routing import scene
from server.store import Table, dumps
from server.world import load_module
from tools.black_road import MODULE


class Journal(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.t=Table(Path(tmp.name)/"table.sqlite")
        self.t.create(load_module(MODULE,"ridge"))
        self.a,self.b,self.c=[self.t.invite() for _ in range(3)]
        for i,token in enumerate((self.a,self.b,self.c)):
            self.t.join(token,role=i)
        self.t.declare(self.a,"declare-a","观察车轮")
        self.t.direct([dict(op="journal",to="p1",text="轮辐上有刻痕。")])
        self.ids=[e["n"] for e in self.t.dialogue(self.a)[-2:]]
        with patch("server.agent_context.BOOKS",{}):
            self.lib=Library(self.t)

    def test_delivery_order_author_idempotence_and_audience(self):
        before=self.t.state()
        uid="share-a"
        args=(self.a,uid,self.ids[::-1],["p2"])
        self.assertEqual(self.t.share_journal(*args)["shared"],2)
        self.assertTrue(self.t.share_journal(*args)["replayed"])
        with self.assertRaises(RuleError):
            self.t.share_journal(self.a,uid,self.ids,"team")
        after=self.t.state()
        self.assertEqual(after["world_rev"],before["world_rev"])
        self.assertEqual(after["inbox"],before["inbox"])
        self.assertEqual(after["seq"],before["seq"]+2)
        rows=self.t.dialogue(self.b)[-2:]
        self.assertEqual([e["text"] for e in rows],["观察车轮","轮辐上有刻痕。"])
        self.assertEqual([e["speaker"] for e in rows],["player","dm"])
        self.assertEqual(rows[0]["name"],before["things"]["p1"]["name"])
        self.assertTrue(all(e["shared_by"]=="p1" and "to" not in e for e in rows))
        for token in (self.a,self.c):
            self.assertFalse(any("shared_by" in e for e in self.t.view(token)["dialogue"]))
        self.t.share_journal(self.b,"share-b",[rows[-1]["n"]],"team")
        for token in (self.a,self.c):
            self.assertEqual(self.t.dialogue(token)[-1]["shared_by"],"p2")
        self.assertEqual(self.t.dialogue(self.b)[-2:],rows)

    def test_reject_guessed_events_non_speech_and_invalid_targets_atomically(self):
        with self.t.db(True) as db:
            g=self.t._game(db)
            g.log("secret","gm","dm")
            g.log("hidden","p1","dm",internal=True)
            g.log("dice","p1","roll")
            g.log("other","p2","dm")
            self.t._commit(db,g,"gm","make-events",{})
        rev=self.t.state()["rev"]
        for ids in ([],[True],[1.2],[self.ids[0]]*2,[999999],*[[self.ids[0],e["n"]] for e in g.events]):
            with self.assertRaises(RuleError):
                self.t.share_journal(self.a,"share-bad",ids,["p3"])
            with self.assertRaises(RuleError):
                self.t.notebook(self.a,dict(uid="notes-bad",ids=ids))
        for to in ([],["p2","p2"],["p1"],["gm"],["p9"],"scene",["p2",{}]):
            with self.assertRaises(RuleError):
                self.t.share_journal(self.a,"share-bad",self.ids,to)
        self.assertEqual(self.t.state()["rev"],rev)
        self.assertEqual(self.t.notebook(self.a,{}),dict(version=0,text=""))

    def test_new_shares_survive_cache_eviction_reopen_and_request_retry(self):
        t=self.t
        t.share_journal(self.a,"share-1",self.ids,["p2"])
        with t.db(True) as db:
            g=t._game(db)
            for i in range(501):
                g.log(str(i),"p2","dm")
            t._commit(db,g,"gm","many-more",{})
        t=Table(t.path)
        t.declare(self.b,"declare-b","跟进")
        t.share_journal(self.a,"share-2",self.ids[:1],"team")
        t.declare(self.b,"declare-b","跟进")
        t.declare(self.b,"declare-b2","再跟进")
        t.declare(self.c,"declare-c","第三席")
        g=Game(t.state())
        first,second,third=g.s["inbox"][-3:]
        for q,expected in ((first,self.ids),(second,self.ids[:1]),(third,self.ids[:1]),(first,self.ids)):
            routed=scene(g,q,t)
            packet=json.loads(self.lib.now(g,dict(q,dispatch=dict(scheduled=True))))
            self.lib.context.accept()
            self.assertEqual(routed["shared"],packet["shared"])
            self.assertEqual([e["forward_of"] for e in packet["shared"]],expected)
            self.assertTrue(all(e["n"]<q["event"] for e in packet["shared"]))
            self.assertFalse(any(e.get("shared_by") for e in packet["recent"]))
        self.assertEqual(len([e for e in history(t,player="p3") if e.get("shared_by")]),1)

    def test_roll_and_oversized_batches_have_a_paged_history_pointer(self):
        t=self.t
        events=t.direct([dict(op="journal",to="p1",text="线"*3990+str(i)) for i in range(10)])["events"]
        t.share_journal(self.a,"big-share",[e["n"] for e in events],"team")
        t.direct([dict(op="check",to="p2",label="察觉",expr="1d20")])
        v=t.view(self.b)
        t.roll_check(self.b,"roll-now",v["rev"],v["ticket"]["id"])
        g=Game(t.state())
        q=g.s["inbox"][-1]
        p=json.loads(self.lib.now(g,q))
        self.assertLess(len(p["shared"]),10)
        earlier={k:v for k,v in p["shared_earlier"].items() if k!="source"}
        self.assertEqual(len(history(t,**earlier))+len(p["shared"]),10)
        self.assertIn("check",q)

    def test_notes_persist_but_never_enter_views_history_dm_or_agent(self):
        t=self.t
        before=t.state()
        original="  私人猜测\n下一步 \n"
        note=t.notebook(self.a,dict(version=0,text=original))
        self.assertEqual(note,dict(text=original,version=1))
        add=dict(ids=self.ids[::-1],uid="note-add")
        note=t.notebook(self.a,add)
        self.assertTrue(note["text"].startswith(original))
        self.assertTrue(note["text"].endswith("【DM】\n轮辐上有刻痕。"))
        self.assertEqual(t.notebook(self.a,add),note)
        self.assertEqual(Table(t.path).notebook(self.a,{}),note)
        self.assertEqual(t.notebook(self.b,{}),dict(text="",version=0))
        for data in (dict(version=1,text="覆盖"),dict(version=2,text="0"*120001),
                     dict(version=2,text="跨席",player="p2")):
            with self.assertRaises(RuleError):
                t.notebook(self.a,data)
        self.assertEqual(before,t.state())
        g=Game(before)
        self.assertNotIn("私人猜测",self.lib.now(g,g.declare("p1","出发")))
        self.assertNotIn("私人猜测",dumps([t.view(self.a),t.view(self.b),history(t)]))
        self.assertEqual(t.notebook(self.a,dict(version=2,text="")),dict(version=3,text=""))
