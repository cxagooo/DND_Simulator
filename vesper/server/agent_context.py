"""Host-only campaign sources and the complete speech archive. No network paths."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from . import layout
from .primitives import distance,integer,require,string
from .records import resources,speech
from .store import ROOT,DEFAULT,dumps
from .voice import style_text

BASE=ROOT/"skills"
ORIGINAL=ROOT.parent/"output"/"pdf"/"Death-House.pdf"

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


def history(table,*,player=None,after=0,before=2**40,query="",limit=100,recent=False):
    """Page through speeches older than the scene cache. Preserve their historical audiences."""
    after=integer(after,0,2**40)
    before=integer(before,1,2**40)
    limit=integer(limit,1,300)
    require(isinstance(query,str) and len(query)<=180,"搜索词过长")
    result=[]
    chars=0
    with table.db() as db:
        order="DESC" if recent else "ASC"
        for row in db.execute("SELECT data FROM journal WHERE n>? AND n<? ORDER BY n "+order,(after,before)):
            event=json.loads(row[0])
            role=speech(event)
            if not role or player and player not in event["to"] or query.casefold() not in event["text"].casefold():
                continue
            if len(result)>=limit or chars>=22000:
                break
            result.append(dict(n=event["n"],time=event["t"],speaker=event.get("actor","player") if role=="player" else "DM",
                               delivered_to=event["to"],text=event["text"],
                               **({"forward_of":event["forward_of"]} if event.get("forward_of") else {})))
            chars+=len(event["text"])
    return result[::-1] if recent else result


def chapter(book,offset=0,query=""):
    pos=integer(offset,0,len(book))
    if query:
        i=book.lower().find(string(query,160).lower(),pos)
        if i<0:
            return dict(found=False,length=len(book))
        pos=max(pos,i-400)
    snippet=book[pos:pos+18000]
    return dict(start=pos,next=pos+len(snippet),length=len(book),text=snippet)


def brief_notes(notes):
    """Leave the full notebook in the save, even if it has outgrown a single turn."""
    if sum(len(key)+len(value) for key,value in notes.items())<=8000:
        return notes
    return dict(sections=list(notes),last_entries={k:v[:900] for k,v in list(notes.items())[-4:]},
                hint="内容已节选。用 vesper_read source=notes，按章节名 query 或 offset 翻阅。人物卡加 player。")


def brief_card(card):
    return dict(card,notes=brief_notes(card.get("notes",{})))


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
    public["nearby"]=[{k:e[k] for k in ("id","kind","name","room","at","size","open","wall","actions","extra","detail","variant") if k in e}
                      for e in plan["others"]]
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
        state=table.state()
        self.guides=skills(voice,extra)
        original=state["origin"]=="death_house"
        self.file=Path(book).resolve() if book else None
        if self.file is None and original and ORIGINAL.is_file() and shutil.which("pdftotext"):
            self.file=ORIGINAL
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
            if content:
                clipped=content[:175000]
                if clipped!=content:
                    clipped+=f"\n[共 {len(content)} 字，用 vesper_read 继续读 {k}，offset={len(clipped)}]"
                entries.append(f"## {k} · 主持私有底稿\n{clipped}")
        return "\n\n".join(entries)

    def read(self,args):
        source=args["source"]
        if source=="designs":
            return self.designs()
        if source=="pdf":
            return page_image(self.file,args["page"])
        if source=="journal":
            return history(self.table,**{k:args[k] for k in ("player","after","before","query","limit","recent") if k in args})
        if source=="character":
            return brief_card(resources(self.table.state())["players"][args["player"]])
        if source=="notes":
            notes=self.table.state().get("pages",{}).get(args.get("player","gm"),{})
            if "query" in args or "offset" in args:
                return chapter("\n\n".join(f"## {k}\n{v}" for k,v in notes.items()),
                               args.get("offset",0),args.get("query",""))
            return brief_notes(notes)
        require(source in self.corpus,"未知资料，使用 book/module/layout/skills/protocol/actions/cast")
        return chapter(self.corpus[source],args.get("offset",0),args.get("query",""))

    def designs(self,state=None):
        descriptions={k:dict(status=v.get("status","ready"),description=v.get("description",v.get("brief","")[:120]))
                      for k,v in self.table.setting("atelier",{}).items()}
        if self.module.get("id")=="death_house":
            descriptions.setdefault("wolf_steel",dict(status="available",description="狼首钢盔、胸甲与金边披风，骑士身形。可直接使用 fit.design。"))
        for k,tracks in (state or self.table.state()).get("designs",{}).items():
            descriptions.setdefault(k,dict(status="ready" if tracks else "pending"))
        return descriptions

    def now(self,g,q,*,fresh=False):
        state=g.s
        who=q["actor"]
        v=g.view(who)
        public={k:v[k] for k in ("room","me","bag","here","ticket","round","order","active","party","vote","routes") if k in v}
        public["me"]=brief_card(public["me"])
        commands=[]
        for e in public["here"]+public["bag"]:
            for key in ("parts","visuals","close_parts","outlook"):
                e.pop(key,None)
            source=g.things[e["id"]]
            for key,spec in source.get("commands",{}).items():
                if spec.get("dm_only"):
                    commands.append(dict(target=e["id"],key=key,label=spec["label"],
                                         suggested_when=spec.get("when",{})))
        map_context(g,v,public)
        designs=self.designs(state)
        if len(designs)>30:
            designs=dict(keys=list(designs),hint="用 vesper_read source=designs 查完整造型清单。")
        packet=dict(rev=state["rev"],clock=state["clock"],speaker=who,request=q,
                    designs=designs,dm_commands=commands,
                    board=dict(seats=[dict(id=p["id"],name=p["name"],room=p["room"],at=p["at"]) for p in g.party()],
                               flags=state["flags"],trackers=state["fights"],prompts=state["pending"],
                               zones=list(state.get("zones",{}).values()),
                               display={p["id"]:p.get("display",{}) for p in g.party()}),
                    seat_view=public,dm_notes=brief_notes(state.get("pages",{}).get("gm",{})),
                    recent=history(self.table,before=q.get("event") or state["seq"]+1,
                                   recent=True,limit=250 if fresh else 18),
                    cards={k:brief_card(c) for k,c in resources(state)["players"].items()} if fresh else None)
        return dumps(packet)
