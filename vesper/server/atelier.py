"""A second Codex agent creates portable visual programs, without access to the campaign."""
from copy import deepcopy
import sqlite3
import json
import threading
from .agent_context import BASE,read_text,chapter
from .agent_rpc import AgentError,spec
from .appearance import validate_tracks
from .catalog import MODELS
from .game import Game
from .primitives import require,ident,string
from .review import declined
from .scenery import PARTS
from .store import DEFAULT,ROOT,dumps
from .tools import S,I,A
from .world import fields,load_module

SOURCES={"godot":"client/world/pieces.gd","figure":"client/world/figures.gd","three":"web/miniatures.js",
         "tracks":"client/world/visual_track.gd","validation":"server/appearance.py"}
ART_FIELDS="model face hue skin shield prone size parts lit open"
TOOLS=[
    spec("engine_reference","查看接口，source 可用 catalog、godot、figure、three、tracks、validation。",
         dict(source=S,offset=I,query=S)),
    spec("engine_validate","在副本校验几何、顶点、关键帧和实际目标挂载。",dict(tracks=A),["tracks"]),
    spec("engine_preview","最多四次。在隔离样板上渲染实际试装效果。可用 renderer=web/godot 和 yaw 调整。",dict(tracks=A,renderer=S,yaw=I),["tracks"]),
    spec("engine_deliver","交付造型。省略 tracks 则使用上次通过校验的版本。description 简述结果。",dict(tracks=A,description=S),["description"])
]

def sample(target,tracks,renderer="web",yaw=0):
    from .render import render
    # Never show an engine specialist a real player's journal, map or personal card.
    g=Game(load_module(DEFAULT,"foyer"))
    pid=g.add_player("试装")
    v=g.view(pid)
    model=dict(target,id="prototype",kind="prop",at=[2,2],name="试装",detail="造型预览",
               desc="",visuals=tracks,actions=[],extra={})
    v.update(here=[e for e in v["here"] if e["id"]==pid]+[model],dialogue=[],events=[],bag=[])
    return dict(png=render(v,dict(mode="inspect",target="prototype",renderer=renderer,yaw=yaw)))


class Draft:
    def __init__(self,g,who,key,brief):
        self.g=g
        self.who=who
        self.key=key
        self.brief=brief
        self.target=fields(g.things[who],ART_FIELDS)
        self.delivery=None
        self.previewed=0
        self.calls=0
        self.latest=None

    def __call__(self,name,args):
        require(not self.delivery,"已经交付")
        self.calls+=1
        require(self.calls<=24,"本次制作已到上限")
        if name=="engine_reference":
            src=args.get("source","catalog")
            if src=="catalog":
                return dict(parts=PARTS,models=sorted(MODELS))
            require(src in SOURCES,"请选择渲染接口")
            file=ROOT/SOURCES[src]
            if not file.is_file():
                return dict(parts=PARTS,models=sorted(MODELS))
            return chapter(read_text(file),args.get("offset",0),args.get("query",""))
        require(name in ("engine_preview","engine_validate","engine_deliver"),"仅允许造型工具")
        tracks=args.get("tracks",self.latest)
        validate_tracks(tracks)
        require(len(dumps(tracks))<64000,"单个造型过大")
        from .director import validate_world
        copy=Game(deepcopy(self.g.s))
        copy.apply_ops([dict(op="design",key=self.key,tracks=tracks)])
        validate_world(copy.s)
        if name=="engine_preview":
            require(self.previewed<4,"请根据已取得的预览交付")
            self.previewed+=1
            self.latest=tracks
            return dict(sample(self.target,tracks,args.get("renderer","web"),args.get("yaw",0)),
                        previews_left=4-self.previewed)
        self.latest=tracks
        if name=="engine_deliver":
            self.delivery=dict(tracks=tracks,description=string(args["description"],400))
        return dict(valid=True,delivered=bool(self.delivery),groups=len(tracks),parts=sum(len(t["parts"]) for t in tracks))


def commission(turn,g,args):
    target=ident(args["target"])
    brief=string(args["brief"],1200)
    key=ident(args["key"])
    require(key!="costume" and target in g.things and not g.things[target].get("removed"),"需要有效的编号和目标")
    saved=turn.table.setting("atelier",{})
    ready=key in presets(g.s) or bool(g.s.get("designs",{}).get(key))
    if ready:
        return dict(key=key,ready=True,reused=True,apply=dict(op="visual",id=target,key=key,design=key))
    reused=key in saved or key in g.s.get("designs",{})
    if not reused or saved.get(key,{}).get("status")=="failed":
        require(turn.projects.get("calls",0)<3,"本轮已达制作上限，先按实际情况叙述")
        turn.projects["calls"]=turn.projects.get("calls",0)+1
        require(len(saved)<256 or reused,"本团已保存 256 件造型")
        turn.table.art_job(key,status="queued",request=turn.qid,actor=turn.actor,brief=brief,target=target,reason="",
                          model=fields(g.things[target],ART_FIELDS))
    return dict(key=key,reused=reused,ready=bool(g.s.get("designs",{}).get(key)),
                apply=dict(op="visual",id=target,key=key,design=key),
                hint="在本次 ops 里使用此 key 才会后台制作。穿戴用 fit.design 代替 visual。无需等候，照常裁定和回复。")


class Workshop(threading.Thread):
    """Independent producer. A stop leaves a committed recipe resumable on restart."""
    def __init__(self,worker):
        super().__init__(name="vesper-engine",daemon=True)
        self.worker=worker
        self.table=worker.table

    def next_job(self):
        todo=[(k,v) for k,v in self.table.setting("atelier",{}).items()
              if v["status"] in ("queued","designing")]
        if not todo:
            return None
        active=self.table.state().get("designs",{})
        return next(((k,v) for k,v in todo if active.get(k)==[]),None)

    def run(self):
        while not self.worker.stop.wait(.65):
            try:
                self.process()
            except sqlite3.OperationalError:
                continue

    def process(self):
        entry=self.next_job()
        if entry is None:
            return False
        key,job=entry
        self.table.rendering=job["actor"]
        assistant=self.worker.new_client()
        try:
            self.table.art_job(key,status="designing")
            draft=Draft(Game(self.table.state()),job["target"],key,job["brief"])
            # The same ruling may have just lit or opened the prop. Use the
            # current appearance when available, never its description or history.
            if draft.g.things[job["target"]].get("removed"):
                draft.target=job["model"]
            with self.worker.agents.call(assistant,"engine",job.get("request",key)):
                instructions=read_text(BASE/"vesper-engine"/"SKILL.md")
                review=self.worker.review
                def submit(name,args):
                    if review:
                        note=review.wait(job.get("request",key),"engine",tool=name,args=args,
                                         key=key,brief=job["brief"],tracks=draft.latest if name=="engine_deliver" and "tracks" not in args else None)
                        if note:
                            return declined(note)
                    return draft(name,args)
                if review:
                    instructions+="\n每项工具由主持台按当前模式审批，approved=false 表示未执行。请按 human_dm 的指示修改后再提出。"
                assistant.open(instructions,TOOLS,temporary=True)
                try:
                    assistant.turn(dumps(dict(brief=job["brief"],model=draft.target)),submit,timeout=480)
                except AgentError:
                    if draft.delivery is None:
                        raise
                if draft.delivery is None and draft.latest and not self.worker.stop.is_set():
                    assistant.turn("需要使用 engine_deliver 提交已校验的版本。可以省略 tracks。",submit,timeout=90)
                require(draft.delivery,"没有收到造型")
                self.table.deliver(key,dict(draft.delivery,calls=draft.calls,previews=draft.previewed))
        except Exception as exc:
            reason=exc.reason if isinstance(exc,AgentError) else type(exc).__name__
            if self.worker.stop.is_set():
                self.table.art_job(key,status="queued")
            else:
                self.table.art_job(key,status="failed",reason=reason)
                print("造型未交付",key,reason,"已记录的剧情和棋盘未变",flush=True)
        finally:
            self.table.rendering=None
            assistant.close()
        return True


def presets(state):
    # Only the artwork is reusable. Never import a test target, AC, time or result.
    if state["origin"]=="death_house":
        sample=json.loads(read_text(ROOT/"examples"/"wolf.json"))[0]
        return {sample["key"]:dict(tracks=sample["tracks"])}
    return {}


def expand(table,ops):
    """Reference a delivered program by key. Registration becomes part of the atomic ruling."""
    def names(value):
        if isinstance(value,list):
            for obj in value:
                yield from names(obj)
        elif isinstance(value,dict):
            if value.get("op") in ("visual","fit") and value.get("design"):
                yield ident(value["design"])
            for child in value.values():
                if isinstance(child,(dict,list)):
                    yield from names(child)
    requested=set(names(ops))
    if not requested:
        return ops
    state=table.state()
    saved=presets(state)|table.setting("atelier",{})
    assigned=set(state.get("designs",{}))
    declared={o.get("key") for o in ops if o.get("op")=="design"}
    return [dict(op="design",key=k,tracks=saved[k].get("tracks",[]),pending=True)
            for k in sorted(requested-assigned-declared) if k in saved]+ops
