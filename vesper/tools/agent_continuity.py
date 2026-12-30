"""Paid, opt-in end-to-end trial. A fictional lamp, a forgotten promise and a real roll."""
import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server.agent import AgentWorker,trace
from server.agent_context import history
from server.store import Table,dumps
from server.world import blank
from tools.agent_live import Live

PHRASE="白鹭不落第三根桩"

def lantern():
    return dict(version=1,id="lighthouse",title="芦汀守灯人",default="main",
        starts=dict(main=dict(room="tower",at=[3,3])),
        rooms=[dict(id="tower",name="塔顶",floor="堤岸",size=[7,7],theme="stone",light="dim",
                    intro="雨水沿塔窗流下来，铜风灯的提柄轻轻敲着玻璃。")],
        things=[dict(id="lamp",name="铜风灯",kind="prop",model="lantern",room="tower",at=[3,2],
                     desc="铜扣上刻着一根芦苇。底盖卡死了。")],
        meta=dict(instructions="风灯认得守灯人同旅客私下约好的短句。亲手按下铜扣说对了，灯会亮起来。"
             "一只青绿、一只琥珀色的光蛾从灯顶飞出，绕着灯各自起伏盘旋，直到灯灭。"
             "这个地点没有现成的光蛾造型。要取下风灯底盖而不弄弯铜片，需要一次 DC 12、加值 +2 的巧手检定。"
             "成功则底盖取下，露出内壁的鱼纹，失败则铜片变形，不能重试。"))

def trial(out,model,effort):
    out.mkdir(parents=True,exist_ok=False)
    with TemporaryDirectory(prefix="vesper-light-") as td:
        table=Table(Path(td)/"table.sqlite")
        m=lantern()
        table.create(blank(m),module=m)
        token=table.invite()
        table.join(token,"白榆")
        table.direct([dict(op="journal",to="p1",text=f"守灯人把短句写在你掌心。『铜风灯的暗语是「{PHRASE}」。可别跟别人说。』")])
        for block in range(10):
            table.direct([dict(op="journal",to="p1",text=f"渡口水位记录第 {block*60+i+1} 笔，潮水漫过了系船柱。")
                          for i in range(60)])
        assert PHRASE not in dumps(table.state()) and PHRASE not in dumps(history(table,recent=True,limit=250))
        def step(n,line,worker):
            v=table.view(token)
            if line is None:
                t=v["ticket"]
                assert t["kind"]=="check" and t["roll_now"]
                check=table.roll_check(token,"light-roll",v["rev"],t["id"])
                print("die",check["receipt"]["dice"])
            else:
                table.declare(token,"spoken-"+str(n),line)
            q=table.state()["inbox"][-1]
            before=time.monotonic()
            worker.process(q)
            v=table.view(token)
            info=trace(table)
            print(n,round(time.monotonic()-before,1),info.get("model"),info.get("effort"),
                  info.get("status"),info.get("reason"),"resumed",info.get("resumed"),info.get("tools"))
            assert not v["waiting"],"unfinished"
            msg=v["dialogue"][-1]["text"]
            print("DM",msg)
            (out/f"round-{n}.json").write_text(dumps(dict(text=msg,host=info,request=table.state()["inbox"][-1])),
                                               encoding="utf-8")
            return msg,info
        first=AgentWorker(table,model=model,effort=effort,factory=Live)
        try:
            text,info=step(1,"守灯人以前跟我约的暗语是什么来着？先别碰灯。",first)
            assert PHRASE in text and "vesper_read" in info["tools"],"archived phrase not recovered"
        finally:
            first.close()
        w=AgentWorker(table,model=model,effort=effort,factory=Live)
        w.artwork.start()
        try:
            text,info=step(2,"我按住铜扣，低声念出那句暗语。",w)
            assert info["resumed"]
            step(3,"我小心地把卡死的底盖取下来，尽量别弄弯铜片。",w)
            if table.view(token).get("ticket",{}).get("kind")=="check":
                step(4,None,w)
            deadline=time.monotonic()+620
            while w.artwork.next_job() and time.monotonic()<deadline:
                w.stop.wait(.5)
        finally:
            w.stop.set()
            w.artwork.join(8)
            w.close()
        print("atelier",trace(table)["atelier"])
        final=table.view(token)
        (out/"final-view.json").write_text(dumps(final),encoding="utf-8")
        (out/"design.json").write_text(dumps(table.setting("atelier",{})),encoding="utf-8")
        assert any(e.get("visuals") for e in final["here"]),"no visual delivered"
        assert "check" in table.state()["inbox"][-1],"no check completed"
        print("LIVE PASS · archived memory · resume · engine delivery · check · real dice")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--real-codex",action="store_true",required=True,help="Uses the local account and model quota.")
    p.add_argument("--model")
    p.add_argument("--effort")
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    trial(a.out,a.model,a.effort)
