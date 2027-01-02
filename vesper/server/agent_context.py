"""Host-only campaign sources and the complete speech archive. No network paths."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from . import layout
from .agent_packet import ContextWindow,combatants,live_card,seat_encounters
from .game import Game
from .primitives import distance,integer,require,string
from .records import resources,roster,speech
from .store import ROOT,DEFAULT,dumps
from .voice import style_text
from .world import fields

BASE=ROOT/"skills"
ORIGINAL=ROOT.parent/"output"/"pdf"/"Death-House.pdf"
SHELF=ORIGINAL.parent/"5e-2014"
BOOKS={"death_house":ORIGINAL,"black_road":SHELF/"DDAL05-02-The-Black-Road-EN.pdf"}
REFERENCES={"dmg":SHELF/"城主指南-2014-简中阅读版.pdf","road_zh":SHELF/"黑路-DDAL05-02-简中对照.pdf"}
# Never load instructions from arbitrary paths in a table or module.
GUIDES={"black_road":"vesper-black-road"}

def general_skill():
    return next((root/"dnd-dm"/"SKILL.md" for root in (BASE,ROOT.parent/"skills")
                 if (root/"dnd-dm"/"SKILL.md").is_file()),None)

def read_text(path,limit=4_000_000):
    require(path.is_file() and path.stat().st_size<=limit,"主持资料不存在或过大")
    return path.read_text(encoding="utf-8-sig").strip()

def skills(voice="default",extra=()):
    result={}
    general=general_skill()
    if general:
        result["dnd-dm"]=read_text(general)
    result["vesper-dm"]=read_text(BASE/"vesper-dm"/"SKILL.md")
    selected=style_text(voice)
    if selected:
        result["vesper-voice"]=selected
    for path in extra:
        path=Path(path)
        if path.is_dir():
            path=path/"SKILL.md"
        name=path.parent.name if path.name=="SKILL.md" else path.stem
        require(name and name not in result,"补充 Skill 名称重复")
        result[name]=read_text(path,60_000)
    return result

def source_book(file):
    if not file:
        return ""
    if file.suffix.lower()!=".pdf":
        return read_text(file)
    require(shutil.which("pdftotext"),"PDF 需要 Poppler 的 pdftotext，或改用 --book 指定文本")
    result=subprocess.run(["pdftotext","-enc","UTF-8",str(file.resolve()),"-"],stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL,timeout=35)
    require(result.returncode==0 and 0<len(result.stdout)<=6_000_000,"模组 PDF 无法提取正文")
    pages=result.stdout.decode().strip().split("\f")
    require(any(s.strip() for s in pages),"PDF 没有可检索的正文")
    return "\n".join(f"## p.{n+1}\n{s.strip()}" for n,s in enumerate(pages))

def page_image(path,n):
    require(path and path.suffix.lower()==".pdf" and shutil.which("pdftoppm"),"未配置 PDF 或缺少 pdftoppm")
    page=str(integer(n,1,800))
    result=subprocess.run(["pdftoppm","-f",page,"-l",page,"-scale-to","1750","-singlefile","-png",
                           str(path.resolve())],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=30)
    require(result.returncode==0 and result.stdout.startswith(b"\x89PNG"),"未找到这页地图")
    return dict(page=n,png=result.stdout)


def ignored_declarations(state,*,review=False):
    # The transcript retains the player's words. A skipped or still queued
    # declaration must not become an instruction for a different player turn.
    return {q.get("event") for q in state["inbox"]
            if q["state"]=="cancelled" or (review and q["state"]=="open")}


def history(table,*,player=None,after=0,before=2**40,query="",limit=100,recent=False,players_before=None,
            anchor=None,shared_only=False,shared_before=None,skip=()):
    """Page through speeches older than the scene cache. Preserve their historical audiences."""
    after=integer(after,0,2**40)
    before=integer(before,1,2**40)
    limit=integer(limit,1,300)
    require(isinstance(query,str) and len(query)<=180,"搜索词过长")
    result=[]
    chars=0
    anchor_seat=anchor
    with table.db() as db:
        order="DESC" if recent else "ASC"
        for row in db.execute("SELECT data FROM journal WHERE n>? AND n<? ORDER BY n "+order,(after,before)):
            event=json.loads(row[0])
            if event["n"] in skip:
                continue
            role=speech(event)
            if shared_only and not event.get("shared_by"):
                continue
            if event.get("shared_by") and shared_before is not None:
                if anchor_seat not in event["to"] or event["n"]>=shared_before:
                    continue
            if role=="player" and players_before is not None and event["n"]>=players_before:
                continue
            if not role or player and player not in event["to"] or query.casefold() not in event["text"].casefold():
                continue
            # Keep the last ruling delivered to this seat even during long
            # exchanges between other players. It may explain a short "yes".
            if anchor and role=="dm" and not event.get("shared_by") and anchor in event["to"]:
                anchor=None
            elif len(result)>=limit or chars>=22000:
                if anchor:
                    continue
                break
            result.append(dict(n=event["n"],time=event["t"],speaker=event.get("actor","player") if role=="player" else "DM",
                               delivered_to=event["to"],text=event["text"],
                               **fields(event,"forward_of shared_by shared_name")))
            chars+=len(event["text"])
    return result[::-1] if recent else result


def shared_context(table,q):
    """New copies are separate from the eight-line recap and from NPC knowledge."""
    if not q.get("shared_from"):
        return {}
    rows=history(table,player=q["actor"],after=q["shared_from"]-1,before=q["event"],
                 shared_only=True,recent=True,limit=300)
    data=dict(shared=rows)
    if rows and rows[0]["n"]>q["shared_from"]:
        data["shared_earlier"]=dict(source="journal",player=q["actor"],after=q["shared_from"]-1,
                                    before=rows[0]["n"])
    return data


def chapter(book,offset=0,query="",limit=4800):
    pos=integer(offset,0,len(book))
    require(type(limit) is int and limit>0,"请指定正整数的字符数")
    limit=min(limit,18000)
    if query:
        term=string(query,160).lower()
        i=book.lower().find(term,pos)
        if i<0:
            return dict(found=False,length=len(book))
        # A small requested excerpt should still contain the match.
        pos=max(pos,i-min(400,max(0,limit-len(term))//3))
    snippet=book[pos:pos+limit]
    return dict(start=pos,next=pos+len(snippet),length=len(book),text=snippet)


def brief_notes(notes):
    """Leave the full notebook in the save, even if it has outgrown a single turn."""
    if sum(len(key)+len(value) for key,value in notes.items())<=8000:
        return notes
    return dict(sections=list(notes),last_entries={k:v[:900] for k,v in list(notes.items())[-4:]},
                hint="内容已节选。用 vesper_read source=notes，按章节名 query 或 offset 翻阅。人物卡加 player。")


def brief_card(card):
    return dict(card,notes=brief_notes(card.get("notes",{})))


def brief_module(data):
    """Keep every game object and GM note. Geometry stays available via read."""
    def piece(obj):
        return {k:v for k,v in obj.items() if k not in ("parts","close_parts")}
    return dict(data,designs=list(data.get("designs",{})),
                rooms=[dict(r,decor=[piece(e) for e in r.get("decor",[])]) for r in data["rooms"]],
                things=[piece(e) for e in data["things"]])


def map_context(g,v,public):
    """Keep the seat's actual projection. Door routes are not lines of fire."""
    plan=v["floorplan"]
    origins={r["id"]:r["origin"] for r in plan["rooms"]}
    rid=v["room"]["id"]
    eye=layout.add(origins[rid],v["me"]["at"])
    public["me"]["map_at"]=eye
    public["connected"]=[{k:r[k] for k in ("id","name","origin","size","void") if k in r}
                         for r in plan["rooms"]]
    public["open_links"]=[{k:link[k] for k in ("door","a","b","cells")} for link in plan["links"]]
    public["zones"]=v["zones"]+plan["zones"]
    public["nearby"]=[dict(e) for e in plan["others"]]
    for obj in public["here"]+public["nearby"]:
        if "at" not in obj:
            continue
        cell=layout.add(origins[obj.get("room",rid)],obj["at"])
        obj.update(map_at=cell,grid_ft=distance(dict(obj,at=cell),eye))
        if g.things[obj["id"]].get("opaque"):
            obj["opaque"]=True


class Library:
    def __init__(self,table,*,voice="default",extra=(),book=None):
        self.table=table
        self.context=ContextWindow()
        state=table.state()
        self.guides=skills(voice,extra)
        guide=GUIDES.get(state["origin"])
        if guide and guide not in self.guides:
            self.guides[guide]=read_text(BASE/guide/"SKILL.md")
        original=state["origin"]=="death_house"
        self.file=Path(book).resolve() if book else None
        default=BOOKS.get(state["origin"])
        if self.file is None and default and default.is_file() and shutil.which("pdftotext"):
            self.file=default
        self.references={}
        self.module=table.setting("module")
        self.needs_module_record=not self.module
        if not self.module:
            if original:
                self.module=json.loads(read_text(DEFAULT))
            else:
                self.module={k:state[k] for k in ("title","origin","start","rooms","things","meta")}
        self.book=source_book(self.file)
        self.corpus={"book":self.book,"module":dumps(self.module),
                     "layout":dumps(layout.authored(state["origin"])),
                     "skills":dumps(self.guides),"actions":read_text(ROOT/"AGENTS.md"),
                     "protocol":read_text(ROOT/"docs"/"protocol.md")}
        from .voice import cast_source
        voicepath=cast_source(state["origin"])
        if voicepath:
            self.corpus["cast"]=read_text(voicepath)
        self.signature=hashlib.sha256(dumps(self.corpus).encode()).hexdigest()

    def instructions(self):
        return "\n\n".join(f"## Skill {k}\n{v}" for k,v in self.guides.items())

    def prepare(self):
        entries=[]
        for k in ("book","module","layout","cast"):
            content=self.corpus.get(k,"")
            if k=="module" and len(content)>175000 and isinstance(self.module.get("rooms"),list):
                content=dumps(brief_module(self.module))
            if content:
                clipped=content[:175000]
                if clipped!=content:
                    clipped+=f"\n[共 {len(content)} 字，用 vesper_read 继续读 {k}，offset={len(clipped)}]"
                entries.append(f"## {k} · 主持私有底稿\n{clipped}")
        return "\n\n".join(entries)

    def read(self,args):
        source=args["source"]
        page={k:args[k] for k in ("offset","query","limit") if k in args}
        if source in REFERENCES:
            path=REFERENCES[source]
            if not path.is_file() or not shutil.which("pdftotext"):
                return dict(found=False,reason="本机没有该参考书或缺少 pdftotext")
            if source not in self.references:
                self.references[source]=source_book(path)
            return chapter(self.references[source],**page)
        if source=="designs":
            return self.designs()
        if source=="roster":
            return roster(self.table.state())
        if source=="pdf":
            return page_image(self.file,args["page"])
        if source=="journal":
            return history(self.table,**{k:args[k] for k in ("player","after","before","query","limit","recent") if k in args})
        if source=="character":
            return brief_card(resources(self.table.state())["players"][args["player"]])
        if source=="notes":
            notes=self.table.state().get("pages",{}).get(args.get("player","gm"),{})
            if page:
                return chapter("\n\n".join(f"## {k}\n{v}" for k,v in notes.items()),**page)
            return brief_notes(notes)
        require(source in self.corpus,"未知资料，使用 book/module/layout/skills/protocol/actions/cast")
        return chapter(self.corpus[source],**page)

    def designs(self,state=None):
        descriptions={k:dict(status=v.get("status","ready"),description=v.get("description",v.get("brief","")[:120]))
                      for k,v in self.table.setting("atelier",{}).items()}
        if self.module.get("id")=="death_house":
            descriptions.setdefault("wolf_steel",dict(status="available",description="狼首钢盔、胸甲与金边披风，骑士身形。可直接使用 fit.design。"))
        for k,tracks in (state or self.table.state()).get("designs",{}).items():
            descriptions.setdefault(k,dict(status="ready" if tracks else "pending"))
        return descriptions

    def backstage(self,state,text):
        data=resources(state)
        rooms={state["things"][pid]["room"] for pid in state["players"]}
        cast={k:fields(o,"name kind room at hp maximum ac hidden dead prone effects")
              for k,o in state["things"].items() if o.get("room") in rooms
              and o["kind"] in ("npc","foe") and not o.get("removed")}
        data.update(combatants=combatants(state),prompts=state["pending"],ended=state["ended"],
                    rooms={k:fields(state["rooms"][k],"name size light") for k in sorted(rooms)},
                    cast=cast,flags=state["flags"],seat_views=seat_encounters(Game(state)),
                    zones=[z for z in state.get("zones",{}).values() if z.get("room") in rooms],
                    memory={k:dict(count=len(v),latest=v[-1][:300]) for k,v in state["memory"].items()
                            if k in cast and v})
        return dumps(self.context.private(dict(human_dm=text,resources=data,
                     dm_notes=state.get("pages",{}).get("gm",{}),
                     recent=history(self.table,before=state["seq"]+1,recent=True,limit=8,
                                    skip=ignored_declarations(state)))))

    def now(self,g,q,*,fresh=False):
        state=g.s
        if fresh:
            self.context.reset()
        who=q["actor"]
        v=g.view(who)
        public={k:v[k] for k in ("room","me","bag","here","ticket","round","order","active","party","vote") if k in v}
        # Public entity data only describes the miniature, not consumable state.
        public["bag"]=[dict(item,**fields(g.things[item["id"]],"empty tag use")) for item in v["bag"]]
        commands=[]
        for e in public["here"]+public["bag"]:
            source=g.things[e["id"]]
            for key,spec in source.get("commands",{}).items():
                if spec.get("dm_only"):
                    commands.append(dict(target=e["id"],key=key,label=spec["label"],
                                         suggested_when=spec.get("when",{})))
        map_context(g,v,public)
        # Earlier tasks can finish after this request queued. Include their
        # rulings without treating later declarations as this turn.
        before=q.get("event") or state["seq"]+1
        dispatch=q.get("dispatch",{})
        latest=dispatch.get("review") or dispatch.get("scheduled")
        # The acting seat's live stats are already in seat_view.me.
        seats=[fields(p,"id name room at worn armor") if p["id"]==who else live_card(p) for p in g.party()]
        packet=dict(rev=state["rev"],clock=state["clock"],speaker=who,request=q,
                    dm_commands=commands,
                    board=dict(seats=seats,combatants=combatants(state),
                               flags=state["flags"],trackers=state["fights"],prompts=state["pending"],
                               zones=list(state.get("zones",{}).values()),
                               display={p["id"]:p.get("display",{}) for p in g.party()}),
                    seat_view=public,dm_notes=state.get("pages",{}).get("gm",{}),
                    recent=history(self.table,before=state["seq"]+1 if latest else before,
                                   players_before=before,recent=True,limit=8,anchor=who,
                                   skip=ignored_declarations(state,review=dispatch.get("review")),
                                   shared_before=q.get("shared_from",before)),
                    **shared_context(self.table,q))
        if tracked:=roster(state):
            packet["board"]["roster"]=tracked
        return dumps(self.context.player(packet,state.get("memory",{})))
