"""The local launcher exchanges a menu description with Godot, never seat keys."""
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
from .game import Game
from .session import suggested_table
from .store import DEFAULT, ROOT, SAVES, Table, campaign, dumps
from .primitives import require, RuleError, integer
from .world import blank, render_time, role_choices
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
                    co_dm=table.setting("co_dm",False),touched=int(file.stat().st_mtime)))
        except (RuleError,KeyError,sqlite3.Error,OSError,ValueError):
            continue
    return sorted(rows,key=lambda v:-v["touched"])

def preview(data,key,count):
    """Keep the scenery once. A seat can bring its own companion and starting gear."""
    lineups=[]
    for first in range(count):
        g=Game(blank(data,key))
        for seat in range(4):
            g.add_player(role=(first+seat)%count)
        view=g.view("p1")
        pieces={e["id"]:e for e in view["here"]}
        group=[]
        for p in g.party():
            group.append([pieces.pop(tag) for tag in (p["id"],p.get("companion")) if tag in pieces])
        lineups.append(group)
        if first==0:
            scene=dict(view,here=list(pieces.values()))
    return scene,lineups

def menu(args,root=None):
    root=Path(root or SAVES)
    module=args.module or DEFAULT
    validate(module)
    data=json.loads(Path(module).read_text(encoding="utf-8"))
    roles=role_choices(data)
    cards=[]
    for key,start in data["starts"].items():
        scene,lineups=preview(data,key,len(roles))
        area=scene["room"]
        base=args.table or suggested_table(data.get("meta",{}),key)
        name=base
        counter=2
        while (root/name/"table.sqlite").exists():
            name=f"{base[:38]}-{counter}"
            counter+=1
        cards.append(dict(id=key,table=name,name=start.get("name",area["name"]),
                          intro=start.get("summary",area["intro"]),scene=scene,lineups=lineups))
    title=data["title"]
    return dict(title=title,starts=cards,prior=available(root),chosen=args.start or data["default"],
                roles=roles,role=integer(args.role,0,len(roles)-1),local=args.local,codex=args.codex,co_dm=getattr(args,"co_dm",None),connected=bool(shutil.which("codex")),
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
        args.role=integer(pick["role"],0,len(spec["roles"])-1)
        args.local=integer(pick["local"],1,4)
    args.physical=pick["physical"] is True
    args.codex=pick["codex"] is True
    if "co_dm" in pick:
        args.co_dm=args.codex and pick["co_dm"] is True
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
