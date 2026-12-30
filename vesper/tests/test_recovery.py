"""Interrupted DM requests on disposable tables. Never send a save to a model."""
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools.replay.bridge import Worker, cli_failure, dispatch, prompt
from server.primitives import Dice, RuleError
from server.store import DEFAULT, dumps
from tools.replay.table import Table
from server.world import load_module


def response(text="",*ops):
    return dict(reply=text,ops_json=dumps(ops))


def play(verb,**options):
    return response("",dict(op="play",command=dict(verb=verb,**options)))


TRANSFER=response("",dict(op="handoff"))


class Recovery(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.draws=[]
        self.t=Table(Path(tmp.name)/"table.sqlite",Dice(lambda sides:self.draws.append(sides) or 11))
        world=load_module(DEFAULT)
        world["start"]["at"]=[4,5]
        self.t.create(world)
        self.a,self.b=self.t.invite(),self.t.invite()
        self.t.join(self.a)
        self.t.join(self.b,role=1)

    def submit(self,text="我在街上等。",token=None):
        self.t.declare(token or self.a,"test-%d"%self.t.state()["rev"],text)
        return self.t.state()["inbox"][-1]

    def run_worker(self,answers):
        log=io.StringIO()
        with redirect_stdout(log),patch("tools.replay.bridge.invoke",side_effect=answers) as provider:
            Worker(self.t).process(self.t.state()["inbox"][-1])
        return [call.args[0] for call in provider.call_args_list],log.getvalue()

    def test_first_transfer_gets_one_second_look(self):
        q=self.submit("我能跟你问个路吗？")
        calls,_=self.run_worker([TRANSFER,response("女孩指向铁门。",dict(op="speak"))])
        self.assertEqual(len(calls),2)
        self.assertEqual(calls[1],dict(calls[0],reconsider=True))
        self.assertIn("这次请求还没有执行",prompt(calls[1]))
        self.assertEqual(self.t.state()["inbox"][-1]["id"],q["id"])
        self.assertEqual(self.t.view(self.a)["waiting"],0)
        self.assertEqual(self.t.dialogue(self.b)[-1]["text"],"女孩指向铁门。")

    def test_repeated_handoff_is_bounded_and_resumes_the_same_request(self):
        q=self.submit()
        calls,log=self.run_worker([TRANSFER,TRANSFER])
        self.assertEqual(len(calls),2)
        self.assertIn("declare 转交原因 ruling",log)
        self.assertEqual(self.run_worker([])[0],[])
        v=self.t.view(self.a)
        self.assertEqual(v["interruption"],dict(reason="ruling",retry=True,narration=False))
        self.assertNotIn("interruption",self.t.view(self.b))
        self.assertRaises(RuleError,self.t.retry,self.b,v["rev"])
        self.assertRaises(RuleError,self.t.retry,self.a,v["rev"]-1)
        self.assertFalse(self.t.retry(self.a,v["rev"])["handoff"])
        self.assertRaises(RuleError,self.t.retry,self.a,v["rev"])
        calls,_=self.run_worker([response("巷子里很安静。")])
        self.assertEqual(calls[0]["request"],dict(q,resume=True))
        self.assertEqual([e["text"] for e in self.t.dialogue(self.a)][-2:],[q["text"],"巷子里很安静。"])
        self.assertEqual(len(self.t.state()["inbox"]),1)
        with self.t.db() as db:
            events=[json.loads(r[0]) for r in db.execute("SELECT action FROM receipts ORDER BY rev")]
        self.assertEqual(events[-3]["handoff"],q["id"])
        self.assertEqual(events[-3]["reason"],"ruling")
        self.assertEqual(events[-3]["channel"],"declare")
        self.assertIsInstance(events[-3]["at"],int)
        self.assertEqual(events[-2],dict(retry=q["id"]))

    def test_post_roll_timeout_survives_restart_and_only_retries_prose(self):
        q=self.submit("我自己暗投一次。")
        calls,log=self.run_worker([play("roll",expr="1d20",private=True),
                                   subprocess.TimeoutExpired("sensitive text",1)])
        self.assertEqual(self.draws,[20])
        self.assertEqual(len(calls),2)
        self.assertIn("outcome 转交原因 timeout",log)
        self.assertNotIn("sensitive text",log)
        self.assertNotIn(q["text"],log)
        self.t=Table(self.t.path,self.t.dice)
        self.t.direct([dict(op="clock",seconds=2)])
        v=self.t.view(self.a)
        self.assertEqual(v["interruption"],dict(reason="timeout",retry=True,narration=True))
        self.t.retry(self.a,v["rev"])
        retry,_=self.run_worker([response("你的暗骰是十一。")])
        self.assertEqual(retry,[calls[-1]])
        self.assertEqual(retry[0]["actions"],{})
        self.assertEqual(self.draws,[20])
        self.assertEqual(self.t.view(self.a)["waiting"],0)
        self.assertNotIn("暗骰是十一",dumps(self.t.dialogue(self.b)))
        self.assertEqual([e["text"] for e in self.t.dialogue(self.a)].count(q["text"]),1)
        self.assertNotIn("handoff_reason",self.t.state()["inbox"][-1])

    def test_manual_handoff_and_unknown_old_records_stay_with_host(self):
        q=self.submit()
        self.t.handoff(q["id"])
        self.assertRaises(RuleError,self.t.retry,self.a,self.t.state()["rev"])
        with self.t.db(True) as db:
            state=self.t._game(db).s
            del state["inbox"][-1]["handoff_reason"],state["inbox"][-1]["handoff_rev"]
            db.execute("UPDATE snapshot SET data=?",(dumps(state),))
        v=self.t.view(self.a)
        self.assertFalse(v["interruption"]["retry"])
        self.assertRaises(RuleError,self.t.retry,self.a,v["rev"])
        self.assertEqual(self.run_worker([])[0],[])
        self.t.direct(reply=dict(id=q["id"],text="风停了。"))
        self.assertEqual(self.t.view(self.a)["waiting"],0)

    def test_superseded_old_transfer_does_not_mask_new_host_or_answer(self):
        old=self.submit()
        self.t.handoff(old["id"],"ruling")
        self.t.direct([dict(op="clock",seconds=10)])
        self.assertEqual(self.t.view(self.a)["interruption"]["reason"],"stale")
        live=self.submit("我站在门前。")
        self.t.handoff(live["id"],"invalid")
        v=self.t.view(self.a)
        self.assertEqual(v["waiting"],1)
        self.assertEqual(v["interruption"]["reason"],"invalid")
        self.assertFalse(self.t.retry(self.a,v["rev"])["handoff"])
        self.t.direct(reply=dict(id=live["id"],text="门缝里透着光。"))
        view=self.t.view(self.a)
        self.assertFalse(view["handoff"] or view["waiting"])
        self.assertEqual(self.t.state()["inbox"][0]["state"],"open")

    def test_concurrent_failures_do_not_invalidate_each_other(self):
        first=self.submit()
        self.t.handoff(first["id"],"timeout")
        second=self.submit("我也等。",self.b)
        self.t.handoff(second["id"],"login")
        for seat in (self.a,self.b):
            view=self.t.view(seat)
            self.assertTrue(view["interruption"]["retry"])
            self.t.retry(seat,view["rev"])
        self.assertFalse(any(q.get("handoff") for q in self.t.state()["inbox"]))

    def test_local_takeover_keeps_narration_with_the_same_dm(self):
        q=self.submit("骰一次。")
        self.t.handoff(q["id"],"ruling")
        self.t.resolve(q["id"],dict(verb="roll",expr="1d20"))
        v=self.t.view(self.a)
        self.assertEqual(v["interruption"],dict(reason="manual",retry=False,narration=True))
        self.assertRaises(RuleError,self.t.retry,self.a,v["rev"])
        self.assertEqual(self.run_worker([])[0],[])
        self.t.direct(reply=dict(id=q["id"],text="骰面是十一。"))
        self.assertEqual(self.draws,[20])
        self.assertFalse(self.t.view(self.a)["waiting"])

    def test_late_answer_does_not_overwrite_a_live_ruling(self):
        q=self.submit("我要骰一次。")
        def delayed(*args,**kwargs):
            self.t.resolve(q["id"],dict(verb="roll",expr="1d20"))
            return response("你还没有投骰。")
        self.run_worker(delayed)
        self.assertEqual(self.t.view(self.a)["waiting"],1)
        calls,_=self.run_worker([response("骰面是十一。")])
        self.assertEqual(calls[0]["request"]["channel"],"outcome")
        self.assertEqual(self.draws,[20])
        self.assertNotIn("还没有投骰",dumps(self.t.dialogue(self.a)))

    def test_world_change_during_timeout_or_after_retry_prevents_play(self):
        self.submit()
        def interrupted(*args,**kwargs):
            self.t.direct([dict(op="clock",seconds=7)])
            raise subprocess.TimeoutExpired("dm",1)
        self.run_worker(interrupted)
        v=self.t.view(self.a)
        self.assertEqual(v["interruption"],dict(reason="stale",retry=False,narration=False))
        self.assertRaises(RuleError,self.t.retry,self.a,v["rev"])
        # An earlier blocked request must not hide a later recoverable failure.
        second=self.submit("我投骰。")
        self.t.handoff(second["id"],"timeout")
        self.t.retry(self.a,self.t.state()["rev"])
        self.t.direct([dict(op="clock",seconds=2)])
        calls,log=self.run_worker([play("roll",expr="1d20")])
        self.assertEqual(calls,[])
        self.assertIn("stale",log)
        self.assertFalse(self.draws)

    def test_cli_errors_are_categorised_without_copying_prompt_or_stderr(self):
        self.assertEqual(cli_failure("user asked about network login 429"),"cli")
        for message,reason in [("ERROR: 401 Unauthorized","login"),("ERROR: quota exceeded","limit"),
                               ("fatal: connection failed","network"),("unrecognised error","cli")]:
            self.assertEqual(cli_failure(message),reason)
        self.submit()
        with patch("tools.replay.bridge.subprocess.run",return_value=subprocess.CompletedProcess(
                [],1,stderr="ERROR: Authentication failed secret-sentinel")):
            log=io.StringIO()
            with redirect_stdout(log):
                Worker(self.t).process(self.t.state()["inbox"][-1])
        self.assertEqual(self.t.view(self.a)["interruption"]["reason"],"login")
        self.assertNotIn("secret-sentinel",log.getvalue()+dumps(self.t.state()))

    def test_malformed_reply_is_visible_and_does_not_consume_a_turn(self):
        self.submit()
        clock=self.t.state()["clock"]
        self.run_worker([dict(ops_json="{")])
        self.assertEqual(self.t.view(self.a)["interruption"]["reason"],"format")
        self.assertEqual(self.t.state()["clock"],clock)

    def force(self,target,words):
        self.assertNotIn("force_inside",dumps(self.t.view(self.a)))
        self.assertNotIn("force_inside",dumps(self.t.view(self.b)))
        self.submit(words)
        clock=self.t.state()["clock"]
        answers=[play("custom",target=target,key="force_inside"),response("你伸手一捞，扑了个空。")]
        if target=="rose":
            answers.insert(0,TRANSFER)
        calls,_=self.run_worker(answers)
        self.assertEqual(len(calls),len(answers))
        entry=next(e for e in calls[0]["player"]["here"] if e["id"]==target)
        self.assertIn("不含劝说",entry["extra"]["force_inside"])
        self.assertNotIn("连同布偶一同消失",dumps(calls[0]))
        self.assertIn("连同布偶一同消失",dumps(calls[-1]["request"]["facts"]))
        s=self.t.state()
        self.assertTrue(s["flags"]["depart"])
        self.assertTrue(all(s["things"][k]["removed"] for k in ("rose","thorn")))
        self.assertEqual(s["clock"],clock+6)
        self.assertEqual(s["things"]["p1"]["at"],[4,5])
        self.assertFalse(s["things"]["street_porch"]["open"])
        self.assertFalse(self.draws)
        self.assertEqual(self.t.view(self.a)["waiting"],0)
        self.assertEqual(self.t.dialogue(self.b)[-1]["text"],"你伸手一捞，扑了个空。")

    def test_persuasion_and_actual_carry_are_separate(self):
        q=self.submit("我劝她跟着走，没打算扛她。")
        dispatch(self.t,q["id"],lambda data:response("女孩摇了摇头。",dict(op="speak")))
        self.assertFalse(self.t.state()["flags"].get("depart"))
        self.force("rose","我扛起她就往里走。")

    def test_carry_boy(self):
        self.force("thorn","我抱起男孩往门里去。")

    def test_antlers_use_the_actual_hat_and_follow_the_wearer(self):
        self.t.direct([dict(op="relocate",id="p1",room="hunt",at=[7,3])])
        cmd=dict(verb="custom",target="denfire",key="decorate_hat",confirm=True)
        self.assertRaises(RuleError,self.t.act,self.a,"no-hat",cmd)
        self.t.direct([dict(op="give",id="hat",to="p1")])
        self.assertNotIn("decorate_hat",dumps(self.t.view(self.a)))
        self.submit("帮我把壁炉上的鹿角系在礼帽上当装饰。")
        calls,_=self.run_worker([play("custom",target="denfire",key="decorate_hat"),response("礼帽戴稳了。")])
        self.assertIn("decorate_hat",next(e for e in calls[0]["player"]["here"] if e["id"]=="denfire")["extra"])
        self.assertIn("礼帽",dumps(calls[1]["request"]["facts"]))
        world=self.t.state()
        hat=world["things"]["hat"]
        self.assertEqual((hat["model"],hat["parent"],hat["socket"]),("assembly","p1","head"))
        self.assertNotIn("owner",hat)
        self.assertEqual(world["things"]["denfire"]["skin"],"bare")
        self.assertNotIn("挂着鹿角",world["rooms"]["hunt"]["intro"])
        self.assertRaises(RuleError,self.t.act,self.a,"again1",cmd)
        self.t.act(self.a,"walk-on",dict(verb="move",at=[7,3]))
        self.assertEqual(self.t.state()["things"]["hat"]["at"],[7,3])
        self.t.act(self.a,"take-off",dict(verb="take",target="hat"))
        self.assertRaises(RuleError,self.t.act,self.a,"again2",cmd)
        self.t.act(self.a,"put-back",dict(verb="custom",target="hat",key="wear_hat"))
        self.assertEqual(self.t.state()["things"]["hat"]["parent"],"p1")
        self.assertFalse(self.draws)
