"""Run a full local-launcher interaction without creating a real game or seat."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server.store import ROOT, dumps, Table, DEFAULT
from server.world import load_module
from server.lobby import menu, selection

with tempfile.TemporaryDirectory() as tmp:
    tmp=Path(tmp)
    t=Table(tmp/"测试存档"/"table.sqlite")
    t.create(load_module(DEFAULT,"bedroom"))
    key=t.invite()
    t.join(key)
    (t.path.parent/"local-1.key").write_text(key)
    args=SimpleNamespace(module=None,start=None,table=None,role=0,local=1,codex=True,physical=False)
    spec=menu(args,tmp)
    assert spec["prior"][0]["name"]=="测试存档" and key not in dumps(spec)
    (tmp/"menu.json").write_text(dumps(spec),encoding="utf-8")
    env=dict(os.environ,VESPER_MENU=str(tmp),XDG_DATA_HOME=str(tmp),XDG_CONFIG_HOME=str(tmp),XDG_CACHE_HOME=str(tmp),
             LIBGL_ALWAYS_SOFTWARE="1")
    godot=os.environ.get("GODOT_BIN") or (str(ROOT/".tools/godot") if (ROOT/".tools/godot").is_file() else shutil.which("godot4") or "godot")
    cmd=[godot,"--path",str(ROOT/"client"),"--resolution","1600x960","--audio-driver","Dummy","-s","res://scripts/lobby.gd","--","--qa"]
    if "--gl" in sys.argv:
        cmd=["xvfb-run","-a","-s","-screen 0 1800x1080x24",*cmd]
    else:
        cmd.insert(1,"--headless")
    result=subprocess.run(cmd,env=env,timeout=55,capture_output=True,text=True)
    log=result.stdout+result.stderr
    print(log)
    assert result.returncode==0 and "ERROR:" not in log
    pick=json.loads((tmp/"result.json").read_text(encoding="utf-8"))
    pick["table"]="menu-test-isolated"
    assert selection(args,spec,pick)
    assert args.role==2 and args.local==3 and args.start=="main"
    if "--gl" in sys.argv:
        qa=ROOT/".local"/"qa"
        qa.mkdir(parents=True,exist_ok=True)
        for picture in tmp.glob("ui-menu-*.png"):
            shutil.copyfile(picture,qa/picture.name)
    print("LOBBY TEST PASSED")
