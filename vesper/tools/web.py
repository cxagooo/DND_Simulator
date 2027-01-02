"""Run real Chromium on disposable tables with a deterministic DM, never Codex."""
import argparse
from contextlib import ExitStack, contextmanager
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from types import SimpleNamespace
from urllib.parse import urlencode

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server.httpd import Host
from server.store import DEFAULT, ROOT, Table
from server.world import load_module
from server.primitives import Dice
from tools.test_host import serve,play,fake_dictation

def decide(pid,text):
    if text=="伊莲·渡灯开启神圣感知，探查周围。":
        return "进入测试战斗。",dict(op="track",order=["p1","p2","p3"],active="p1",round=1)
    if text.startswith("【物品转移】"):
        assert pid=="p1" and "米欧〔p2〕" in text and "标枪〔p1_g3〕 ×3、口粮〔p1_g6〕 ×4" in text
        return play("sequence",steps=[dict(verb="give",target="p1_g3",to="p2",count=3),
                                      dict(verb="give",target="p1_g6",to="p2",count=4)])
    if text.startswith("【装备调整】"):
        assert pid=="p1" and "主手（main） 空 → 长剑〔p1_g2〕" in text and "副手（off） 提灯圣徽盾〔p1_g1〕 → 空" in text
        return "你把盾背好，拔出了长剑。",dict(op="loadout",id=pid,slots=dict(main="p1_g2",off=None))
    if "打开彩玻璃双开门" in text:
        return play("open",target="foyer_hall")
    if "关上通往前厅的门" in text:
        return play("close",target="hall_foyer")
    if "打开短廊的门" in text:
        return play("open",target="hall_kitchen")
    match=re.search(r"走到(红石大厅|厨房)的第 (\d+) 列第 (\d+) 行",text)
    if match:
        return play("move",room="hall" if match[1]=="红石大厅" else "kitchen",at=[int(match[2])-1,int(match[3])-1])
    if "翻个跟头" in text:
        return "投一次体操。",dict(op="check",label="体操检定",dc=11,expr="1d20+1",
                  mode=0,success="站稳了。",failure="摔坐在地。")
    if "投掷 1d20" in text:
        return play("roll",expr="1d20")
    if "施放光亮术" in text:
        return play("light")
    if "木衣柜" in text:
        return play("open",target="wardrobe")
    if "穿衣镜" in text:
        return play("inspect",target="mirror")
    if "单扇木门" in text:
        return play("open",target="bedroom_nursery")
    if "为先攻投骰" in text:
        return play("answer",choice="roll")
    if "施放圣火术" in text:
        return play("flame",target="shade")
    if "结束回合" in text:
        return play("end")
    if text=="我原地等一等。":
        return "屋里静了下来。",None
    if text=="我只是在试试。":
        return "没什么动静。",None
    raise AssertionError(text)

@contextmanager
def review_desk(path):
    from server.agent import AgentWorker
    from server.world import blank
    from tools.agent_live import scene
    table=Table(path/"table.sqlite")
    module=scene()
    table.create(blank(module),module=module)
    for i,name in enumerate(("夏","雪")):
        seat=table.invite()
        table.join(seat,name,role=i)
        table.declare(seat,"question-"+str(i),("窗外有什么？","我听见什么？")[i])
    table.declare(seat,"question-2","再等一会儿。")
    third=table.state()["inbox"][-1]["id"]
    table.declare(seat,"question-3","刚才发错了。")
    table.declare(seat,"question-4","这条也撤回。")
    class Offline:
        def __init__(self,*_): pass
        def open(self,*_): return "co-dm"
        def turn(self,text,call,**kwargs):
            if "让工匠提醒雪" in text:
                result=call("vesper_reply",dict(audience="p2",text="工匠说：「小心台阶。」",
                    ops=[dict(op="flag",key="warned",value=True)]))
                assert result["delivered_to"]==["p2"]
                return json.dumps(dict(text="提醒已送达。"))
            assert [q["id"] for q in table.state()["inbox"] if q["state"]=="open"]==[third]
            call("vesper_adjudicate",dict(ops=[dict(op="clock",seconds=5)]))
            return json.dumps(dict(audience="self",text="五秒后，风停了。"))
        def close(self): pass
    with Host(table,bridge="codex") as host:
        host.dictation.transcribe=fake_dictation
        host.worker=worker=AgentWorker(table,co_dm=True,factory=Offline)
        worker.start()
        Thread(target=host.serve_forever,daemon=True).start()
        try:
            yield worker.review.url("http://127.0.0.1:"+str(host.server_port))
            assert len(worker.agents.overview()["calls"])==2
            assert table.state()["flags"]["warned"]
            assert "小心台阶" in str(table.dialogue(seat))
            assert "提醒已送达" not in str(table.dialogue(seat))
            assert table.state()["clock"]==5
            assert not worker.review.auto_approve
            assert not any(q["state"]=="open" for q in table.state()["inbox"])
            assert [q["state"] for q in table.state()["inbox"][-2:]]==["cancelled","cancelled"]
            assert "我听一听。" not in str(table.dialogue(seat))
            assert "我只是在试试。" in str(table.dialogue(seat))
        finally:
            worker.stop.set()
            worker.join(5)
            host.shutdown()

@contextmanager
def example(path,start,draws,module=DEFAULT):
    counter=iter(draws)
    table=Table(path/"table.sqlite",Dice(lambda sides:min(sides,next(counter,11))))
    table.create(load_module(module,start))
    tokens=[table.invite() for _ in range(3)]
    table.join(tokens[0],role=0)
    table.join(tokens[1],role=1)
    host=Host(table,bridge="codex")
    host.dictation.transcribe=fake_dictation
    host.local_seats=tokens[:2]
    from server.agent_calls import AgentDesk
    host.worker=SimpleNamespace(agents=AgentDesk(table,"xhigh"))
    url="http://127.0.0.1:"+str(host.server_port)+"/"
    Thread(target=host.serve_forever,daemon=True).start()
    finish=serve(table,decide,interrupt_once="我原地等一等。")
    try:
        with host.worker.agents.call(SimpleNamespace(),"route","demo") as audit:
            audit("turn/start",dict(input=[dict(text="隐藏的调用原文 <raw>")]))
            audit("item/agentMessage/delta",dict(itemId="test",delta="进行中的原始输出"))
            yield table,dict(url=url,authed=url+"#"+urlencode({"seat":tokens[:2]},doseq=True),guest=tokens[2])
    finally:
        host.shutdown()
        host.server_close()
        finish()

@contextmanager
def launcher(tmp,packed=False):
    env={k:v for k,v in os.environ.items() if not k.startswith(("VESPER_","GODOT_","PYTHONPATH"))}
    env.update(VESPER_TABLES=str(tmp/"lobby"),PYTHONUNBUFFERED="1")
    cwd=ROOT
    entry=["run","--web"]
    if packed:
        from zipfile import ZipFile
        from tools.web_pack import bundle
        with ZipFile(bundle(tmp/"release.zip")) as z:
            z.extractall(tmp)
        cwd=tmp/"vesper-web"
        entry=["启动网页.py"]
    args=[sys.executable,*entry,"--manual","--no-open","--port","0"]
    proc=subprocess.Popen(args,env=env,cwd=cwd,stdout=subprocess.PIPE,text=True)
    try:
        link=next(line.strip() for line in proc.stdout if line.startswith("http://"))
        yield link
    finally:
        proc.terminate()
        proc.wait(timeout=10)
        proc.stdout.close()

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,default=ROOT/".local"/"qa")
    parser.add_argument("--full",action="store_true",help="also render each room and all public models")
    parser.add_argument("--only",choices=["hall","bedroom","lobby","gallery","party","dm","equipment","transfer","shortcuts"])
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix="vesper-chrome-") as td, ExitStack() as stack:
        td=Path(td)
        lobby=stack.enter_context(launcher(td,args.full))
        hall,a=stack.enter_context(example(td/"hall","foyer",[16,15]))
        bedroom,b=stack.enter_context(example(td/"bedroom","bedroom",[20,20,2,20,1,18,7,2,4]))
        spec=dict(only=args.only,foyer=a,bedroom=b,lobby=lobby,out=str(args.out.resolve()))
        if not args.only or args.only=="shortcuts":
            quick,urls=stack.enter_context(example(td/"shortcuts","main",[],ROOT/"modules"/"black_road.json"))
            quick.join(urls["guest"],role=2)
            spec["shortcuts"]=urls["authed"]+"&seat="+urls["guest"]
        if not args.only or args.only=="transfer":
            handoff,urls=stack.enter_context(example(td/"transfer","main",[],ROOT/"modules"/"black_road.json"))
            spec["transfer"]=urls["authed"]
        if not args.only or args.only=="equipment":
            gear,urls=stack.enter_context(example(td/"equipment","main",[],ROOT/"modules"/"black_road.json"))
            spec["equipment"]=urls["authed"]
        if not args.only or args.only=="dm":
            spec["dm"]=stack.enter_context(review_desk(td/"dm"))
        if args.full or args.only=="party":
            crowd,info=stack.enter_context(example(td/"party","foyer",[]))
            for i in range(2,10):
                crowd.join(crowd.invite(),role=i%4)
            spec["party"]=info["authed"]
        if args.full or args.only=="gallery":
            from server.game import Game
            from server.catalog import MODELS
            from tools.open_levels import boards
            spec["boards"]=[view for _,view in boards()]
            dice=Dice(lambda n:n)
            spec["rolls"]=[dice.roll(f"1d{n}") for n in (4,6,8,10,12,20,100)]
            spec["rolls"].append(dice.roll("1d20+4",1))
            g=Game(load_module(DEFAULT))
            g.add_player(role=0)
            spec["rooms"]=[]
            for room in g.rooms:
                player=g.player("p1")
                player.update(room=room,at=g.free_at(room,[3,3]),visited=[room])
                spec["rooms"].append(g.view("p1"))
            spec["models"]=MODELS
        cp=subprocess.run(["node","tools/web.cjs"],input=json.dumps(spec),text=True,cwd=ROOT,timeout=330)
        if cp.returncode:
            raise SystemExit(cp.returncode)
        if "shortcuts" in spec:
            state=quick.state()
            assert len(state["inbox"])==1 and state["inbox"][0]["state"]=="answered"
            assert state["things"]["p1"]["resources"]["神圣感知"]==4
        if "transfer" in spec:
            state=handoff.state()
            assert len(state["inbox"])==1 and state["inbox"][0]["state"]=="answered"
            assert state["things"]["p1_g3"]["count"]==2 and state["things"]["p1_g6"]["count"]==6
            received={e["name"]:e.get("count",1) for e in state["things"].values() if e.get("owner")=="p2"}
            assert received["标枪"]==3 and received["口粮"]==4
        if "equipment" in spec:
            state=gear.state()
            assert state["things"]["p1"]["equip"]=="p1_g2" and not state["things"]["p1"]["shield"]
            assert len(state["inbox"])==1
        if args.only:
            print("WEB TEST PASSED · "+args.only)
            return
        a=hall.state()
        assert a["things"]["p1"]["room"]=="hall"
        assert not a["things"]["foyer_hall"]["open"]
        assert a["things"]["hall_kitchen"]["open"]
        assert len([q for q in a["inbox"] if q.get("check")])==1
        assert all(q["state"]!="open" for q in a["inbox"])
        assert bedroom.state()["things"]["wardrobe"]["open"]
        print("WEB TEST PASSED · isolated temporary tables only")

if __name__=="__main__":
    main()
