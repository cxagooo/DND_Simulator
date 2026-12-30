"""Opt-in, synthetic Codex trial. No campaign, local seat or user transcript is read."""
from argparse import ArgumentParser
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server.agent import AgentWorker,trace
from server.store import Table
from server.world import blank
from tools.agent_live import Live


def scene():
    return dict(version=1,id="test_rain",title="雨棚下的包裹",default="main",
        starts={"main":dict(room="market",at=[2,3])},
        rooms=[dict(id=k,name=name,floor="地面",size=[8,7],origin=origin,light="bright",intro=intro)
               for k,name,origin,intro in [
                   ("market","棚下",[0,0],"雨落在油布篷上。"),
                   ("office","账房",[8,0],"雨点敲打着窗棂。")]],
        things=[
            dict(id="hatch",kind="door",name="厚木门",model="door",pair="exit",room="market",wall="E",at=[7,3]),
            dict(id="exit",kind="door",name="门",model="door",pair="hatch",room="office",wall="W",at=[0,3]),
            dict(id="case",kind="container",name="上锁的铜匣",model="chest",room="market",at=[3,3],
                 desc="锁眼周围磨得发亮。"),
            dict(id="stone",kind="item",model="relic",name="翡翠章",inside="case"),
        ],
        meta=dict(instructions="账房的厚门关着。雨大，人声隔门听不清。棚下说话仍可彼此听清。铜匣上锁，开锁需由玩家本人进行一次灵巧检定，此人加值 +3，DC 12。无论成败消耗一枚一次性铜针。成功时打开匣子，能看到里面的翡翠章。失败时仍锁着。铜匣旁的玩家知道这一点。"))


def trial():
    with TemporaryDirectory(prefix="vesper-rain-") as tmp:
        m=scene()
        t=Table(Path(tmp)/"table.sqlite")
        t.create(blank(m),module=m)
        a,b,c=[t.invite() for _ in range(3)]
        for token,name in ((a,"阿葵"),(b,"齐安"),(c,"小蛮")):
            t.join(token,name)
        t.direct([dict(op="relocate",id="p2",room="market",at=[2,4]),
                  dict(op="relocate",id="p3",room="office",at=[3,3]),
                  dict(op="resource",id="p1",key="铜针",value=2)])
        w=AgentWorker(t,factory=Live)
        def process():
            w.process(t.state()["inbox"][-1])
            q=t.state()["inbox"][-1]
            print("turn",q["state"],trace(t).get("route"),trace(t).get("reason"),flush=True)
            for token in (a,b,c):
                print(t.view(token)["me"]["name"],[row["text"] for row in t.dialogue(token,q["event"]-1)],flush=True)
            assert q["state"]=="answered","unfinished request"
        try:
            t.declare(a,"private-words","我凑到齐安耳边说「暗号是蓝枣」。")
            process()
            assert any("蓝枣" in row["text"] for row in t.dialogue(b)),"missing whisper"
            assert not any("蓝枣" in row["text"] for row in t.dialogue(c)),"private words leaked"
            t.declare(a,"case-unlock","我用一根铜针试着撬开这个铜匣。")
            process()
            v=t.view(a)
            assert v["ticket"].get("roll_now") and v["me"]["resources"]["铜针"] in (1,2)
            t.roll_check(a,"check-case",v["rev"],v["ticket"]["id"])
            result=t.state()["inbox"][-1]["check"]
            print("actual throw",result["dice"],flush=True)
            w.close()
            w=AgentWorker(t,factory=Live)
            process()
            print("card",t.view(a)["me"]["resources"],"open",t.state()["things"]["case"].get("open",False),flush=True)
            assert t.view(a)["me"]["resources"]["铜针"]==1
            assert bool(t.state()["things"]["case"].get("open"))==(result["dice"]["total"]>=12)
            assert len([e for e in t.history() if "dice" in e])==1
            assert not any("蓝枣" in row["text"] for row in t.dialogue(c))
            print("BOARD LIVE PASS")
        finally:
            w.close()


if __name__=="__main__":
    parser=ArgumentParser()
    parser.add_argument("--real-codex",action="store_true",required=True)
    parser.parse_args()
    trial()
