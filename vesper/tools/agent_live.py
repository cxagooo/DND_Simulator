"""Explicit opt-in only. Real Codex DM, a disposable fictional scenario and no game saves."""
import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server.agent import AgentWorker,trace
from server.agent_rpc import Codex
from server.store import Table,ROOT,dumps
from server.world import blank,fields

class Live(Codex):
    def turn(self,text,callback,**kwargs):
        start=time.monotonic()
        def timed(tool,args):
            print("call",round(time.monotonic()-start,1),tool,flush=True)
            try:
                value=callback(tool,args)
                print("ok",tool,flush=True)
                return value
            except Exception as ex:
                print("tool rejected",tool,type(ex).__name__,str(ex)[:120],flush=True)
                raise
        return super().turn(text,timed,**kwargs)

def scene():
    return dict(version=1,id="silver_fitting",title="银鸦工坊",default="main",
                starts=dict(main=dict(room="studio",at=[3,3])),
                rooms=[dict(id="studio",name="铠甲作坊",floor="庭院",size=[7,7],theme="stone",light="bright",
                            intro="工匠把刚修完的银甲立在木架上，朝你点点头。")],
                things=[dict(id="raven",name="银鸦板甲",model="armor",kind="prop",room="studio",at=[3,2],
                             block=True,desc="量身打造的银灰板甲，胸甲是展翅乌鸦，右肩系着一条靛青缎带。")],
                meta=dict(instructions="试装人熟练重甲，已获授权，费用已付，时间充足。换装占十分钟，不需要检定。此甲基础 AC 18，不含盾。银鸦和随风起伏的缎带尚无现成的穿戴造型。归还时要找的是西窗的学徒，玩家曾被告知这一点。"))

def trial(model,effort,out,turns):
    with TemporaryDirectory(prefix="vesper-fiction-") as td:
        t=Table(Path(td)/"trial"/"table.sqlite")
        m=scene()
        t.create(blank(m),module=m)
        token=t.invite()
        t.join(token,"白榆")
        prompts=["我把银鸦板甲穿好，系上右肩的蓝缎带。说好了第三声钟响就归还，帮我记在人物卡上。",
                 "我之前答应什么时候还？要找谁？先别脱。"]
        for index,line in enumerate(prompts[:turns]):
            w=AgentWorker(t,model=model,effort=effort,factory=Live)
            t.declare(token,"fiction"+str(index),line)
            then=time.monotonic()
            try:
                w.process(t.state()["inbox"][-1])
            finally:
                w.close()
            host=trace(t)
            v=t.view(token)
            print("round",index+1,round(time.monotonic()-then,1),"s",host.get("status"),host.get("stage"),
                  host.get("reason"),"resumed",host.get("resumed"),"tools",host.get("tools"),flush=True)
            print("card",v["me"]["ac"],"notes",v["me"]["notes"],"designs",list(t.state().get("designs",{})),flush=True)
            if v["waiting"]:
                raise SystemExit("Request still open")
            print("DM",v["dialogue"][-1]["text"],flush=True)
            if index==0:
                workshop=w.artwork
                workshop.start()
            if out:
                out.mkdir(exist_ok=True,parents=True)
                (out/f"turn-{index+1}.json").write_text(dumps(dict(host=host,view=v)),encoding="utf-8")
                (out/"design.json").write_text(dumps(t.setting("atelier",{})),encoding="utf-8")
        try:
            deadline=time.monotonic()+725
            while workshop.next_job() and time.monotonic()<deadline:
                time.sleep(.5)
        finally:
            workshop.worker.stop.set()
            workshop.join(6)
        print("atelier",trace(t)["atelier"],flush=True)
        if out:
            (out/"design.json").write_text(dumps(t.setting("atelier",{})),encoding="utf-8")
            (out/"final-view.json").write_text(dumps(t.view(token)),encoding="utf-8")
        print("FINISHED fictional campaign",flush=True)

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--real-codex",action="store_true",required=True,help="This calls the local Codex CLI and spends model quota.")
    cli.add_argument("--model")
    cli.add_argument("--effort")
    cli.add_argument("--out",type=Path)
    cli.add_argument("--turns",type=int,choices=(1,2),default=2)
    a=cli.parse_args()
    trial(a.model,a.effort,a.out,a.turns)
