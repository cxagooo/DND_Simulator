"""Build the browser's portable, renderer-independent primitive library."""
from pathlib import Path
from tempfile import TemporaryDirectory
import gzip
import json
import os
import subprocess
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server.catalog import MODELS, PEOPLE
from server.render import engine
from server.store import ROOT

def cases():
    rows={model:dict(model=model) for model in MODELS}
    for style in ("manor","dust","stone","terrace","attic"):
        rows["wall."+style]=dict(tile=style)
    for index,kind in enumerate(("player",)*4+("foe","npc")):
        rows[f"token.{index}"]=dict(token=True,kind=kind,face=min(index,3))
    for model in PEOPLE:
        for hand in (True,False):
            for shield in ((True,False) if model in ("knight","guard") else (True,)):
                key=model+(".held" if hand else "")+("" if shield else ".bare")
                rows[key]=dict(model=model,hand={"held":True} if hand else {},shield=shield)
    skins={
        "armor":"steel black bare","villager":"brown blue","wolf":"stone","statue":"ivory",
        "banner":"sign carving hunt forest","portrait":"family empty canvas soot","house":"high inn",
        "bed":"simple","door":"glass iron dance","pillar":"recess plinth","tomb":"altar",
        "window":"boarded","cabinet":"books","desk":"night","fireplace":"oven antlers",
    }
    for model,choices in skins.items():
        for skin in choices.split():
            rows[f"{model}.{skin}"]=dict(model=model,skin=skin)
    for model in ("desk","cabinet","fireplace","cabinet.books","fireplace.oven","fireplace.antlers"):
        rows[model+".wide"]=dict(rows[model],size=[2,1])
    for key,width in [("feast",5),("gaming",2),("prep",3)]+[(str(n),n) for n in range(2,9)]:
        rows["table."+key]=dict(model="table",size=[width,1],skin=key)
    for key,obj in list(rows.items()):
        if obj.get("model") in ("chest","door","desk","crib","cabinet"):
            rows[key+".open"]=dict(obj,open=True)
        if obj.get("model")=="portrait":
            for suffix,opts in [("low",dict(offset=[0,0,0])),("ruined",dict(ruined=True))]:
                rows[key+"."+suffix]=dict(obj,**opts)
    rows["lantern.lit"]=dict(model="lantern",lit=True)
    rows["stairs.down"]=dict(model="stairs",name="向下")
    # Only a seat with an observed variant can ask the server for its geometry.
    for key,variant in [("mirror","carved"),("banner.carving","masks"),("banner.hunt","flee"),
        ("banner.forest","lost"),("door.dance","grip"),("door.dance.open","grip"),
        ("cabinet.books.wide","hinge"),("statue.ivory","bones")]:
        rows["@"+key]=dict(rows[key],close=True,variant=variant)
    return rows

def compact(obj):
    if isinstance(obj,dict):
        return {k:compact(v) for k,v in obj.items()}
    if isinstance(obj,list):
        return [compact(x) for x in obj]
    if isinstance(obj,float):
        val=round(obj,5)
        return int(val) if val==int(val) else val
    return obj

def build():
    specs=cases()
    with TemporaryDirectory(prefix="vesper-art-") as td:
        src,dst=Path(td)/"primitives.json",Path(td)/"library.json"
        src.write_text(json.dumps(specs))
        cp=subprocess.run([engine(),"--headless","--path",str(ROOT/"client"),"-s","res://tests/sculpt.gd","--",str(src),str(dst)],
                env=dict(os.environ,XDG_DATA_HOME=td,XDG_CONFIG_HOME=td,XDG_CACHE_HOME=td),
                text=True,capture_output=True,timeout=40,check=True)
        print(cp.stdout)
        if "ERROR:" in cp.stderr:
            raise ValueError(cp.stderr)
        data=json.loads(dst.read_bytes())
    assert set(specs)==set(data)
    for private,name in [(False,"library"),(True,"detail")]:
        payload={k.lstrip("@"):compact(d) for k,d in data.items() if k.startswith("@")==private}
        output=ROOT/"web"/"assets"/(name+".json.gz")
        output.parent.mkdir(exist_ok=True)
        blob=json.dumps(payload,sort_keys=True,separators=(",",":")).encode()
        output.write_bytes(gzip.compress(blob,9,mtime=0))
        print(name,len(payload),len(blob),output.stat().st_size)
if __name__=="__main__":
    build()
