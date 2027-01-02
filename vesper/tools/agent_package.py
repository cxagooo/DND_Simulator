"""Start the packaged launcher against a disposable Codex with a loopback model.

No account, existing CODEX_HOME or campaign is used. Optional archive argument
selects an already built Vesper release instead of building a temporary copy.
"""
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import time
from urllib.parse import parse_qs,urlsplit
from urllib.request import urlopen,Request
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.agent_wire import Responses,call,done,home
from tools.web_pack import bundle


def respond(n,data):
    if n==1:
        return call(n,"vesper_reply",text="钟楼的门闩松了。",audience="scene",pages=[
            dict(id="p1",key="约定",text="第三声钟响前。"),dict(id="gm",key="幕后",text="守钟人怕火。")])
    if n==3:
        return call(n,"vesper_read",source="character",player="p1")
    if n==4:
        return call(n,"vesper_reply",text="你说好在第三声响之前。",audience="self")
    return done(n)


def exercise(folder,env,table,index):
    cmd=[sys.executable,"启动网页.py","--no-open","--port","0","-t",table]
    if index==0:
        cmd+=["--start","gallery","--local","2"]
    else:
        cmd+=["--reconnect"]
    with subprocess.Popen(cmd,cwd=folder,env=env,stdout=subprocess.PIPE,text=True) as host:
        try:
            url=urlsplit(next(line.strip() for line in host.stdout if line.startswith("http://")))
            key=parse_qs(url.fragment)["host"][0]
            def post(path,token=key,**args):
                req=Request("http://"+url.netloc+path,data=json.dumps(args).encode(),headers={
                    "Content-Type":"application/json","Authorization":"Bearer "+token})
                with urlopen(req,timeout=4) as r:
                    return json.load(r)["data"]
            tk=post("/desk")["seats"][0]
            v=post("/join",tk)
            assert v["me"]["id"]=="p1"
            line=("试演第一轮-0601。","还记得我们的约定吗？")[index]
            post("/declare",tk,uid="packed-test-"+str(index),rev=v["rev"],text=line)
            for _ in range(150):
                v=post("/view",tk)
                assert not v.get("handoff"),v.get("interruption")
                if not v["waiting"]:
                    break
                time.sleep(.15)
            assert not v["waiting"],"launcher stopped answering"
            assert v["me"]["notes"]["约定"]=="第三声钟响前。"
            assert "守钟人怕火" not in str(v) and "dnd-dm" not in str(v)
            if not index:
                other=post("/view",post("/desk")["seats"][1])
                assert "钟楼的门闩" in str(other["dialogue"])
                assert "守钟人怕火" not in str(other) and "第三声钟响前" not in str(other)
            else:
                assert "第三声响之前" in str(v["dialogue"])
            for _ in range(15):
                info=json.loads(subprocess.check_output([sys.executable,"dm","-t",table,"agent"],
                                                       cwd=folder,env=env,timeout=5))
                if info["status"]=="ready":
                    break
                time.sleep(.2)
            assert info["status"]=="ready" and info["resumed"]==bool(index),info
            assert "vesper-dm" in info["skills"] and "vesper_reply" in info["tools"]
            assert "thread" not in info
            return tk
        finally:
            if host.poll() is None:
                host.send_signal(signal.SIGINT)
                try:
                    host.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    host.kill()


def main(archive=None):
    with TemporaryDirectory() as td,ThreadingHTTPServer(("127.0.0.1",0),Responses) as server:
        root=Path(td)
        isolated=root/"game-home"
        isolated.mkdir(mode=0o700)
        env=home(isolated,server)|dict(PYTHONDONTWRITEBYTECODE="1",PYTHONUNBUFFERED="1")
        env["VESPER_CODEX_HOME"]=env.pop("CODEX_HOME")
        env["HOME"]=str(root)
        server.posts=[]
        server.answer=respond
        Thread(target=server.serve_forever,daemon=True).start()
        with ZipFile(archive or bundle(root/"web.zip")) as z:
            assert not z.testzip()
            z.extractall(root)
        folder=root/"vesper-web"
        table="临时试演"
        a=exercise(folder,env,table,0)
        b=exercise(folder,env,table,1)
        server.shutdown()
        assert a==b and len(server.posts)==5
        assert list((isolated/"sessions").rglob("*.jsonl"))
        assert not (root/".codex"/"sessions").exists()
        assert "试演第一轮-0601" in str(server.posts[2]["input"])
        assert "第三声钟响前" in str(server.posts[3]["input"])
        assert "## module ·" in str(server.posts[0]["input"])
        db=folder/".local"/table
        assert "守钟人怕火" in (db/"dm-notes.md").read_text(encoding="utf-8")
        assert "第三声钟响前" in (db/"character-p1.md").read_text(encoding="utf-8")
        assert (db/"journal.md").read_text(encoding="utf-8").count("试演第一轮-0601")==1
        print("PACKAGED HOST PASS · two seats · public and private replies · restart · resume · cards and journal")


if __name__=="__main__":
    main(*sys.argv[1:])
