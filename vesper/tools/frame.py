"""Check the trusted CLI and MCP render path on a disposable seat."""
import base64
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server.store import ROOT, DEFAULT, Table
from server.world import load_module

def check(data):
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    assert struct.unpack(">II",data[16:24])==(1440,864)
    assert len(data)>50000

with tempfile.TemporaryDirectory(prefix="vesper-frame-check-") as td:
    t=Table(Path(td)/"frame-demo"/"table.sqlite")
    t.create(load_module(DEFAULT,"foyer"))
    t.join(t.invite())
    old=t.state()
    env=dict(os.environ,VESPER_TABLES=td,VESPER_TABLE="frame-demo")
    dest=Path(td)/"out.png"
    cmd=["./dm","frame","p1","--ops","@examples/clock.json","--target","clockwork","--labels","--grid","--out",str(dest)]
    out=subprocess.run(cmd,env=env,cwd=ROOT,check=True,stdout=subprocess.PIPE,timeout=55)
    assert json.loads(out.stdout)["preview"]
    check(dest.read_bytes())
    assert t.state()==old
    t.direct([dict(op="edit",id="foyer_hall",set={"open":True}),
              dict(op="relocate",id="p1",room="hall",at=[4,5]),
              dict(op="annotate",to="p1",id="elder",text="画框的金漆已经斑驳。")])
    own=t.state()["things"]["p1"]
    assert own["room"]=="hall" and t.state()["things"]["elder"]["room"]=="foyer"
    old=t.state()
    req=dict(method="tools/call",jsonrpc="2.0",id=3,params=dict(name="vesper_frame",
             arguments=dict(player="p1",mode="inspect",target="elder")))
    output=subprocess.run(["./dm","mcp"],input=json.dumps(req)+"\n",env=env,text=True,cwd=ROOT,
                          check=True,stdout=subprocess.PIPE,timeout=55)
    content=json.loads(output.stdout)["result"]["content"]
    assert len(content)>1 and content[1]["type"]=="image",content[0]
    check(base64.b64decode(content[1]["data"]))
    assert t.state()==old
    if "--save" in sys.argv:
        folder=ROOT/".local"/"qa"
        folder.mkdir(parents=True,exist_ok=True)
        (folder/"ui-frame.png").write_bytes(dest.read_bytes())
    print("FRAME TEST PASSED · CLI and MCP · unchanged table")
