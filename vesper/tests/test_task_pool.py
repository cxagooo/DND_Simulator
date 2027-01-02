"""Real scheduler and SQLite writers. All model calls are local scripts."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import time
import unittest

from server.agent import AgentWorker
from server.primitives import Dice
from server.store import Table, dumps
from server.world import blank
from tools.agent_live import scene


class TaskPoolTest(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.rolls=[]
        self.table=Table(Path(tmp.name)/"table.sqlite", Dice(lambda n:self.rolls.append(n) or 7))
        mod=scene()
        self.table.create(blank(mod),module=mod)
        self.tokens=[]
        for i in range(3):
            token=self.table.invite()
            self.tokens.append(token)
            self.table.join(token,role=i)
        self.actions={}
        self.inputs=[]
        self.routes=[]
        self.blocks={}
        self.targets={}
        self.malformed=set()
        self.holds=[]
        self.errors=[]
        self.worker=None
        self.addCleanup(self.shutdown)

    def shutdown(self):
        for event in self.holds:
            event.set()
        if self.worker:
            self.worker.stop.set()
            self.worker.join(5)
            self.assertFalse(self.worker.is_alive())
        self.assertEqual(self.errors,[])

    def gate(self):
        gate=Event()
        self.holds.append(gate)
        return gate

    def start(self,co=False):
        test=self
        class Client:
            def __init__(self,*_): pass
            def open(self,instructions,tools,tid=None,*,temporary=False,**kwargs):
                self.temporary=temporary
                return tid or ("side" if temporary else "main")
            def turn(self,text,call,**kwargs):
                try:
                    if call is None:
                        data=json.loads(text)
                        test.routes.append((self.effort,data))
                        message=data["text"]
                        route=dict(route="dm",audience="self",target="",at=[],reason="调查")
                        if "queue" in data:
                            before=test.blocks.get(message,[])
                            route.update(wait_for=[q["id"] for q in data["queue"] if q["text"] in before],
                                         subjects=test.targets.get(message,[]))
                            if message in test.malformed:
                                route["wait_for"]=["unknown"]
                        return dumps(route)
                    packet=json.loads(text.splitlines()[-1])
                    q=packet["request"]
                    test.inputs.append((q["text"],self.temporary,packet))
                    return test.actions[q["text"]](call,q,kwargs.get("on_text"))
                except Exception as exc:
                    from server.task_pool import Conflict, Defer
                    if not isinstance(exc,(Conflict,Defer)):
                        test.errors.append(repr(exc))
                    raise
            def close(self): pass
        self.worker=AgentWorker(self.table,factory=Client,co_dm=co)
        if co:
            self.worker.review.set_auto_approve(True)
        self.worker.start()

    def send(self,index,text):
        return self.table.declare(self.tokens[index],"declare"+str(len(self.table.state()["inbox"])),text)["receipt"]["request"]

    def wait(self,fn):
        until=time.monotonic()+5
        while time.monotonic()<until:
            if fn():
                return
            time.sleep(.015)
        self.fail(str((self.worker.agents.pool,[q["text"] for q in self.table.state()["inbox"] if q["state"]=="open"],
                      self.errors,[t for t,_,_ in self.inputs])))

    def done(self):
        self.wait(lambda:all(q["state"]=="answered" for q in self.table.state()["inbox"]))

    def held(self,gate):
        def task(call,q,sink):
            gate.wait(7)
            return dumps(dict(audience="self",text="完成"+q["text"]))
        return task

    def test_sharing_is_silent_until_the_recipient_acts(self):
        self.start()
        table=self.table
        clue="石墙下有一枚戒指。"
        event=table.direct([dict(op="journal",text=clue,to="p1")])["events"][-1]
        table.share_journal(self.tokens[0],"share-one",[event["n"]],["p2"])
        table.notebook(self.tokens[0],dict(ids=[event["n"]],uid="add-one"))
        table.notebook(self.tokens[1],dict(version=0,text="私密猜测"))
        self.assertEqual(table.state()["inbox"],[])
        self.actions["检查戒指"]=lambda *_:dumps(dict(audience="self",text="检查过了。"))
        self.send(1,"检查戒指")
        self.done()
        self.assertEqual(len(self.routes),1)
        self.assertEqual(len(self.inputs),1)
        for context in (self.routes[0][1],self.inputs[0][2]):
            self.assertEqual(context["shared"][0]["text"],clue)
            self.assertEqual(context["shared"][0]["shared_by"],"p1")
            self.assertNotIn("私密猜测",dumps(context))

    def test_eleventh_task_starts_when_one_of_ten_slots_opens(self):
        first,rest=self.gate(),self.gate()
        requests=[]
        for i in range(11):
            text=f"观察第{i+1}件展品"
            self.actions[text]=self.held(first if i==0 else rest)
            requests.append(self.send(i%len(self.tokens),text))
        self.start()
        self.wait(lambda:len(self.inputs)==10 and len(self.worker.agents.pool["running"])==10)
        self.assertCountEqual(self.worker.agents.pool["running"],requests[:10])
        first.set()
        self.wait(lambda:len(self.inputs)==11 and requests[-1] in self.worker.agents.pool["running"])
        self.assertCountEqual(self.worker.agents.pool["running"],requests[1:])
        rest.set()
        self.done()
        self.assertEqual(len(self.inputs),11)

    def test_independent_task_finishes_first_and_releases_its_own_waiters(self):
        slow,fast=self.gate(),self.gate()
        self.actions={"看窗":self.held(slow),"看衣架":self.held(fast),"接着看衣架":self.held(fast)}
        self.blocks["接着看衣架"]=["看衣架"]
        self.start()
        self.send(0,"看窗")
        self.wait(lambda:len(self.inputs)==1)
        b=self.send(1,"看衣架")
        c=self.send(2,"接着看衣架")
        self.wait(lambda:self.worker.agents.pool["waiting"].get(c)==[b] and len(self.inputs)==2)
        self.assertEqual(self.inputs[1][:2],("看衣架",True))
        self.assertNotIn("changes",self.inputs[1][2])
        self.assertTrue(all(level=="low" for level,_ in self.routes))
        self.assertEqual([e["id"] for _,d in self.routes if d["text"]=="接着看衣架" for e in d["queue"]][-1],b)
        fast.set()
        self.wait(lambda:not self.table.view(self.tokens[2])["waiting"])
        self.assertEqual(self.table.view(self.tokens[0])["waiting"],1)
        self.assertNotIn("完成看衣架",dumps(self.table.dialogue(self.tokens[0])))
        slow.set()
        self.done()
        self.assertEqual(len(self.inputs),3)
        self.assertEqual(self.table.setting("host")["thread"],"main")

    def test_conflict_reuses_committed_step_and_refreshes_previous_answer(self):
        step,release=Event(),self.gate()
        def main(call,q,sink):
            if q["dispatch"].get("retry"):
                self.assertEqual([s["key"] for s in q["steps"]],["pay"])
                self.assertIn("窗已开",dumps(self.inputs[-1][2]["recent"]))
                return dumps(dict(audience="self",text="重新观察"))
            call("vesper_adjudicate",dict(step="pay",ops=[dict(op="resource",id="p1",key="铜币",delta=-1)]))
            call("vesper_world",dict(id="raven"))
            step.set()
            release.wait(7)
            return dumps(dict(audience="self",text="过期的回答"))
        def side(call,q,sink):
            return call("vesper_reply",dict(text="窗已开",audience="team",
                                             ops=[dict(op="edit",id="raven",set=dict(lit=True))]))
        self.actions={"调查":main,"打开窗":side}
        self.start()
        self.send(0,"调查")
        self.assertTrue(step.wait(4))
        self.send(1,"打开窗")
        self.wait(lambda:not self.table.view(self.tokens[1])["waiting"])
        release.set()
        self.done()
        self.assertEqual(self.table.state()["things"]["p1"]["resources"]["铜币"],-1)
        self.assertNotIn("过期的回答",dumps(self.table.dialogue(self.tokens[0])))

    def test_malformed_admission_and_transitive_dependencies_preserve_order(self):
        a,b=self.gate(),self.gate()
        self.actions={"第一个":self.held(a),"第二个":self.held(b),"第三个":self.held(b)}
        self.malformed.add("第二个")
        self.blocks["第三个"]=["第二个"]
        first=self.send(0,"第一个")
        second=self.send(1,"第二个")
        third=self.send(2,"第三个")
        self.start()
        self.wait(lambda:self.worker.agents.pool["waiting"]=={second:[first],third:[second]})
        self.assertEqual([t for t,_,_ in self.inputs],["第一个"])
        a.set()
        self.wait(lambda:len(self.inputs)==2)
        self.assertEqual(self.worker.agents.pool["waiting"].get(third),[second])
        b.set()
        self.done()
        self.assertEqual([t for t,_,_ in self.inputs],["第一个","第二个","第三个"])

    def test_two_disjoint_character_writes_need_no_retry(self):
        a,b=self.gate(),self.gate()
        def act(call,q,sink):
            (a if q["actor"]=="p1" else b).wait(7)
            return call("vesper_reply",dict(text="记好",pages=[dict(id=q["actor"],key="证物",text=q["text"])],
                                            ops=[dict(op="resource",id=q["actor"],key="徽记",delta=1)]))
        self.actions={"银":act,"铜":act}
        self.start()
        self.send(0,"银")
        self.send(1,"铜")
        self.wait(lambda:len(self.inputs)==2)
        a.set()
        b.set()
        self.done()
        self.assertEqual(len(self.inputs),2)
        s=self.table.state()
        for pid,item in [("p1","银"),("p2","铜")]:
            self.assertEqual(s["things"][pid]["resources"]["徽记"],1)
            self.assertEqual(s["pages"][pid]["证物"],item)

    def test_bad_route_retries_only_loser_without_another_die_or_stale_delivery(self):
        release=self.gate()
        rolled=Event()
        def loser(call,q,sink):
            if q["dispatch"].get("retry"):
                self.assertEqual(q["dm_rolls"]["look"]["dice"]["total"],7)
                self.assertEqual(call("vesper_world",dict(id="raven"))["entity"]["owner"],"p1")
                return dumps(dict(audience="self",text="已被拿走"))
            call("vesper_adjudicate",dict(ops=[dict(op="roll",key="look",expr="1d20")]))
            rolled.set()
            release.wait(7)
            return call("vesper_reply",dict(text="错误草稿",ops=[dict(op="give",id="raven",to="p2")]))
        def winner(call,q,sink):
            rolled.wait(7)
            return call("vesper_reply",dict(text="拿到银甲",ops=[dict(op="give",id="raven",to="p1")]))
        self.actions={"先拿":winner,"也拿":loser}
        self.start()
        self.send(0,"先拿")
        self.send(1,"也拿")
        self.wait(lambda:not self.table.view(self.tokens[0])["waiting"])
        release.set()
        self.done()
        self.assertEqual(self.rolls,[20])
        self.assertEqual(self.table.state()["things"]["raven"]["owner"],"p1")
        self.assertEqual([t for t,_,_ in self.inputs].count("也拿"),2)
        self.assertNotIn("错误草稿",dumps(self.table.state()))
        self.assertEqual([e["text"] for e in self.table.dialogue(self.tokens[1])].count("已被拿走"),1)

    def test_co_dm_auto_runs_two_seats_and_manual_switch_defers_side_reply(self):
        a,b=self.gate(),self.gate()
        self.actions={"甲":self.held(a),"乙":self.held(b)}
        self.start(co=True)
        self.send(0,"甲")
        self.send(1,"乙")
        self.wait(lambda:len(self.inputs)==2)
        self.assertEqual([v[0] for v in self.routes],["low"])
        desk=self.worker.review
        desk.set_auto_approve(False)
        b.set()
        self.wait(lambda:len(self.worker.agents.pool["running"])==1)
        self.assertEqual(self.table.view(self.tokens[1])["waiting"],1)
        a.set()
        self.wait(lambda:desk.snapshot()["proposal"])
        self.assertEqual(desk.snapshot()["proposal"]["kind"],"reply")
        desk.set_auto_approve(True)
        self.done()
        self.assertEqual([x["text"] for x in self.table.dialogue(self.tokens[1])].count("完成乙"),1)

    def test_takeover_targets_displayed_proposal_with_an_older_side_task(self):
        first,second,third=self.gate(),self.gate(),self.gate()
        self.actions={"先行":self.held(first),"慢行":self.held(second),"后行":self.held(third)}
        self.start(co=True)
        self.send(0,"先行")
        self.send(1,"慢行")
        self.wait(lambda:len(self.inputs)==2)
        first.set()
        self.wait(lambda:len(self.worker.agents.pool["running"])==1)
        active=self.send(2,"后行")
        self.wait(lambda:len(self.inputs)==3)
        desk=self.worker.review
        desk.set_auto_approve(False)
        second.set()
        third.set()
        self.wait(lambda:desk.snapshot()["proposal"])
        state=desk.snapshot()
        ticket=state["proposal"]["ticket"]
        self.assertEqual(state["active"],active)
        self.assertNotEqual(state["queue"][0]["id"],active)
        desk.reply(ticket,active,ticket,state["rev"],"p3","亲自回答")
        self.wait(lambda:desk.snapshot()["proposal"])
        self.assertEqual(desk.snapshot()["proposal"]["kind"],"start")
        desk.set_auto_approve(True)
        self.done()
        self.assertEqual(self.table.dialogue(self.tokens[2])[-1]["text"],"亲自回答")

    def test_combat_does_not_admit_overlapping_jobs(self):
        gate=self.gate()
        self.actions={"甲":self.held(gate),"乙":self.held(gate)}
        self.table.direct([dict(op="track",order=["p1","p2"],active="p1")])
        self.send(0,"甲")
        self.send(1,"乙")
        self.start()
        self.wait(lambda:bool(self.inputs))
        time.sleep(.3)
        self.assertEqual(len(self.inputs),1)
        self.assertEqual(len(self.routes),1)
        gate.set()
        self.done()
        self.assertFalse(any(temp for _,temp,_ in self.inputs))
        self.assertFalse(any("queue" in d for _,d in self.routes))

    def test_combat_start_invalidates_a_running_noncombat_answer(self):
        release=self.gate()
        other_started=Event()
        def trigger(call,q,sink):
            other_started.wait(7)
            return call("vesper_reply",dict(text="进入战斗",ops=[
                dict(op="track",order=["p1","p2"],active="p1")]))
        def watch(call,q,sink):
            if self.inputs[-1][2]["board"]["trackers"]:
                return dumps(dict(audience="self",text="处在战斗中"))
            other_started.set()
            release.wait(7)
            return dumps(dict(audience="self",text="战斗外草稿"))
        self.actions={"触发":trigger,"观察":watch}
        self.start()
        self.send(0,"触发")
        self.wait(lambda:len(self.inputs)==1)
        self.send(1,"观察")
        self.wait(lambda:bool(self.table.state()["fights"]))
        release.set()
        self.done()
        self.assertNotIn("战斗外草稿",dumps(self.table.state()))
        self.assertEqual(self.table.dialogue(self.tokens[1])[-1]["text"],"处在战斗中")
        self.assertFalse(self.inputs[-1][1])
