"""One real Chromium seat and one Godot seat sharing a disposable DM."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs,urlsplit

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server.render import engine
from server.store import ROOT
from tools.web import example


def check():
    out=ROOT/".local"/"qa"
    out.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory() as td,example(Path(td)/"mixed","foyer",[]) as (table,intro):
        first,second=parse_qs(urlsplit(intro["authed"]).fragment)["seat"]
        env={k:v for k,v in os.environ.items() if not k.startswith("VESPER_")}
        env.update(VESPER_SEATS=json.dumps([second]),VESPER_URL=intro["url"].rstrip("/"),
                   XDG_DATA_HOME=td,XDG_CACHE_HOME=td,XDG_CONFIG_HOME=td)
        cmd=[engine(),"--headless","--path","client","-s","res://tests/mixed.gd"]
        with subprocess.Popen(cmd,cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True) as gd:
            try:
                spec=dict(only="mixed",out=str(out),foyer=dict(authed=intro["url"]+"#seat="+first))
                web=subprocess.run(["node","tools/web.cjs"],input=json.dumps(spec),text=True,cwd=ROOT,timeout=60)
                if web.returncode:
                    if gd.poll() is None:
                        gd.terminate()
                    print(gd.communicate(timeout=6)[0],flush=True)
                    web.check_returncode()
                logs=gd.communicate(timeout=15)[0]
                assert "MIXED PASS" in logs and "ERROR:" not in logs and gd.returncode==0,logs
                print(logs)
            finally:
                if gd.poll() is None:
                    gd.terminate()
                    gd.wait(timeout=6)
        state=table.state()
        assert not state["things"]["hall_foyer"]["open"]
        players=[state["things"][k] for k in ("p1","p2")]
        assert all(p["room"]=="hall" for p in players)
        # Closing the door never moves the person who asked.
        assert players[0]["at"]==[4,5]
        assert players[1]["at"]==[3,5]
        assert len(state["inbox"])==4 and all(q["state"]=="answered" for q in state["inbox"])


if __name__=="__main__":
    check()
