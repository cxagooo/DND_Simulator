"""Opt-in conversation on the packaged local web launcher with the actual CLI defaults."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.parse import parse_qs,urlsplit
from urllib.request import urlopen,Request
from zipfile import ZipFile


def ferry():
    return dict(version=1,id="ferry_trial",title="苇洲夜渡",default="main",
        starts=dict(main=dict(room="dock",at=[4,4])),
        rooms=[dict(id="dock",name="东岸码头",floor="河岸",size=[9,9],theme="stone",light="dim",
                    intro="夜雨刚停。岸边的姑娘朝对岸的芦苇荡指了指，那里有人在喊救命。")],
        things=[dict(id="keeper",kind="npc",name="撑船的姑娘",model="villager",room="dock",at=[3,4],
                     desc="她正抓着岸边绞盘的刹把，另一头系着一艘正在卸货的驳船。"),
                dict(id="skiff",kind="prop",name="小划子",model="boat",room="dock",at=[6,5],
                     desc="两支短桨搁在船里，缆绳松松地套在木桩上。")],
        meta=dict(instructions="撑船的姑娘正在靠手力压住绞盘刹把。退潮水急，她一松手，卸货的驳船就会漂走，板上还有两个脚夫。"
             "她很会游水，村里人都知道，跟落水者不相识。小划子是她的，愿意借给玩家。没有人来接班。"
             "这是普通人的码头，没有怪物、法术或隐藏的伏兵。"))


def main(archive,out):
    out.mkdir(parents=True,exist_ok=False)
    with TemporaryDirectory(prefix="vesper-ferry-") as td:
        base=Path(td)
        with ZipFile(archive) as release:
            release.extractall(base)
        env=dict(os.environ,VESPER_TABLES=str(base/"fiction"),PYTHONUNBUFFERED="1",PYTHONDONTWRITEBYTECODE="1")
        work=base/"vesper-web"
        module=base/"ferry.json"
        module.write_text(json.dumps(ferry(),ensure_ascii=False),encoding="utf-8")
        args=[sys.executable,"启动网页.py","--no-open","--port","0","-t","试演","--module",str(module)]
        for i,line in enumerate(("我冲她喊，快，跟我一起划过去救人！","你不是全镇水性最好的吗？怕什么啊，快上船！","行，借我小划子。我自己过去。先走到船边。")):
            with subprocess.Popen(args,cwd=work,env=env,stdout=subprocess.PIPE,text=True) as host:
                try:
                    url=urlsplit(next(x.strip() for x in host.stdout if x.startswith("http://")))
                    key=parse_qs(url.fragment)["host"][0]
                    def send(path,token=key,**payload):
                        req=Request("http://"+url.netloc+path,data=json.dumps(payload).encode(),headers={
                                      "Content-Type":"application/json","Authorization":"Bearer "+token})
                        with urlopen(req,timeout=5) as r:
                            return json.load(r)["data"]
                    token=send("/desk")["seats"][0]
                    view=send("/join",token)
                    start=time.monotonic()
                    print("玩家",line,flush=True)
                    send("/declare",token,uid=f"fiction-{i}",rev=view["rev"],text=line)
                    while time.monotonic()-start<500:
                        view=send("/view",token)
                        assert not view.get("handoff"),view.get("interruption")
                        if not view["waiting"]:
                            break
                        time.sleep(.35)
                    assert not view["waiting"]
                    print("DM",view["dialogue"][-1]["text"],flush=True)
                    for _ in range(100):
                        status=json.loads(subprocess.check_output([sys.executable,"dm","-t","试演","agent"],
                                                                cwd=work,env=env,timeout=6))
                        if status.get("status")=="ready":
                            break
                        time.sleep(.5)
                    print("elapsed",round(time.monotonic()-start,1),"model",status.get("model"),
                          "effort",status.get("effort"),"resumed",status.get("resumed"),
                          "tools",status.get("tools"),"at",view["me"]["at"],flush=True)
                    assert status["status"]=="ready" and status["resumed"]==bool(i)
                    assert "vesper_reply" in status["tools"]
                    assert not status["book"] and "vesper-voice" in status["skills"]
                    (out/f"round-{i+1}.json").write_text(json.dumps(dict(host=status,view=view),ensure_ascii=False),encoding="utf-8")
                finally:
                    if host.poll() is None:
                        host.send_signal(signal.SIGINT)
                        try:
                            host.wait(timeout=10)
                        except subprocess.TimeoutExpired:
                            host.kill()
            args=args[:args.index("--module")] if "--module" in args else args
        assert view["me"]["at"]!=[4,4] and view["room"]["id"]=="dock"
        print("LIVE RELEASE PASS · actual launcher · original dialogue · CLI defaults · two restarts · move")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--real-codex",action="store_true",required=True,help="Uses the local account and model quota.")
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    main(a.archive,a.out)
