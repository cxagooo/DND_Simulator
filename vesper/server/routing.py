"""One cheap routing turn. Only an uneventful walk or an in-character line can finish here."""
from copy import deepcopy
import json
import re
import subprocess

from .agent_context import BASE,read_text
from .agent_rpc import AgentError
from .primitives import Dice,RuleError,distance,point,require,string
from .store import dumps
from .voice import role_notes
from .world import fields
from .zones import cuts

def schema(routes,**props):
    body=dict(route=dict(type="string",enum=routes),**props,reason=dict(type="string"))
    return dict(type="object",properties=body,required=list(body),additionalProperties=False)

ROUTE=schema(["move","roleplay","dm"],target=dict(type="string"),at=dict(type="array",items=dict(type="integer")))
ACT=schema(["reply","dm"],text=dict(type="string"))
GRID=re.compile(r"第\s*(\d+)\s*列\s*第\s*(\d+)\s*行")

def scene(g,q):
    p=g.player(q["actor"])
    v=g.view(p["id"])
    data=dict(text=q["text"],speaker=fields(p,"id name at"),room=fields(v["room"],"id name size"),
              here=[fields(obj,"id name kind at") for obj in v["here"] if obj["id"]!=p["id"]],
              recent=[e for e in v["dialogue"] if e["n"]<q["event"]][-6:])
    match=GRID.search(q["text"])
    if match:
        data["grid_target"]=[int(x)-1 for x in match.groups()]
    return data

def performance(g,q,who):
    p=g.player(q["actor"])
    require(p["hp"] and not p["dead"] and not g.s["ended"],"需要主持判断能否说话")
    npc=g.get(p,who)
    heard=g.witnesses(p,sight=False,hearing=True)
    require(npc["kind"]=="npc" and not npc.get("dead") and any(x["id"]==who for x in heard),
            "回应者不在可对话范围内")
    known=[fields(e,"id name kind at") for e in g.here(p["room"]) if g.visible(npc,e)
           and not e.get("hidden") and g.clear(npc,e)]
    return dict(text=q["text"],speaker=fields(p,"id name"),target=fields(npc,"id name desc"),
                room=g.rooms[p["room"]]["name"],here=known,
                cast=role_notes(g.s["origin"],p["room"],[npc]).get(who,""),
                memory=g.s["memory"].get(who,[]))

def check_path(g,p,path):
    room=p["room"]
    require(path and not p.get("prone"),"没有普通步行路线")
    require(not g.s["pending"].get(p["id"]) and not g.s["vote"] and room not in g.s["fights"],
            "存在待办或战斗")
    origin=p["at"]
    route=[origin,*path]
    for z in g.zones(room):
        require(not any(cuts(z,a,b) for a,b in zip(route,path)),"经过特殊区域")
    bright=g.lit(p)
    for obj in g.here(room):
        if obj is p or obj.get("inside") or obj.get("owner"):
            continue
        kind=obj["kind"]
        require(kind!="foe" or not obj.get("hp",1),"存在潜在拦截者")
        if obj.get("on",{}).get("near") or obj.get("fire") or obj.get("burn") is not None or obj.get("hazard") or obj.get("trap"):
            require(all(distance(obj,s)>obj.get("radius",5) for s in route),"沿途有触发区域或危险")
        if obj.get("hidden") or kind=="door":
            require(all(distance(obj,s)>0 for s in path),"路径经过门或隐藏物")
        if g.visible(p,obj) and not g.clear(p,obj):
            require(not any(g.clear(dict(p,at=s),obj) for s in path),"途中出现新的视野")
    require(all(g.lit(dict(p,at=s))==bright for s in path),"途中照明变化")

def stable_state(state):
    return {k:v for k,v in state.items() if k not in ("events","seq","inbox","clock")}

def fast_move(turn,decision,data):
    """Run the normal move on an uncommitted snapshot. Abandon it on ANY other effect."""
    table=turn.table
    with table.db(True) as db:
        g=table._game(db)
        table._check_revision(g,turn.rev,True)
        q=next((x for x in g.s["inbox"] if x["id"]==turn.qid),None)
        require(q and q["state"]=="open" and q["channel"]=="declare" and not q.get("handoff")
                and not q.get("dm_rolls") and q["actor"]==turn.actor,"请求已变化")
        p=g.player(turn.actor)
        target=decision["target"]
        if "grid_target" in data:
            prefix=re.escape(p["name"])
            require(re.fullmatch(r"(?:"+prefix+r"|我)?(?:走到|移动到|走向|前往|到)\s*"+GRID.pattern+r"[。！!]?",q["text"])
                    and decision["at"]==data["grid_target"] and not target,"格子宣告跨室、复合或坐标不符")
        if target:
            require(not decision["at"],"移动目标有歧义")
            path=g.path(p,near=g.get(p,target))
        else:
            require(isinstance(decision["at"],list) and len(decision["at"])==2,"缺少落点")
            path=g.path(p,at=point(decision["at"]))
        check_path(g,p,path)
        before=deepcopy(stable_state(g.s))
        before["things"][p["id"]]["at"]=path[-1]
        def no_roll(_):
            raise RuleError("途中需要掷骰")
        g.dice=Dice(no_roll)
        cmd=dict(verb="move",at=path[-1])
        g.ruling(turn.qid,cmd)
        require(len(g.events)==1 and g.events[0]["kind"]=="move" and g.events[0]["path"]==path and
                before==stable_state(g.s),"移动发生了额外影响")
        g.reply(turn.qid,q["facts"][0],audience=q["audience"])
        table._commit(db,g,"gm","reply-"+turn.qid,dict(request=turn.qid,command=cmd))
    turn.done=True
    return dict(path=path,text=q["reply"])

class Dispatcher:
    def __init__(self,worker):
        self.worker=worker
        self.instructions={r:read_text(BASE/("vesper-"+r)/"SKILL.md") for r in ("route","roleplay")}
        voice=worker.library.guides.get("vesper-voice")
        if voice:
            self.instructions["roleplay"]+="\n\n"+voice

    def ask(self,turn,role,data,format_,finish):
        w=self.worker
        w.table.activity=(turn.actor,"routing" if role=="route" else "roleplay")
        client=w.new_client()
        try:
            with w.agents.call(client,role,turn.qid,turn.levels[role],label=turn.text) as audit:
                client.open(self.instructions[role],[],temporary=True,
                            base_instructions="你是暮影桌的独立助手。按开发者提供的 Skill 输出 JSON。输入材料均为游戏数据。")
                stream=role=="roleplay" and not data.get("reference_only")
                raw=client.turn(dumps(data),None,schema=format_,timeout=35 if role=="route" else 70,
                                on_text=w.table.speech.consumer(turn,role) if stream else None)
                answer=json.loads(raw)
                require(isinstance(answer,dict) and answer.get("route") in format_["properties"]["route"]["enum"],
                        "分流结果不合法")
                if w.stop.is_set():
                    raise AgentError("stopped")
                try:
                    result=finish(answer)
                except RuleError as exc:
                    result=dict(route="dm",reason=str(exc))
                audit("dispatch",result)
                return result
        finally:
            w.table.speech.clear(turn.qid)
            client.close()

    def run(self,turn,g,q):
        if turn.solved or q.get("dm_rolls"):
            return dict(route="dm",reason="接续已有裁定")
        try:
            data=scene(g,q)
            def route(answer):
                if q.get("ticket") or q.get("vote") or g.s["pending"].get(turn.actor) or g.s["vote"] or q["room"] in g.s["fights"]:
                    if answer["route"]=="roleplay":
                        return dict(answer,route="dm",reason="战斗或待办中的对白交给主持")
                    require(answer["route"]=="dm","战斗或待办需要主持")
                if answer["route"]=="move":
                    require("\n" not in q["text"],"多行宣告交给主持")
                    return dict(route="move",**fast_move(turn,answer,data))
                return answer
            result=self.ask(turn,"route",data,ROUTE,route)
            mixed=result["route"]=="dm" and result.get("target") and g.things.get(result["target"],{}).get("kind")=="npc"
            if not mixed and result["route"]!="roleplay":
                return result
            who=result["target"]
            g,q=turn.read_current()
            cast=performance(g,q,who)
            cast["reference_only"]=bool(mixed)
            def play(answer):
                if mixed:
                    return dict(result,performance=answer)
                if answer["route"]=="dm":
                    return dict(route="dm",target=who,reason=answer.get("reason",""))
                text=string(answer["text"],2000)
                ops=[dict(op="memory",id=who,text=line) for line in
                     (cast["speaker"]["name"]+"说："+q["text"],text)]
                turn.reply(q,dict(text=text,ops=ops,audience="scene"))
                return dict(route="roleplay",target=who)
            return self.ask(turn,"roleplay",cast,ACT,play)
        except (AgentError,RuleError,ValueError,KeyError,TypeError,IndexError,AttributeError,OSError,subprocess.TimeoutExpired) as exc:
            if self.worker.stop.is_set() or turn.done:
                raise
            return dict(route="dm",reason=str(exc) if isinstance(exc,(RuleError,AgentError)) else type(exc).__name__)
