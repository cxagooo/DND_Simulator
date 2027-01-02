"""Local host API shared by the shell client and optional stdio MCP server."""
from copy import deepcopy
import json
import sys
from .catalog import catalog
from .layout import host_layout
from .measure import measure,nearby,marker
from .director import validate_world
from .game import Game
from .primitives import RuleError, require
from .store import dumps
from .world import load_module

def validate(path):
    with open(path,encoding="utf-8") as fp:
        module=json.load(fp)
    require(module["default"] in module["starts"],"需要默认入口")
    checks=[]
    for name in module["starts"]:
        g=Game(load_module(path,name))
        validate_world(g.s)
        for i in range(len(g.roles)):
            pid=g.add_player(role=i)
            g.view(pid)
        validate_world(g.s)
        checks.append(name)
    return dict(title=module["title"],rooms=len(g.rooms),entities=len(module["things"]),starts=checks)

def edits(before,after):
    """Describe silent edits in a DM preview without echoing a whole campaign."""
    def value(v):
        return v if len(dumps(v))<1000 else "内容较长，查 world 或试渲染"
    delta={}
    for k in ("clock","ended","vote"):
        if before.get(k)!=after.get(k):
            delta[k]=after.get(k)
    for k in ("things","rooms","zones","fights","pending","memory","pages","flags","designs"):
        old,new=before.get(k,{}),after.get(k,{})
        for key in sorted(old.keys()|new.keys()):
            if (key in old)==(key in new) and old.get(key)==new.get(key):
                continue
            changes=delta.setdefault(k,{})
            if key not in new:
                changes[key]=None
            elif k in ("things","rooms"):
                prev,curr=old.get(key,{}),new[key]
                changes[key]={f:value(curr.get(f)) for f in sorted(prev.keys()|curr.keys())
                              if (f in prev)!=(f in curr) or prev.get(f)!=curr.get(f)}
            else:
                changes[key]=value(new[key])
    return delta

def host_call(table,tool,args,*,request_id=None):
    if tool=="agent":
        from .agent import trace
        return trace(table)
    if tool=="character":
        from .records import resources
        return resources(table.state())["players"][args["player"]]
    if tool=="notes":
        return table.state().get("pages",{}).get(args.get("player") or "gm",{})
    if tool=="sync":
        return table.sync_records()
    if tool=="catalog":
        result=catalog()
        if table.path.is_file():
            result["roles"]=[r["role"] for r in Game(table.state()).roles]
        return result
    if tool=="journal":
        return table.history(args.get("after",0),args.get("player"),args.get("limit",100))
    if tool=="recap":
        return table.recap(args["player"],args.get("after",0))
    if tool=="apply" or tool=="reply":
        reply=None
        if tool=="reply":
            reply={k:args[k] for k in ("id","text","to","approve") if k in args}
            require("id" in reply,"缺少请求编号")
        return table.direct(args.get("ops",[]),reply=reply,actor=args.get("actor"),rev=args.get("rev"),uid=args.get("uid"))
    if tool in ("resolve","adjudicate"):
        if tool=="adjudicate":
            if any(o.get("op")=="roll" and "key" in o for o in args["ops"]):
                return table.dm_rolls(args["id"],args["ops"],args.get("rev"))
            return table.adjudicate(args["id"],args["ops"],args.get("rev"),args.get("uid"),step=args.get("step"))
        return table.resolve(args["id"],args["cmd"],args.get("rev"),args.get("uid"),step=args.get("step"))
    if tool=="play":
        return table.direct([dict(op="play",actor=args["player"],command=args["cmd"])],rev=args.get("rev"),uid=args.get("uid"))
    if tool=="roll":
        return table.direct([dict(op="roll",to=args.get("to","gm"),expr=args["expr"],mode=args.get("mode",0))],
                            rev=args.get("rev"),uid=args.get("uid"))
    g=Game(table.state())
    s=g.s
    if tool=="status":
        return dict(title=s["title"],rev=s["rev"],clock=s["clock"],seq=s["seq"],ended=s["ended"],physical=bool(s.get("physical")),
                    seats=[{k:p[k] for k in ("id","name","role","hp","maximum","room","at","dead")} for p in g.party()],
                    fights=s["fights"],pending=s["pending"],vote=s["vote"],flags=s["flags"],
                    waiting=sum(q["state"]=="open" for q in s["inbox"]))
    if tool=="inbox":
        return [q for q in s["inbox"] if q["state"]=="open"]
    if tool=="measure":
        return measure(g,args)
    if tool=="witnesses":  # compatibility name, geometry only
        return [row for row in nearby(g,args["id"],args.get("range")) if row["kind"] in ("player","npc","foe")]
    if tool=="view":
        return g.view(args["player"])
    if tool=="frame":
        from .render import render
        pid=args["player"]
        if args.get("ops"):
            g.apply_ops(args["ops"],g.player(pid))
            validate_world(g.s)
        view=g.view(pid)
        return dict(rev=s["rev"],player=pid,room=view["room"]["id"],
                    preview=bool(args.get("ops")),png=render(view,args))
    if tool=="world":
        if args.get("id"):
            k=args["id"]
            require(k in g.things,"找不到物件")
            obj=g.things[k]
            return dict(rev=s["rev"],entity=obj,memory=s["memory"].get(k,[]),
                        position=marker(g,k) if obj.get("room") and not obj.get("removed") else None,
                        contents=[v["id"] for v in g.things.values() if k in (v.get("owner"),v.get("inside"),v.get("parent")) and not v.get("removed")])
        if args.get("room"):
            k=args["room"]
            require(k in g.rooms,"找不到房间")
            return dict(rev=s["rev"],room=g.rooms[k],here=g.here(k),fight=s["fights"].get(k),layout=host_layout(g,k))
        if args.get("all"):
            return s
        return dict(rev=s["rev"],areas={k:r["name"] for k,r in g.rooms.items()},meta=s["meta"])
    if tool=="preview":
        return g.preview(args["player"],args["cmd"])
    if tool=="simulate":
        before=deepcopy(s)
        if request_id:
            # A disposable copy of the active declaration can refer to its
            # recorded dice. Never accept a request id from the model.
            g.ruling(request_id,None,ops=args["ops"])
        else:
            g.apply_ops(args["ops"],g.player(args["actor"]) if args.get("actor") else None)
        validate_world(g.s)
        return dict(preview=True,events=g.events,changed=edits(before,s),rev=s["rev"])
    raise RuleError("未知工具")

S={"type":"string"}
I={"type":"integer"}
O={"type":"object"}
A={"type":"array","items":O}
WRITE={"rev":I,"uid":S}
METHODS={
    "agent":("查看本桌 Codex 主持状态、技能、最近工具与中断阶段，隐藏会话编号",{},[]),
    "character":("读取人物卡全文、当前资源与行囊",{"player":S},["player"]),
    "notes":("读取长期 DM 私有笔记，指定 player 读该席人物卡的文字部分",{"player":S},[]),
    "sync":("从同一版存档重建资源、团志、人物卡与 DM 笔记",{},[]),
    "catalog":("读取模型、玩家指令、主持操作及几何约定",{},[]),
    "status":("主持概览，包括版本、站位、待骰与回合",{},[]),
    "view":("只读一名玩家当前的棋盘画面",{"player":S},["player"]),
    "frame":("独立渲染一名玩家的视角，含本席私有信息。可在副本试摆 ops。返回 PNG",
             {"player":S,"mode":{"type":"string","enum":["board","inspect","doorway","map","routes","bag","sheet","equipment"]},
              "renderer":{"type":"string","enum":["godot","web"]},
              "target":S,"yaw":I,"grid":{"type":"boolean"},"labels":{"type":"boolean"},"ops":A},["player"]),
    "world":("主持私有信息。按 id 查事物或按 room 查场景，不传则列地点",{"id":S,"room":S},[]),
    "journal":("取事件历史，可按实际送达的席位过滤",{"player":S,"after":I,"limit":I},[]),
    "recap":("按指定席位复盘。含战斗、物资、近期见闻与可核对的事件号",{"player":S,"after":I},["player"]),
    "inbox":("读取未结算的玩家发言及处理请求",{},[]),
    "measure":("全层量尺。id 或 source:{room,at}，目标 target:编号 或 room,at 或 map_at。列出两点格距、直线距离、交叉物件和区域。只给 id 则列出同层棋子，可加 range。含隐藏对象。",{"id":S,"source":O,"target":S,"room":S,"at":{"type":"array","items":I},"map_at":{"type":"array","items":I},"level":S,"range":I},[]),
    "witnesses":("旧指令别名。返回同层人物及相对坐标，无感知判定",{"id":S,"range":I},["id"]),
    "preview":("量取本席地图上的参考路线、格距和直线距离",{"player":S,"cmd":O},["player","cmd"]),
    "simulate":("校验副本上的修改，changed 为变化字段，events 为事件。不能把模拟骰当作实骰",{"ops":A,"actor":S},["ops"]),
    "apply":("原子执行主持操作。使用 rev 避免覆盖并发变更，uid 防重复",{"ops":A,"actor":S,**WRITE},["ops"]),
    "resolve":("为宣告执行棋盘快捷操作。step 区分多个步骤。",{"id":S,"cmd":O,"step":S,**WRITE},["id","cmd"]),
    "adjudicate":("把一次棋盘改动或具名实骰记到宣告，允许后续步骤",{"id":S,"ops":A,"step":S,**WRITE},["id","ops"]),
    "play":("按玩家身份调用棋盘快捷操作",{"player":S,"cmd":O,**WRITE},["player","cmd"]),
    "reply":("答复一条请求，同时提交操作。默认只发给宣告者，可指定 to",{"id":S,"text":S,"to":S,"ops":A,"approve":{"type":"boolean"},**WRITE},["id","text"]),
    "roll":("真实掷骰，默认仅主持可见",{"expr":S,"mode":I,"to":S,**WRITE},["expr"])
}

def rpc(table,msg):
    method=msg["method"]
    if method=="initialize":
        supported=("2024-11-05","2025-03-26","2025-06-18","2025-11-25")
        v=msg.get("params",{}).get("protocolVersion")
        result=dict(protocolVersion=v if v in supported else supported[-1],capabilities={"tools":{}},
                    serverInfo={"name":"vesper","version":"2.0.0"})
    elif method=="ping":
        result={}
    elif method=="tools/list":
        result={"tools":[dict(name="vesper_"+k,description=d,inputSchema=dict(type="object",properties=p,required=r,additionalProperties=False))
                         for k,(d,p,r) in METHODS.items()]}
    elif method=="tools/call":
        params=msg["params"]
        try:
            name=params["name"].removeprefix("vesper_")
            require(name in METHODS,"未知工具")
            payload=host_call(table,name,params.get("arguments",{}))
            image=payload.pop("png") if name=="frame" else None
            content=[dict(type="text",text=dumps(payload))]
            if image:
                import base64
                content.append(dict(type="image",mimeType="image/png",data=base64.b64encode(image).decode("ascii")))
            result=dict(content=content,isError=False)
        except (RuleError,KeyError,IndexError,ValueError,TypeError,AttributeError,OSError) as ex:
            result=dict(content=[dict(type="text",text=str(ex))],isError=True)
    elif method.startswith("notifications/"):
        return
    else:
        return dict(jsonrpc="2.0",id=msg.get("id"),error={"code":-32601,"message":"Unknown method"})
    return dict(jsonrpc="2.0",id=msg["id"],result=result)

def serve_stdio(table):
    for line in sys.stdin:
        try:
            data=rpc(table,json.loads(line))
        except (ValueError,TypeError,KeyError,AttributeError) as er:
            data=dict(jsonrpc="2.0",id=None,error={"code":-32600,"message":str(er)})
        if data:
            print(dumps(data),flush=True)

def compose(base,operations,destination):
    """Bake pre-session scene edits into a new reproducible module, never a save."""
    from pathlib import Path
    from .world import blank
    file=Path(destination)
    require(not file.exists(),"输出已存在，请选择新的文件名")
    file.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    module=json.loads(Path(base).read_text(encoding="utf-8"))
    source=deepcopy(module)
    source["starts"]={"draft":{"room":source["rooms"][0]["id"],"at":[0,0]}}
    source["default"]="draft"
    g=Game(blank(source))
    allowed=set(("room set_room spawn grant edit stat status resource effect remove restore link unlink relocate "
                 "give store attach detach bind unbind patch_scene weather extinguish zone unzone design visual "
                 "memory flag page").split())
    for ops in operations:
        require(all(o["op"] in allowed for o in ops),"开团布景只允许静态场景操作")
        g.apply_ops(ops)
    validate_world(g.s)
    module.update(rooms=list(g.rooms.values()),things=[e for e in g.things.values() if not e.get("removed")])
    for k in ("zones","designs","pages","memory","flags"):
        if k in module or g.s.get(k):
            module[k]=g.s.get(k,{})
    for start in module["starts"].values():
        require(all(key in g.things and not g.things[key].get("removed") for key in start.get("carry",[])),"请先移除开局中的携带引用")
    for name in module["starts"]:
        table=Game(blank(module,name))
        for i in range(len(table.roles)):
            table.add_player(role=i)
        validate_world(table.s)
    with file.open("x",encoding="utf-8") as fp:
        json.dump(module,fp,ensure_ascii=False,indent=2)
        fp.write("\n")
    return {"path":str(file),**validate(file)}
