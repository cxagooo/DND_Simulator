"""Loopback-only integration with a deterministic independent throw source."""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server.store import ROOT, DEFAULT, Table
from server.world import load_module
from server.primitives import Dice
from server.httpd import Host
from test_host import serve,play,fake_dictation

def main():
    with tempfile.TemporaryDirectory(prefix="vesper-check-") as tmp:
        env=os.environ.copy()
        env.update(XDG_DATA_HOME=tmp,XDG_CONFIG_HOME=tmp,XDG_CACHE_HOME=tmp,LIBGL_ALWAYS_SOFTWARE="1")
        values=iter([3,4,11,1,12,20,3,6])
        t=Table(Path(tmp)/"table.sqlite",Dice(lambda sides:next(values,1)))
        t.create(load_module(DEFAULT,"bedroom"))
        keys=[t.invite(),t.invite()]
        for i,k in enumerate(keys):
            t.join(k,role=i)
        h=Host(t,bridge="codex")
        h.dictation.transcribe=fake_dictation
        h.local_seats=keys
        from server.agent_calls import AgentDesk
        h.worker=SimpleNamespace(agents=AgentDesk(t,"xhigh"))
        threading.Thread(target=h.serve_forever,daemon=True).start()
        env.update(VESPER_URL="http://127.0.0.1:"+str(h.server_port),VESPER_SEATS=json.dumps(keys),VESPER_ROLE="0")
        def decide(pid,msg):
            if msg=="我原地等一等。":
                return "床帐纹丝不动。",None
            if "先不动手" in msg:
                return "她盯着战锤，暂时没有靠近。",dict(op="speak")
            if "第 5 列第 4 行" in msg:
                return play("move",at=[4,3])
            if "木衣柜" in msg:
                return play("open",target="wardrobe")
            if "2d6+2" in msg:
                return play("roll",expr="2d6+2")
            if "翻个跟头" in msg:
                return "请投体操，失败会摔倒。",dict(op="check",label="体操检定",dc=15,expr="1d20+1",
                     mode=0,success="站稳了。",failure="摔坐在地。")
            if "投骰" in msg:
                return play("answer",choice="roll")
            if "单扇木门" in msg:
                return play("open",target="bedroom_nursery")
            if "圣火术" in msg:
                return play("flame",target="shade")
            if "结束回合" in msg:
                return play("end")
            raise AssertionError(msg)
        done=serve(t,decide,interrupt_once="我原地等一等。")
        argv=[os.getenv("GODOT_BIN") or (str(ROOT/".tools"/"godot") if (ROOT/".tools"/"godot").is_file() else "godot"),
              "--path",str(ROOT/"client"),"--audio-driver","Dummy","-s","res://tests/online.gd"]
        if "--gl" in sys.argv:
            argv=["xvfb-run","-a","-s","-screen 0 1600x1000x24",*argv]
        else:
            argv.insert(1,"--headless")
        try:
            with h.worker.agents.call(SimpleNamespace(),"route","demo") as audit:
                audit("turn/start",dict(input=[dict(text="隐藏的调用原文 <raw>")]))
                audit("item/agentMessage/delta",dict(itemId="test",delta="进行中的原始输出"))
                proc=subprocess.run(argv,cwd=ROOT,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=65)
        finally:
            h.shutdown()
            h.server_close()
            done()
        print(proc.stdout)
        if proc.returncode or "SCRIPT ERROR" in proc.stdout or "ONLINE TEST PASSED" not in proc.stdout:
            return 1
    return 0

if __name__=="__main__":
    sys.exit(main())
