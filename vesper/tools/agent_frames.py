"""Both frontends rendering an independent engine agent's garment, on a disposable table."""
import argparse
import json
from pathlib import Path
from struct import unpack
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server.atelier import sample
from server.game import Game
from server.director import validate_world
from server.render import render
from server.store import ROOT,DEFAULT
from server.world import load_module,fields


def check(renderer,out):
    out.mkdir(parents=True,exist_ok=True)
    g=Game(load_module(DEFAULT,"gallery"))
    pid=g.add_player()
    g.act(pid,dict(verb="approach",target="suit0"))
    ops=json.loads((ROOT/"examples/wolf.json").read_text(encoding="utf8"))
    g.apply_ops(ops,g.player(pid))
    validate_world(g.s)
    g.apply_ops([dict(op="page",id=pid,key="装备",text="狼首板甲 · 一对银耳，披风上有金色滚边。"),
                 dict(op="journal",to=pid,text="最后一根皮带总算扣好了。你侧了侧头，狼盔的两只耳朵在墙上投下长影。")])
    target=fields(g.player(pid),"model face hue skin shield prone size parts")
    raven=json.loads((ROOT/"examples/raven.json").read_text(encoding="utf8"))[0]["tracks"]
    data=sample(target,raven,renderer,-16)["png"]
    (out/f"agent-{renderer}-raven.png").write_bytes(data)
    print("AGENT FRAME",renderer,"raven",len(data),flush=True)
    moths=json.loads((ROOT/"examples/moths.json").read_text(encoding="utf8"))[0]["tracks"]
    data=sample(dict(model="lantern",lit=True),moths,renderer,-12)["png"]
    (out/f"agent-{renderer}-moths.png").write_bytes(data)
    print("AGENT FRAME",renderer,"moths",len(data),flush=True)
    for key in ("costume","board","sheet"):
        data=(sample(target,ops[0]["tracks"],renderer,18)["png"] if key=="costume" else
              render(g.view(pid),dict(renderer=renderer,mode=key,grid=False)))
        assert unpack(">II",data[16:24])==(1440,864) and len(data)>50000
        (out/f"agent-{renderer}-{key}.png").write_bytes(data)
        print("AGENT FRAME",renderer,key,len(data),flush=True)

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--renderer",choices=["godot","web"])
    cli.add_argument("--out",type=Path,default=ROOT/".local"/"qa")
    args=cli.parse_args()
    for r in [args.renderer] if args.renderer else ["web","godot"]:
        check(r,args.out)
