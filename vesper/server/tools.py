"""Local host API shared by the shell client and optional stdio MCP server."""
import json
import sys
import time
from .catalog import catalog
from .layout import host_layout
from .director import validate_world
from .game import Game
from .primitives import RuleError, require, integer
from .store import DEFAULT, Table, dumps
from .world import load_module

def validate(path):
    with open(path,encoding="utf-8") as fp:
        module=json.load(fp)
    require(module["default"] in module["starts"],"需要默认入口")
    checks=[]
    for name in module["starts"]:
        g=Game(load_module(path,name))
        validate_world(g.s)
        for i in range(4):
            pid=g.add_player(role=i)
            g.view(pid)
        validate_world(g.s)
        checks.append(name)
    return dict(title=module["title"],rooms=len(g.rooms),entities=len(module["things"]),starts=checks)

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
        return catalog()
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
    if tool=="resolve":
        return table.resolve(args["id"],args["cmd"],args.get("rev"),args.get("uid"))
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
    if tool=="witnesses":
        source=g.things[args["id"]]
        require(not source.get("removed") and source.get("room"),"来源不在场景中")
        return g.witnesses(source,integer(args.get("range",30),0,300),
                           not args.get("blind",False),args.get("hearing",False))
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
            return dict(rev=s["rev"],entity=g.things[k],memory=s["memory"].get(k,[]))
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
        if request_id:
            # A disposable copy of the active declaration can refer to its
            # recorded dice. Never accept a request id from the model.
            g.ruling(request_id,None,ops=args["ops"])
        else:
            g.apply_ops(args["ops"],g.player(args["actor"]) if args.get("actor") else None)
        validate_world(g.s)
        return dict(preview=True,events=g.events,rev=s["rev"])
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
    "view":("只读一名玩家当下能知道的桌面",{"player":S},["player"]),
    "frame":("独立渲染一名玩家的视角，含本席私有信息。可在副本试摆 ops。返回 PNG",
             {"player":S,"mode":{"type":"string","enum":["board","inspect","doorway","map","routes","bag","sheet"]},
              "renderer":{"type":"string","enum":["godot","web"]},
              "target":S,"yaw":I,"grid":{"type":"boolean"},"labels":{"type":"boolean"},"ops":A},["player"]),
    "world":("主持私有信息。按 id 查事物或按 room 查场景，不传则列地点",{"id":S,"room":S},[]),
    "journal":("取事件历史，可按玩家实际见闻过滤",{"player":S,"after":I,"limit":I},[]),
    "recap":("按指定席位复盘。含战斗、物资、近期见闻与可核对的事件号",{"player":S,"after":I},["player"]),
    "inbox":("读取未结算的玩家发言及处理请求",{},[]),
    "witnesses":("只读现场见证者及距离、能否看见或听见。含 NPC",{"id":S,"range":I,"blind":{"type":"boolean"},"hearing":{"type":"boolean"}},["id"]),
    "preview":("预览到 at 或 target 的行走路径和借机风险",{"player":S,"cmd":O},["player","cmd"]),
    "simulate":("在丢弃的副本上校验场景修改，不能把模拟骰当作真实结算",{"ops":A,"actor":S},["ops"]),
    "apply":("原子执行主持操作。使用 rev 避免覆盖并发变更，uid 防重复",{"ops":A,"actor":S,**WRITE},["ops"]),
    "resolve":("为真实宣告调用一次规则工具，存下结果，随后用 reply 叙述",{"id":S,"cmd":O,**WRITE},["id","cmd"]),
    "play":("代理已授权的单次玩家行动，遵循正常规则",{"player":S,"cmd":O,**WRITE},["player","cmd"]),
    "reply":("答复一条请求，同时提交操作。默认私聊，现场发言默认按原房间广播",{"id":S,"text":S,"to":S,"ops":A,"approve":{"type":"boolean"},**WRITE},["id","text"]),
    "roll":("真实掷骰，默认仅主持可见",{"expr":S,"mode":I,"to":S,**WRITE},["expr"])
}

def rpc(table,msg):
    method=msg["method"]
    if method=="initialize":
        supported=("2024-11-05","2025-03-26","2025-06-18","2025-11-25")
        v=msg.get("params",{}).get("protocolVersion")
        result=dict(protocolVersion=v if v in supported else supported[-1],capabilities={"tools":{}},
                    serverInfo={"name":"vesper","version":"1.0.0"})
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
    from copy import deepcopy
    file=Path(destination)
    require(not file.exists(),"输出已存在，请选择新的文件名")
    file.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    module=json.loads(Path(base).read_text(encoding="utf-8"))
    source=deepcopy(module)
    source["starts"]={"draft":{"room":source["rooms"][0]["id"],"at":[0,0]}}
    source["default"]="draft"
    g=Game(blank(source))
    allowed=set("room set_room spawn edit remove link relocate attach detach bind unbind patch_scene weather tactic".split())
    for ops in operations:
        require(all(o["op"] in allowed for o in ops),"开团布景只允许静态场景操作")
        g.apply_ops(ops)
    validate_world(g.s)
    module.update(rooms=list(g.rooms.values()),things=[e for e in g.things.values() if not e.get("removed")])
    for start in module["starts"].values():
        require(all(key in g.things and not g.things[key].get("removed") for key in start.get("carry",[])),"请先移除开局中的携带引用")
    for name in module["starts"]:
        table=Game(blank(module,name))
        for i in range(4):
            table.add_player(role=i)
        validate_world(table.s)
    with file.open("x",encoding="utf-8") as fp:
        json.dump(module,fp,ensure_ascii=False,indent=2)
        fp.write("\n")
    return {"path":str(file),**validate(file)}
