"""Check the actual input boundary and independent evidence, without making model calls."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools.replay.bridge import context, dispatch, invoke, prompt, INSTRUCTIONS
from server.game import Game
from server.store import Table, DEFAULT, ROOT, dumps
from server.voice import role_notes, style_text, VOICES
from server.world import load_module


class Voice(unittest.TestCase):
    def test_one_utterance_and_room_local_cast(self):
        game = Game(load_module(DEFAULT))
        game.add_player()
        game.add_player()
        game.declare("p1","问他们要不要进去")
        game.declare("p2","后一人插话")
        entry = game.s["inbox"][0]
        game.s["memory"]["rose"]=["绝不可放入公开资料"]
        data = context(game,entry)
        self.assertEqual(set(data["npc_knowledge"]), {"rose","thorn"})
        self.assertNotIn("绝不可放入公开资料",dumps(data))
        self.assertNotIn("后一人插话",dumps(data))
        self.assertEqual(prompt(data).count("问他们要不要进去"),1)
        self.assertNotIn("npc_knowledge",game.view("p1"))
        self.assertNotIn("瓦尔特",dumps(game.view("p1")))
        game.things["thorn"]["hidden"]=True
        self.assertNotIn("thorn",context(game,entry)["npc_knowledge"])
        game.things["rose"]["removed"]=True
        self.assertNotIn("npc_knowledge",context(game,entry))
        self.assertEqual(role_notes("../death_house","street",[{"id":"rose","kind":"npc"}]),{})
        self.assertEqual(role_notes("death_house","attic",[{"id":"rose","kind":"npc"}]),{})

    def test_follow_up_and_resolution(self):
        with TemporaryDirectory() as td:
            t=Table(Path(td)/"table.sqlite")
            t.create(load_module(DEFAULT))
            key=t.invite()
            t.join(key)
            q=t.declare(key,"decl-one","跟我去吧。")["receipt"]["request"]
            dispatch(t,q,lambda data:dict(reply="女孩转过身。",ops_json='[{"op":"speak"}]'))
            t.declare(key,"decl-two","我不逼你了。")
            game=Game(t.state())
            entry=game.s["inbox"][-1]
            data=context(game,entry)
            self.assertIn("女孩转过身。",dumps(data["player"]["events"]))
            self.assertIn("跟我去吧。",dumps(data["player"]["events"]))
            self.assertNotIn("我不逼你了。",dumps(data["player"]["events"]))
            post=context(game,dict(entry,channel="outcome",facts=["门已打开。"]))
            self.assertNotIn("npc_knowledge",post)
            self.assertNotIn("女孩转过身。",prompt(post))
            self.assertEqual(post["actions"],{})

    def test_protocol_has_final_say(self):
        data={"request":{"channel":"declare","text":"你说呢？"}}
        self.assertEqual(prompt(data,"classic"),INSTRUCTIONS+"\n"+dumps(data))
        for key in VOICES:
            message=prompt(data,key)
            self.assertEqual(json.loads(message.splitlines()[-1]),data)
            self.assertTrue(message.startswith(INSTRUCTIONS+"\n"))
            if key!="classic":
                self.assertTrue(style_text(key))
                self.assertNotIn("description:",message)
        with self.assertRaises(KeyError):
            prompt(data,"../../untrusted")

    def test_cli_options_and_exact_input(self):
        data={"request":{"text":"我只问一句。","channel":"declare"}}
        def record(args,**kwargs):
            self.assertEqual(args[args.index("--model")+1],"test-model")
            self.assertEqual(args[args.index("--effort")+1],"xhigh")
            self.assertEqual(kwargs["input"],prompt(data))
            self.assertNotIn("我只问一句。"," ".join(args))
            self.assertIn("--no-subagents",args)
            path=Path(args[args.index("--output-last-message")+1])
            path.write_text(dumps(dict(reply="她摇摇头。",ops_json="[]")))
            return subprocess.CompletedProcess(args,0)
        with patch("tools.replay.bridge.subprocess.run",side_effect=record) as run:
            self.assertEqual(invoke(data,model="test-model",effort="xhigh")["reply"],"她摇摇头。")
            self.assertEqual(run.call_count,1)

    def test_installed_editions_match_trials(self):
        # Keep each shipped text identical to the version the player can compare.
        from tools.voice_lab import base
        choices={"classic":"A","intent":"C","default":"D","ensemble":"E","continuity":"F"}
        self.assertEqual(set(choices),set(VOICES))
        for mode,key in choices.items():
            self.assertEqual(prompt({},mode),base(key)+"\n{}")

    def test_trial_voting(self):
        from tools.voice_lab import count
        tied=[{"case":{"first":["A","D","C"],"second":[],"fault":["E"]}}]
        scores=count(tied,"ABCDE")
        self.assertEqual(scores["D"],[0.33,0.67,0])
        self.assertEqual(scores["E"],[0,0,1])
        self.assertEqual(scores["B"],[0,0,0])

    def test_archived_street_dialogue_runs_offline(self):
        replay=subprocess.run([sys.executable,str(ROOT/"tools"/"voice_replay.py")],
                              capture_output=True,text=True,timeout=30)
        self.assertEqual(replay.returncode,0,replay.stderr)
        versions=list("ABCDEF")
        self.assertEqual([s for s in replay.stdout.splitlines() if s in versions],versions)

    def test_reproduction_of_blind_ballots(self):
        from tools.voice_lab import GROUPS, LAB, cases, generate, review
        for group,keys in GROUPS.items():
            for n in (1,2):
                data={key:generate(group,n,key,LAB/"results",False) for key in keys}
                for j in (1,2):
                    votes=review(group,n,j,data,LAB/"results",False)
                    self.assertEqual(set(votes),set(cases(group)))
                if group=="long":
                    for k in keys:
                        self.assertFalse(any(op["op"]=="play" for op in json.loads(data[k]["28"]["ops_json"])))
                        op,=json.loads(data[k]["31"]["ops_json"])
                        self.assertEqual((op["op"],op["command"]["verb"],op["command"]["target"]),
                                         ("play","open","yard_gate"))
