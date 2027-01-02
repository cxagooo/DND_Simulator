"""Context for the persistent host, using an isolated three-seat Black Road table."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from server.agent_context import Library
from server.agent_rpc import Codex
from server.game import Game
from server.store import Table, dumps
from server.world import load_module
from tools.black_road import MODULE


class HostContext(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.table = Table(Path(tmp.name)/"table.sqlite")
        self.table.create(load_module(MODULE, "ridge"), module=json.loads(MODULE.read_text()))
        self.tokens = [self.table.invite() for _ in range(3)]
        for role, token in enumerate(self.tokens):
            self.table.join(token, role=role)
        with patch("server.agent_context.BOOKS", {}):
            self.lib = Library(self.table)
        self.window = self.lib.context

    def packet(self, who="p1", *, accept=True):
        g = Game(self.table.state())
        packet = json.loads(self.lib.now(g, g.declare(who, "确认")))
        if accept:
            self.window.accept()
        return packet

    def test_current_ruling_is_complete_and_independent_of_client_view(self):
        self.packet()
        g = Game(self.table.state())
        g.apply_ops([dict(op="check", to="p1", label="察觉", expr="1d20+3", dc=15),
                     dict(op="track", order=["p1","azam"], active="azam", round=3),
                     dict(op="stat", id="azam", set=dict(hp=12)),
                     dict(op="stat", id="p2", set=dict(slots=1)),
                     dict(op="resource", id="p1", key="圣疗", delta=-3)])
        g.roll_check("p1", g.s["pending"]["p1"]["id"])
        q = g.s["inbox"][-1]
        g.ruling(q["id"], None, ops=[dict(op="damage", id="p1", amount=2)], step="fall")
        q.update(dispatch=dict(review=True, human_dm="已扣血"), dm_rolls=dict(test=dict(total=7)))
        before = g.view("p1")
        result = json.loads(self.lib.now(g, q))
        self.assertEqual(result["request"], q)
        self.assertIn("dice", result["request"]["check"])
        self.assertEqual(result["request"]["steps"][-1]["key"], "fall")
        self.assertEqual(result["board"]["combatants"]["azam"]["hp"], 12)
        self.assertEqual(result["board"]["seats"][1]["slots"], 1)
        v = result["seat_view"]
        self.assertEqual((v["active"], v["round"], v["me"]["hp"]), ("azam", 3, 34))
        self.assertEqual(v["me"]["resources"]["圣疗"], 17)
        self.assertEqual(v["room"]["terrain"]["land"]["profile"], before["room"]["terrain"]["land"]["profile"])
        self.assertEqual(v["room"]["light"], "bright")
        self.assertTrue(all("grid_ft" in o and "at" in o for o in v["here"]))
        for field in ("decor","actions","model","portrait","routes","abilities","face","yaw","feet"):
            self.assertNotIn('"'+field+'":', dumps(v))
        self.assertNotIn("designs", result)
        self.assertEqual(g.view("p1"), before)
        self.assertTrue(before["room"]["decor"])

    def test_deltas_are_relative_to_accepted_input_and_keyed_by_seat(self):
        cold = self.packet(accept=False)
        self.assertNotIn("changes", cold)
        self.assertEqual(self.packet()["seat_view"], cold["seat_view"])
        self.assertEqual(cold["board"]["roster"], self.lib.read(dict(source="roster")))
        self.assertNotIn("bag", self.packet()["seat_view"])
        self.table.direct([dict(op="give", id="p1_g3", to="p2"),
                           dict(op="edit", id="cart4", set=dict(hp=11)),
                           dict(op="page", id="p1", key="新线索", text="仅伊莲知道")])
        p2 = self.packet("p2")
        self.assertIn("p1_g3", p2["seat_view"]["bag"])
        self.assertNotIn("仅伊莲知道", dumps(p2))
        self.assertEqual(p2["changes"]["roster"]["set"]["cart4"]["hp"], 11)
        p1 = self.packet()
        self.assertEqual(p1["changes"]["bag.p1"], dict(base_rev=cold["rev"], removed=["p1_g3"]))
        self.assertEqual(p1["changes"]["notes.p1"]["set"], {"新线索":"仅伊莲知道"})
        self.assertEqual(p1["changes"]["roster"], dict(base_rev=p2["rev"]))
        self.assertNotIn("bag.p2", p1["changes"])
        self.table.direct([dict(op="page", id="p1", key="新线索", text="")])
        self.assertEqual(self.packet()["changes"]["notes.p1"]["removed"], ["新线索"])

    def test_old_notebook_edits_are_detected_even_outside_the_excerpt(self):
        self.table.direct([dict(op="page", id="gm", key=str(i), text="旧"*700) for i in range(7)])
        cold = self.packet()
        self.assertNotIn("0", cold["dm_notes"]["last_entries"])
        self.table.direct([dict(op="page", id="gm", key="0", text="承诺"),
                           dict(op="page", id="gm", key="2", text="")])
        patch = self.packet()["changes"]["dm_notes"]
        self.assertEqual(patch["set"], {"0":"承诺"})
        self.assertEqual(patch["removed"], ["2"])
        self.table.direct([dict(op="page", id="gm", key="0", text="长"*5000+"末尾暗号")])
        patch = self.packet()["changes"]["dm_notes"]
        self.assertIn("0", patch["excerpt"]["sections"])
        self.assertNotIn("set", patch)
        self.assertIn("末尾暗号", self.lib.read(dict(source="notes",query="末尾暗号"))["text"])

    def test_text_limit_includes_the_match_and_pages_without_gaps(self):
        book = "甲"*5000+"沙漠古道"+"乙"*20000
        self.lib.corpus["book"] = book
        hit = self.lib.read(dict(source="book", query="沙漠古道", limit=60))
        self.assertEqual(len(hit["text"]), 60)
        self.assertIn("沙漠古道", hit["text"])
        first = self.lib.read(dict(source="book"))
        self.assertEqual(len(first["text"]), 4800)
        second = self.lib.read(dict(source="book", offset=first["next"], limit=35000))
        self.assertEqual(len(second["text"]), 18000)
        last = self.lib.read(dict(source="book", offset=second["next"]))
        self.assertEqual(first["text"]+second["text"]+last["text"], book)
        self.table.direct([dict(op="page", id="gm", key="约定", text=book[:5500])])
        note = self.lib.read(dict(source="notes", query="沙漠古道", limit=55))
        self.assertIn("沙漠古道", note["text"])
        self.assertEqual(len(note["text"]), 55)

    def test_host_memory_tracks_visibility_and_private_baseline_is_separate(self):
        self.table.direct([dict(op="memory", id="azam", text="幕后约定"),
                           dict(op="display", id="azam", to="p2", visible=False)])
        first = self.packet()
        self.assertEqual(first["board"]["memory"]["azam"]["latest"], "幕后约定")
        self.assertNotIn("幕后约定", dumps(self.packet("p2")))
        self.assertNotIn("幕后约定", dumps(self.table.view(self.tokens[0])))
        private = json.loads(self.lib.backstage(self.table.state(), "请私下核对"))
        self.window.accept()
        self.assertEqual(private["human_dm"], "请私下核对")
        self.assertIn("bag", private["resources"]["players"]["p1"])
        self.assertNotIn("changes", private)
        self.table.direct([dict(op="display", id="azam", to="p1", visible=False),
                           dict(op="page", id="gm", key="约定", text="还债")])
        player = self.packet()
        self.assertEqual(player["changes"]["memory.p1"]["removed"], ["azam"])
        self.assertNotIn("请私下核对", dumps(player))
        follow = json.loads(self.lib.backstage(self.table.state(), "还有吗"))
        self.assertEqual(follow["changes"]["dm_notes"]["set"], {"约定":"还债"})
        self.assertNotIn("bag", follow["resources"]["players"]["p1"])
        self.assertLess(len(dumps(follow)), len(dumps(private)))

    def test_recent_keeps_seat_anchor_and_omits_later_queued_declarations(self):
        self.table.direct([dict(op="journal", to="p1", text="要跟上去吗？")]+[
            dict(op="journal", to="p2", text=str(i)) for i in range(12)])
        self.assertEqual(len(self.packet()["recent"]), 9)
        self.assertEqual([e["text"] for e in self.packet()["recent"]], ["要跟上去吗？","10","11"])
        self.table.declare(self.tokens[0], "question1", "好")
        self.table.declare(self.tokens[1], "question2", "后来排队的宣告")
        self.table.direct([dict(op="journal", to="p1", text="人类主持的答复")])
        g = Game(self.table.state())
        q = dict(g.s["inbox"][-2], dispatch=dict(review=True))
        packet = json.loads(self.lib.now(g, q))
        self.assertNotIn("后来排队的宣告", dumps(packet))
        self.assertIn("人类主持的答复", dumps(packet["recent"]))

    def test_compaction_invalidates_pending_and_accepted_inputs(self):
        client = Codex()
        client.thread_id = "main"
        client.actual_model = "fixture"
        client.write = lambda _: None
        client.on_compaction = self.window.reset
        for early in (True, False):
            self.assertNotIn("changes", self.packet())
            client.observe_context(dict(method="thread/compacted",params=dict(threadId="other")))
            self.assertIn("changes", self.packet(accept=False))
            started = dict(id=client.counter+1, result=dict(turn=dict(id="turn")))
            compact = dict(method="item/completed", params=dict(threadId="main", turnId="turn",
                                                                 item=dict(type="contextCompaction")))
            legacy = dict(method="thread/compacted", params=dict(threadId="main"))
            messages = [legacy, started] if early else [started, compact]
            messages.append(dict(method="turn/completed", params=dict(threadId="main",
                                 turn=dict(id="turn", status="completed"))))
            client.receive = lambda *args: messages.pop(0)
            client.turn("应答", None)
            self.window.accept()
            self.assertNotIn("changes", self.packet(accept=False))
