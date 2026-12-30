"""The local launcher exchanges a menu description with Godot, never seat keys."""
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
from .game import Game
from .store import DEFAULT, ROOT, SAVES, Table, campaign, dumps
from .primitives import require, RuleError, integer
from .world import load_module, render_time
from .tools import validate

def available(root):
    rows=[]
    for file in root.glob("*/table.sqlite"):
        if file.is_symlink() or file.parent.is_symlink():
            continue
        local=sum((file.parent/f"local-{n}.key").is_file() for n in range(1,5))
        if not local:
            continue
        try:
            table=Table(file)
            state=table.state()
            rows.append(dict(name=file.parent.name,title=state["title"],ended=state["ended"],
                    seats=local,time=render_time(state["clock"]),physical=bool(state.get("physical")),
                    touched=int(file.stat().st_mtime)))
        except (RuleError,KeyError,sqlite3.Error,OSError,ValueError):
            continue
    return sorted(rows,key=lambda v:-v["touched"])

def menu(args,root=None):
    root=Path(root or SAVES)
    module=args.module or DEFAULT
    validate(module)
    data=json.loads(Path(module).read_text(encoding="utf-8"))
    cards=[]
    for key,start in data["starts"].items():
        g=Game(load_module(module,key))
        for seat in range(4):
            g.add_player(role=seat)
        area=g.rooms[start["room"]]
        base=args.table or ("house" if key=="main" else key)
        name=base
        counter=2
        while (root/name/"table.sqlite").exists():
            name=f"{base[:38]}-{counter}"
            counter+=1
        cards.append(dict(id=key,table=name,name=start.get("name",area["name"]),
                          intro=start.get("summary",area["intro"]),scene=g.view("p1")))
    title=data["title"]
    return dict(title=title,starts=cards,prior=available(root),chosen=args.start or data["default"],
                role=args.role,local=args.local,codex=args.codex,connected=bool(shutil.which("codex")),
                physical=args.physical)

def selection(args,spec,pick):
    mode=pick.get("mode")
    if mode=="join":
        args.join=pick["url"].strip().rstrip("/")
        return True
    require(mode in ("new","resume"),"请选择开局")
    args.table=pick["table"].strip()
    path=campaign(args.table)
    if mode=="resume":
        prior=next((s for s in spec["prior"] if s["name"]==args.table),None)
        require(prior and path.is_file(),"未找到此存档")
        args.local=prior["seats"]
        args.start=args.module=None
    else:
        require(not path.exists(),"桌名已被使用，请另选名字")
        args.start=pick["start"]
        require(args.start in [s["id"] for s in spec["starts"]],"开局不存在")
        args.role=integer(pick["role"],0,3)
        args.local=integer(pick["local"],1,4)
    args.physical=pick["physical"] is True
    args.codex=pick["codex"] is True
    return True

def choose(args,engine,opts):
    spec=menu(args)
    with TemporaryDirectory(prefix="vesper-lobby-") as td:
        path=Path(td)
        (path/"menu.json").write_text(dumps(spec),encoding="utf-8")
        env=dict(os.environ,VESPER_MENU=td)
        result=subprocess.run([engine,"--path",str(ROOT/"client"),"-s","res://scripts/lobby.gd",*opts],env=env)
        require(result.returncode==0,"未能打开开团菜单")
        dest=path/"result.json"
        return dest.is_file() and selection(args,spec,json.loads(dest.read_text(encoding="utf-8")))
