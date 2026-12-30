"""Four separate Godot game processes as four devices in one local game."""
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server.render import engine
from server.store import ROOT, Table, DEFAULT
from server.world import load_module
from server.httpd import Host
from test_host import serve,play

def check():
    with TemporaryDirectory() as d:
        root=Path(d)
        table=Table(root/"test.sqlite")
        table.create(load_module(DEFAULT,"bedroom"))
        keys=[table.invite() for _ in range(4)]
        for n,key in enumerate(keys):
            table.join(key,role=n)
        host=Host(table)
        Thread(target=host.serve_forever,daemon=True).start()
        def decide(pid,text):
            if text=="ready-"+pid:
                return "private-"+pid,None
            if text=="ground-"+pid:
                return "好。",None
            assert "老祖宗" in text,text
            if "交给琥珀" in text:
                return play("give",target="elder",to="p2")
            if "展示画像" in text:
                return play("custom",target="elder",key="show")
            if "拿在手中" in text:
                return play("equip",target="elder")
            if "放下" in text:
                return play("drop",target="elder")
            if "拾取" in text:
                return play("take",target="elder")
            raise AssertionError(text)
        finish=serve(table,decide)
        children=[]
        try:
            for i,key in enumerate(keys,1):
                directory=root/f"seat-{i}"
                directory.mkdir()
                env={k:v for k,v in os.environ.items() if not k.startswith("VESPER_")}
                env.update(VESPER_PEER=f"p{i}",VESPER_PEER_CODE=key,VESPER_SEATS=json.dumps([]),
                           VESPER_URL=f"http://127.0.0.1:{host.server_port}",XDG_DATA_HOME=str(directory),
                           XDG_CONFIG_HOME=str(directory),XDG_CACHE_HOME=str(directory))
                cmd=[engine(),"--path",str(ROOT/"client"),"--headless","--audio-driver","Dummy","-s","res://tests/peers.gd"]
                children.append(subprocess.Popen(cmd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True))
            ok=True
            for child in children:
                logs=child.communicate(timeout=45)[0]
                print(logs)
                ok=ok and "PEER TEST PASSED" in logs and "ERROR:" not in logs and child.returncode==0
            assert ok,"One or more clients failed"
            state=table.state()
            assert state["things"]["elder"]["owner"]=="p3"
            assert len(state["inbox"])==13 and all(q["state"]=="answered" for q in state["inbox"])
            print("FOUR CLIENTS PASSED · 4 private messages · one item · correct final owner")
        finally:
            for child in children:
                if child.poll() is None:
                    child.terminate()
                    child.wait(timeout=5)
            host.shutdown()
            host.server_close()
            finish()

if __name__=="__main__":
    check()
