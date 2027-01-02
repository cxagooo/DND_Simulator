"""Read-only Three.js stills from all frame modes, on a disposable board."""
import argparse
from copy import deepcopy
from pathlib import Path
from struct import unpack
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server.game import Game
from server.primitives import Dice
from server.render import MODES, render
from server.store import DEFAULT, ROOT
from server.world import load_module


def check(out):
    out.mkdir(parents=True,exist_ok=True)
    modes=set()
    def still(g,label,mode="board",target="",**kwargs):
        before=deepcopy(g.s)
        data=render(g.view("p1"),dict(mode=mode,target=target,renderer="web",**kwargs))
        assert data.startswith(b"\x89PNG\r\n\x1a\n") and unpack(">II",data[16:24])==(1440,864)
        assert len(data)>50000 and g.s==before,label
        (out/f"web-frame-{label}.png").write_bytes(data)
        modes.add(mode)
        print("THREE FRAME ·",label,flush=True)
    g=Game(load_module(DEFAULT),Dice(lambda n:n))
    g.add_player()
    for door in ("street_porch","porch_foyer","foyer_hall"):
        g.act("p1",dict(verb="open",target=door))
        if door=="street_porch":
            still(g,"gate")
        if door=="foyer_hall":
            still(g,"four")
            still(g,"doorway","doorway",door)
        g.act("p1",dict(verb="enter",target=door))
    still(g,"map","map")
    still(g,"routes","routes")
    g=Game(load_module(DEFAULT,"bedroom"),Dice(lambda n:n))
    g.add_player()
    g.apply_ops([dict(op="annotate",id="mirror",to="p1",text="镜框内缘刻着细纹。",variant="carved",focus="rim")])
    still(g,"mirror","inspect","mirror",yaw=8)
    still(g,"sheet","sheet")
    still(g,"bag","bag","elder")
    g.act("p1",dict(verb="enter",target="bedroom_landing"))
    still(g,"mirror-adjacent","inspect","mirror",yaw=8)
    g=Game(load_module(ROOT/"modules"/"black_road.json"))
    g.add_player(role=1)
    still(g,"equipment","equipment","p1_g5")
    assert modes==set(MODES)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,default=ROOT/".local"/"qa")
    check(parser.parse_args().out)
