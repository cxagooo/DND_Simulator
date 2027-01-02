"""Shared table preparation for the desktop launcher and the browser lobby."""
import json
from pathlib import Path
import shutil
from .store import Table, campaign, DEFAULT
from .world import load_module, role_choices
from .tools import validate
from .primitives import require

def suggested_table(meta,start):
    prefix=meta.get("table_prefix")
    if prefix:
        return prefix if not start or start=="main" else f"{prefix}-{start}"
    return start if start and start!="main" else "house"

def prepare(args):
    if args.codex and not shutil.which("codex"):
        require(not getattr(args,"co_dm",False),"协作主持需要本机 Codex CLI")
        print("未找到 codex，将保留所有宣告，等待本地主持接手。",flush=True)
        args.codex=False
    name=args.table
    if not name:
        meta=load_module(args.module,args.start)["meta"] if args.module else {}
        name=suggested_table(meta,args.start)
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
        require(old["origin"]==ref["origin"] and (not args.start or same),"此桌已有不同的开局，请用 -t 指定新桌名")
    table.sync_records()
    state=table.state()
    if args.physical and not state.get("physical"):
        table.direct([dict(op="dice_policy",physical=True)])
    if args.physical or state.get("physical"):
        print("实体骰报点已开启，个人 d20 可以选择报告原始骰面。",flush=True)
    return table

def start(table,args,url):
    name=table.path.parent.name
    state=table.state()
    print(f"暮影桌  ·  {state['title']}  ·  {name}  ·  {url}",flush=True)
    if args.bind not in ("127.0.0.1","localhost"):
        print("玩家直接打开团桌地址选角。能访问团桌的人均可使用任一玩家角色，请只在可信网络开团。",flush=True)
    print("Codex 长会话主持已启用。主持会读取本团模组、团志、人物卡和 Skill，发言或委托引擎 Agent 时使用桌主的模型额度。" if args.codex else f"本地主持收件箱   ./dm -t {name} inbox",flush=True)
    tokens=[]
    if not args.serve:
        count=len(role_choices(state))
        if not getattr(args,"reconnect",False):
            require(0<=args.role<count,f"这张桌的 --role 范围为 0 至 {count-1}")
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
            table.join(token,args.name if not i else "",(i+args.role)%count)
            tokens.append(token)
    worker=None
    if args.codex:
        from .agent import AgentWorker
        choice=getattr(args,"co_dm",None)
        saved=table.setting("co_dm",False)
        supervised=saved if choice is None else choice
        worker=AgentWorker(table,args.model,voice=args.voice,effort=args.effort,
                           book=getattr(args,"book",None),extra=getattr(args,"dm_skill",()),co_dm=supervised)
        print("主 DM 技能  "+"、".join(worker.library.guides)+"  ·  "+
              ("含本地模组原文" if worker.library.book else "使用桌内模组底稿"),flush=True)
        if supervised:
            print("人类 DM 专用链接 · 仅供主持人使用，勿发给玩家\n"+worker.review.url(url),flush=True)
        else:
            print("各自加载独立技能    行动分流、角色扮演、引擎调整、Codex 听写",flush=True)
        worker.start()
        if saved!=supervised and not getattr(args,"reconnect",False):
            table.save_setting("co_dm",supervised)
    return tokens,worker
