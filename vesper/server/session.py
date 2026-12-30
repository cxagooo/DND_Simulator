"""Shared table preparation for the desktop launcher and the browser lobby."""
import json
from pathlib import Path
import shutil
from .store import Table, campaign, DEFAULT
from .world import load_module
from .tools import validate
from .primitives import require

def prepare(args):
    if args.codex and not shutil.which("codex"):
        print("未找到 codex，将保留所有宣告，等待本地主持接手。",flush=True)
        args.codex=False
    name=args.table or (args.start if args.start and args.start!="main" else "house")
    table=Table(campaign(name))
    require(not table.path.parent.is_symlink() and not table.path.is_symlink(),"请选择本目录的团桌存档")
    if getattr(args,"reconnect",False):
        require(table.path.is_file(),"找不到要接回的团桌")
        state=table.state()
        require(all(q.get("handoff") or q["state"]!="open" for q in state["inbox"]),
                "有正在处理的发言，请等主持结束或正常续团")
        require(not any(tracks==[] for tracks in state.get("designs",{}).values()),
                "有待交付的造型，请正常续团")
        return table
    if not table.path.exists():
        validate(args.module or DEFAULT)
        src=args.module or DEFAULT
        table.create(load_module(src,args.start),module=json.loads(Path(src).read_text(encoding="utf-8")))
    elif args.start or args.module:
        old=table.state()
        ref=load_module(args.module or DEFAULT,args.start)
        same=old["start_id"]==ref["start_id"] if "start_id" in old else old["start"]==ref["start"]
        require(old["origin"]==ref["origin"] and same,"此桌已有不同的开局，请用 -t 指定新桌名")
    table.sync_records()
    state=table.state()
    if args.physical and not state.get("physical"):
        table.direct([dict(op="dice_policy",physical=True)])
    if args.physical or state.get("physical"):
        print("实体骰报点已开启，个人 d20 可以选择报告原始骰面。",flush=True)
    return table

def start(table,args,url):
    name=table.path.parent.name
    print(f"暮影桌  ·  {table.state()['title']}  ·  {name}  ·  {url}",flush=True)
    if args.bind not in ("127.0.0.1","localhost"):
        print("仅在受信任的局域网使用明文 HTTP，每人单独分发一个席位码。",flush=True)
    print("Codex 长会话主持已启用。主持会读取本团模组、团志、人物卡和 Skill，发言或委托引擎 Agent 时使用桌主的模型额度。" if args.codex else f"本地主持收件箱   ./dm -t {name} inbox",flush=True)
    tokens=[]
    if not args.serve:
        for i in range(args.local):
            path=table.path.parent/f"local-{i+1}.key"
            require(not path.is_symlink(),"席位文件无效")
            if getattr(args,"reconnect",False):
                require(path.is_file(),"没有这个本地席位")
                token=path.read_text(encoding="utf-8").strip()
                table.view(token)
                tokens.append(token)
                continue
            if not path.exists():
                token=table.invite()
                with path.open("x",encoding="utf-8") as f:
                    f.write(token)
            token=path.read_text(encoding="utf-8").strip()
            table.join(token,args.name if not i else "",(i+args.role)%4)
            tokens.append(token)
    for _ in range(args.invites):
        print("新席位码  "+table.invite(),flush=True)
    worker=None
    if args.codex:
        from .agent import AgentWorker
        worker=AgentWorker(table,args.model,voice=args.voice,effort=args.effort,
                           book=getattr(args,"book",None),extra=getattr(args,"dm_skill",()))
        print("主 DM 技能  "+"、".join(worker.library.guides)+"  ·  "+
              ("含本地模组原文" if worker.library.book else "使用桌内模组底稿"),flush=True)
        print("各自加载独立技能    行动分流、角色扮演、引擎调整、Codex 听写",flush=True)
        worker.start()
    return tokens,worker
