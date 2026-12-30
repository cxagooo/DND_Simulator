"""Disposable worlds. An overeager model must never partially apply a blocked move."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from server.agent import AgentWorker
from server.agent_calls import AgentDesk
from server.agent_rpc import AgentError
from server.primitives import Dice
from server.store import Table,dumps,DEFAULT
from server.world import blank
from tools.agent_live import scene

def move(x,z):
    return dict(route="move",at=[x,z],target="",reason="走路")

def line(who="jo"):
    return dict(route="roleplay",audience="scene",at=[],target=who,reason="询问姓名")

class DispatchTest(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.answers=[]
        self.prompts=[]
        self.rolls=[]
        self.counter=0

    def create(self,module=None):
        if module is None:
            module=scene()
        t=self.table=Table(self.root/"table.sqlite",Dice(lambda n:self.rolls.append(n) or 10))
        t.create(blank(module),module=module)
        self.token=t.invite()
        t.join(self.token,"禾")
        self.worker=AgentWorker(t,factory=self.factory)
        self.addCleanup(self.worker.close)

    def factory(self,*args):
        test=self
        class Client:
            def open(self,instructions,tools,tid=None,temporary=False,**opts):
                self.instructions=instructions
                self.keys=[x["name"] for x in tools]
                return tid or "private-thread"
            def turn(self,text,callback,**opts):
                test.prompts.append((self.instructions,self.effort,text,self.keys))
                if callback is not None:
                    callback("vesper_reply",dict(text="主持接手。"))
                    return
                value=test.answers.pop(0)
                if callable(value):
                    value=value()
                return dumps(value)
            def close(self):
                pass
        return Client()

    def say(self,text,*answers):
        self.answers.extend(answers)
        self.counter+=1
        self.table.declare(self.token,"speech"+str(self.counter),text)
        self.worker.process(self.table.state()["inbox"][-1])
        q=self.table.state()["inbox"][-1]
        self.assertEqual(q["state"],"answered",q)
        self.assertFalse(self.answers)
        return q

    def test_walk_only_one_low_call_and_one_receipt(self):
        self.create()
        q=self.say("禾走到第 5 列第 4 行。",move(4,3))
        self.assertEqual(self.table.view(self.token)["me"]["at"],[4,3])
        self.assertEqual(q["facts"],[q["reply"]])
        self.assertFalse(self.worker.client)
        self.assertIn("vesper-route",self.prompts[0][0])
        self.assertNotIn("vesper-dm",self.prompts[0][0])
        self.assertEqual(json.loads(self.prompts[0][2])["grid_target"],[4,3])
        self.worker.process(q)
        self.assertEqual([p[1] for p in self.prompts],["low"])
        self.assertEqual([e["kind"] for e in self.table.state()["events"][-3:]],["player","move","dm"])
        self.assertEqual((self.root/"journal.md").read_text().count(q["reply"]),1)
        self.assertEqual(self.rolls,[])

    def test_death_house_street_and_character_sheet(self):
        self.create(json.loads(DEFAULT.read_text()))
        walk=self.say("禾走到第 6 列第 10 行。",move(5,9))
        self.assertEqual(walk.get("command"),dict(verb="move",at=[5,9]))
        self.say("小姑娘，你是谁？",line("rose"),dict(route="reply",text="「萝丝。」",reason=""))
        self.assertIn("萝丝，十岁",json.loads(self.prompts[-1][2])["cast"])
        self.assertNotIn("vesper-dm",self.prompts[-1][0])

    def test_unreachable_foreign_or_compound_target_never_teleports(self):
        self.create()
        for text,decision in [
            ("走到第 4 列第 3 行。",move(3,2)),("走到第 9 列第 5 行。",move(8,4)),
            ("走到第 2 列第 4 行。",move(4,3)),("禾走到塔楼的第 5 列第 4 行。",move(4,3)),
            ("走到第 5 列第 4 行。\n推开门。",move(4,3))]:
            q=self.say(text,decision)
            self.assertEqual(q["reply"],"主持接手。")
            self.assertNotIn("facts",q)
            self.assertEqual(self.table.view(self.token)["me"]["at"],[3,3])
        self.assertEqual(self.table.state()["clock"],0)

    def blocked(self,thing):
        m=scene()
        m["things"].append(dict(dict(id="danger",name="暗格",kind="prop",at=[4,3],model="armor",room="studio"),**thing))
        self.create(m)
        before=self.table.state()
        q=self.say("禾走到第 6 列第 4 行。",move(5,3))
        after=self.table.state()
        self.assertEqual(q["reply"],"主持接手。")
        self.assertNotIn("facts",q)
        self.assertEqual([p[1] for p in self.prompts],["low","high"])
        self.assertEqual([e["kind"] for e in after["events"][len(before["events"]):]],["player","dm"])
        for key in ("things","pending","flags","fights","clock"):
            self.assertEqual(after[key],before[key])
        self.assertEqual(self.rolls,[])

    def test_zero_radius_hidden_trap_in_middle(self):
        self.blocked(dict(hidden=True,block=False,radius=0,on=dict(near=[dict(op="flag",key="hurt",value=True)])))

    def test_hidden_enemy(self):
        self.blocked(dict(kind="foe",hidden=True,hp=10,maximum=10))

    def test_remote_fire_does_not_advance_when_walking(self):
        m=scene()
        m["things"].append(dict(id="fire",name="炭火",model="candle",kind="prop",room="studio",at=[0,0],burn=-59,fire=1))
        self.create(m)
        self.say("禾走到第 6 列第 4 行。",move(5,3))
        self.assertEqual(self.table.state()["clock"],0)
        self.assertEqual(self.table.state()["things"]["fire"]["fire"],1)
        self.assertEqual(self.table.view(self.token)["me"]["at"],[5,3])

    def test_dialogue_uses_own_memory_and_goes_to_original_audience(self):
        m=scene()
        for n,x in (("jo",2),("ed",1)):
            m["things"].append(dict(id=n,name=n,kind="npc",model="villager",at=[x,3],room="studio"))
        self.create(m)
        other=self.table.invite()
        self.table.join(other,"七",1)
        self.table.direct([dict(op="memory",id="ed",text="另一人的秘密")])
        self.worker.agents.set("roleplay","xhigh")
        self.say("你叫什么？",line(),dict(route="reply",text="「乔。」",memory="我向禾自称乔。",reason=""))
        self.assertEqual(self.table.dialogue(other)[-1]["text"],"「乔。」")
        self.say("你再说一次。",line(),dict(route="reply",text="「乔，听见了？」",reason=""))
        instructions,effort,packet,tools=self.prompts[-1]
        self.assertIn("vesper-roleplay",instructions)
        self.assertEqual((effort,tools),("xhigh",[]))
        self.assertNotIn("另一人的秘密",packet)
        self.assertEqual(["我向禾自称乔。"],json.loads(packet)["memory"])
        self.assertEqual(self.table.state()["memory"]["ed"],["另一人的秘密"])
        q=self.say("你能带我进去吗？",line(),dict(route="dm",text="",reason="需要移动"))
        self.assertEqual(q["reply"],"主持接手。")
        self.assertIn("你能带我进去吗？",self.prompts[-1][2])
        self.assertEqual(self.table.state()["memory"]["jo"],["我向禾自称乔。"])

    def test_roleplay_knows_only_what_was_retained(self):
        m=scene()
        m["things"].append(dict(id="jo",name="乔",kind="npc",model="villager",at=[2,3],room="studio"))
        self.create(m)
        self.say("（我想找船票。）我只说「晚上好」。",line(),
                 dict(route="reply",text="「晚上好。」",memory="",reason=""))
        self.assertNotIn("jo",self.table.state()["memory"])
        self.table.direct([dict(op="display",id="jo",to="p1",visible=False)])
        self.assertEqual(self.say("乔？",line())["reply"],"主持接手。")
        self.assertEqual(len(self.prompts),4)

    def test_router_failure_hands_off_once(self):
        self.create()
        def interrupt():
            raise AgentError("timeout")
        q=self.say("往前走",interrupt)
        self.assertEqual(q["reply"],"主持接手。")
        self.assertEqual([c["status"] for c in self.worker.agents.overview()["calls"]],["done","error"])

    def test_mixed_action_has_one_dm_decision_with_roleplay_draft(self):
        m=scene()
        m["things"].append(dict(id="jo",name="乔",kind="npc",model="villager",at=[1,3],room="studio"))
        self.create(m)
        q=self.say("我走到乔面前问他吃饭了吗？",dict(line(),route="dm"),
                   dict(route="reply",text="「还没呢。」",reason=""))
        self.assertEqual([p[1] for p in self.prompts],["low","medium","high"])
        self.assertTrue(json.loads(self.prompts[1][2])["reference_only"])
        self.assertIn("还没呢",self.prompts[-1][2])
        self.assertNotIn("还没呢",str(self.table.dialogue(self.token)))
        self.assertEqual(q["reply"],"主持接手。")
        self.assertFalse(self.table.state()["memory"])

    def test_committed_roll_skips_routing(self):
        self.create()
        self.table.declare(self.token,"trigger","试着跳。")
        q=self.table.state()["inbox"][-1]
        self.table.direct([dict(op="check",to="p1",label="体操",expr="1d20",dc=12,mode=0,
                                success="站稳。",failure="跌倒。")],reply=dict(id=q["id"],text="请投体操。",to="p1"))
        view=self.table.view(self.token)
        self.table.roll_check(self.token,"check00",view["rev"],view["ticket"]["id"])
        self.worker.process(self.table.state()["inbox"][-1])
        self.assertEqual(self.rolls,[20])
        self.assertEqual([p[1] for p in self.prompts],["high"])

    def test_unsent_audio_is_inspectable_only_in_memory(self):
        self.create()
        desk=self.worker.agents
        with desk.call(SimpleNamespace(),"dictation","audio") as audit:
            audit("turn/start",dict(input=[dict(url="data:audio/wav;base64,abcd")]))
            audit("agentMessage",dict(text="没发送的草稿"))
        self.assertIn("没发送的草稿",dumps(desk.detail(1)))
        with desk.db() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM messages").fetchone()[0],0)
        self.assertNotIn("没发送的草稿",dumps(self.table.state()))
        self.assertEqual(AgentDesk(self.table).overview()["calls"],[])

    def test_stale_request_will_not_move(self):
        self.create()
        def intervene():
            self.table.direct([dict(op="flag",key="external",value=True)])
            return move(4,3)
        self.answers.append(intervene)
        self.table.declare(self.token,"speech00","禾走到第 5 列第 4 行。")
        self.worker.process(self.table.state()["inbox"][-1])
        self.assertTrue(self.table.state()["inbox"][-1]["handoff"])
        self.assertEqual(self.table.view(self.token)["me"]["at"],[3,3])

    def test_per_table_effort_and_live_unabridged_history(self):
        self.create()
        desk=self.worker.agents
        desk.set("route","medium")
        full="逐字检查\n" * 50000
        def log(n):
            with desk.call(SimpleNamespace(),"route",str(n)) as audit:
                audit("turn/start",dict(input=[dict(text=full if n==0 else str(n))]))
                if not n:
                    self.assertEqual(desk.detail(1)["call"]["status"],"running")
        for n in range(21):
            log(n)
        resumed=AgentDesk(self.table)
        view=resumed.overview()
        self.assertEqual(view["levels"]["route"],"medium")
        self.assertEqual(view["levels"]["dm"],"high")
        self.assertTrue(view["more"])
        second=resumed.overview(view["calls"][-1]["id"])
        self.assertEqual(len(second["calls"]),1)
        self.assertEqual(resumed.detail(1)["events"][0]["data"]["input"][0]["text"],full)
        self.assertNotIn("逐字检查",dumps(self.table.view(self.token)))
