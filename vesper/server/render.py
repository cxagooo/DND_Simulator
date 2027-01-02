"""A new rendering of one authorized seat, without connecting a game client."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile

from . import layout
from .primitives import RuleError, require, integer
from .store import ROOT, dumps

MODES=("board","inspect","doorway","bag","map","routes","sheet","equipment")

def engine():
    exe=os.getenv("GODOT_BIN")
    if not exe and (ROOT/".tools/godot").is_file():
        exe=str(ROOT/".tools/godot")
    exe=exe or shutil.which("godot4") or shutil.which("godot")
    require(exe,"需要 Godot 4.x。将 GODOT_BIN 指向 Godot 可执行文件，或放入 .tools/godot。")
    return exe

def settings(view,args):
    mode=args.get("mode") or "board"
    require(mode in MODES,"镜头模式无效")
    target=args.get("target") or ""
    if mode=="doorway":
        require(any(e["id"]==target and e.get("outlook") for e in view["here"]),"本席没有这扇门的预览")
    elif target or mode=="inspect":
        pieces=view["bag"] if mode in ("bag","equipment") else layout.projected(view,bag=mode=="inspect")
        require(any(e["id"]==target for e in pieces),"这个目标不在本席画面内")
    opts=dict(mode=mode,target=target)
    for name in ("grid","labels"):
        require(type(args.get(name,False)) is bool,"选项需要布尔值")
        opts[name]=args.get(name,False)
    if args.get("yaw") is not None:
        opts["yaw"]=integer(args["yaw"],-360,360)
    return opts

def render(view,args):
    options=settings(view,args)
    renderer=args.get("renderer") or os.getenv("VESPER_RENDERER")
    if not renderer:
        renderer="web"
        if (ROOT/"client"/"project.godot").is_file():
            try:
                engine()
                renderer="godot"
            except RuleError:
                pass
    require(renderer in ("godot","web"),"请指定 godot 或 web 渲染")
    if renderer=="web":
        from .web_render import snapshot
        return snapshot(view,options)
    with tempfile.TemporaryDirectory(prefix="vesper-render-") as td:
        tmp=Path(td)
        (tmp/"frame.json").write_text(dumps(dict(view=view,options=options)),encoding="utf-8")
        env={k:v for k,v in os.environ.items() if not k.startswith("VESPER_")}
        env.update(VESPER_FRAME=td,XDG_DATA_HOME=td,XDG_CACHE_HOME=td,XDG_CONFIG_HOME=td)
        argv=[engine(),"--path",str(ROOT/"client"),"--audio-driver","Dummy","--resolution","1440x864",
              "-s","res://scripts/frame.gd"]
        if shutil.which("xvfb-run"):
            argv=["xvfb-run","-a","-s","-screen 0 1600x1024x24",*argv]
            env["LIBGL_ALWAYS_SOFTWARE"]="1"
        try:
            proc=subprocess.run(argv,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=45)
        except subprocess.TimeoutExpired as exc:
            raise RuleError("渲染超时，请检查图形环境") from exc
        image=tmp/"frame.png"
        require(proc.returncode==0 and image.exists() and b"ERROR:" not in proc.stdout,
                "无法渲染。请确认 Godot 和图形环境可用。无桌面的 Linux 需要 Xvfb。\n"+
                proc.stdout.decode("utf-8","replace")[-512:])
        return image.read_bytes()
