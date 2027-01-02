"""One campaign per SQLite database. Authority is the holder of this local file.

All writers (HTTP players, local DM and optional Codex agent) use the same BEGIN
IMMEDIATE boundary. Events persist with their original audience even after travel.
"""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import sys
import time
from .records import publish, speech, transcript
from . import audience
from .director import validate_world
from .game import Game
from .streaming import Speech
from .primitives import require, integer, ident, notation, parse_roll, string

ROOT=Path(__file__).resolve().parent.parent
DEFAULT=ROOT/"modules"/"death_house.json"
SAVES=Path(os.environ["VESPER_TABLES"]).expanduser().resolve() if os.getenv("VESPER_TABLES") else ROOT/".local"

def dumps(value):
    return json.dumps(value,ensure_ascii=False,separators=(',',':'),allow_nan=False)

def campaign(name):
    require(isinstance(name,str) and re.fullmatch(r"[\w-]{1,45}",name),"桌名仅支持文字、字母、数字、横线和下划线")
    return SAVES/name/"table.sqlite"

def digest(text):
    require(isinstance(text,str) and 8<=len(text)<=120,"无效凭证")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def nonce(value):
    require(isinstance(value,str) and re.fullmatch(r"[a-zA-Z0-9_-]{6,100}",value),"请求编号无效")
    return value

SCHEMA="""
CREATE TABLE IF NOT EXISTS snapshot (id INTEGER PRIMARY KEY CHECK (id=1), rev INTEGER, data TEXT);
CREATE TABLE IF NOT EXISTS permissions (hash TEXT PRIMARY KEY, seat TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS receipts (seat TEXT, uid TEXT, action TEXT, rev INTEGER, answer TEXT, PRIMARY KEY (seat,uid));
CREATE TABLE IF NOT EXISTS journal (n INTEGER PRIMARY KEY, rev INTEGER, data TEXT);
CREATE TABLE IF NOT EXISTS config (key TEXT PRIMARY KEY, value TEXT);
"""

class Table:
    def __init__(self,path,dice=None):
        self.path=Path(path)
        self.dice=dice
        self.narrate=False
        self.activity=None
        self.tasks={}
        self.speech=Speech()
        self.rendering=None
        # Public players share a character, never a local host/DM credential.
        self._sessions={}

    @contextmanager
    def db(self,write=False,create=False,*,export=True):
        require(create or self.path.is_file(),"团桌不存在，请先创建")
        con=sqlite3.connect(self.path,timeout=10,isolation_level=None)
        try:
            if create:
                con.executescript(SCHEMA)
            con.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield con
            changed=write and con.total_changes
            con.commit()
            if changed and export:
                # Never acknowledge the same roll twice after a disk error.
                # An interrupted export is rebuilt on the next write or launch.
                try:
                    con.execute("BEGIN IMMEDIATE")
                    publish(con,self.path.parent)
                    con.commit()
                except (OSError,sqlite3.OperationalError) as exc:
                    print("团桌已存档，无法同步可读记录，请检查目录后运行 ./dm sync。",exc,file=sys.stderr)
        finally:
            con.close()

    def sync_records(self):
        with self.db(True) as db:
            publish(db,self.path.parent)
            return {"rev":db.execute("SELECT rev FROM snapshot").fetchone()[0]}

    def create(self,state,*,module=None):
        validate_world(state)
        start=state["start"]
        require(start["room"] in state["rooms"],"开局位置无效")
        self.path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with self.db(True,True) as db:
            require(not db.execute("SELECT 1 FROM snapshot").fetchone(),"该团已存在，请另选桌名")
            db.execute("INSERT INTO snapshot VALUES(1,?,?)",(state["rev"],dumps(state)))
            if module is not None:
                db.execute("INSERT INTO config VALUES('module',?)",(dumps(module),))
        self.path.chmod(0o600)

    def setting(self,key,default=None):
        with self.db() as db:
            row=db.execute("SELECT value FROM config WHERE key=?",(key,)).fetchone()
            return json.loads(row[0]) if row else default

    def save_setting(self,key,value):
        # Host metadata never changes a player's game revision or narrative.
        with self.db(True,export=False) as db:
            db.execute("INSERT OR REPLACE INTO config VALUES(?,?)",(key,dumps(value)))

    def art_job(self,key,**fields):
        """Change one commission without overwriting another made during a long preview."""
        with self.db(True,export=False) as db:
            row=db.execute("SELECT value FROM config WHERE key='atelier'").fetchone()
            library=json.loads(row[0]) if row else {}
            job=library.setdefault(key,{})
            job.update(fields)
            db.execute("INSERT OR REPLACE INTO config VALUES('atelier',?)",(dumps(library),))

    def deliver(self,key,delivery):
        """Only fill an existing empty visual slot. Never replay an action or move an item."""
        with self.db(True) as db:
            row=db.execute("SELECT value FROM config WHERE key='atelier'").fetchone()
            library=json.loads(row[0])
            g=self._game(db)
            require(g.s.get("designs",{}).get(key)==[],"此造型已完成或委托已撤销")
            g.s["designs"][key]=delivery["tracks"]
            library[key].update(delivery,status="ready",reason="")
            db.execute("UPDATE config SET value=? WHERE key='atelier'",(dumps(library),))
            self._commit(db,g,"gm",secrets.token_hex(10),dict(visual=key),queue_only=True)

    def invite(self):
        token=secrets.token_urlsafe(18)
        with self.db(True) as db:
            db.execute("INSERT INTO permissions VALUES(?,NULL)",(digest(token),))
        return token

    def renew(self,pid):
        token=secrets.token_urlsafe(18)
        files=[]
        with self.db(True) as db:
            for path in self.path.parent.glob("local-?.key"):
                if path.is_symlink() or not path.is_file():
                    continue
                previous=path.read_text(encoding="utf-8").strip()
                row=db.execute("SELECT seat FROM permissions WHERE hash=?",(digest(previous),)).fetchone()
                if row and row[0]==pid:
                    files.append(path)
            require(db.execute("UPDATE permissions SET hash=? WHERE seat=?",(digest(token),ident(pid))).rowcount==1,"席位不存在")
        for path in files:
            path.write_text(token,encoding="utf-8")
            path.chmod(0o600)
        return token

    def authenticate(self,db,token,new=False):
        if token in self._sessions:
            return self._sessions[token]
        row=db.execute("SELECT seat FROM permissions WHERE hash=?",(digest(token),)).fetchone()
        require(row and (new or row[0]),"团桌已更换，请重新选择角色")
        return row[0]

    def characters(self):
        from .world import fields
        with self.db() as db:
            g=self._game(db)
            cards=[]
            for i,template in enumerate(g.roles):
                matches=[g.things[pid] for pid in g.players if g.things[pid]["face"]==i]
                for person in matches or [template]:
                    card=fields(person,"name role portrait level")
                    card.update(index=i,level=person.get("level",1))
                    if matches:
                        card["player"]=person["id"]
                    cards.append(card)
            return dict(title=g.s["title"],roles=cards)

    def choose(self,role,player=None):
        # Recheck in the same write transaction as creation. Two simultaneous
        # selections of an unplayed character must lead to one character sheet.
        with self.db(True) as db:
            g=self._game(db)
            role=integer(role,0,len(g.roles)-1)
            matches=[pid for pid in g.players if g.things[pid]["face"]==role]
            if player is not None:
                require(player in matches,"角色已变更，请重新选择")
            elif matches:
                player=matches[0]
            else:
                player=g.add_player(role=role)
                self._commit(db,g,player,"_start",dict(join=player))
            for session,pid in self._sessions.items():
                if pid==player:
                    return session
            session=secrets.token_urlsafe(24)
            self._sessions[session]=player
            return session

    def _game(self,db):
        row=db.execute("SELECT data FROM snapshot").fetchone()
        require(row,"团桌未初始化")
        return Game(json.loads(row[0]),self.dice)

    def state(self):
        with self.db() as db:
            return self._game(db).s

    def changes_since(self,rev):
        """Avoid decoding the entire campaign and its art on idle DM ticks."""
        with self.db() as db:
            if rev is not None and db.execute("SELECT rev FROM snapshot").fetchone()[0]==rev:
                return None
            return self._game(db).s

    def _commit(self,db,g,pid,uid,action,*,queue_only=False):
        s=g.s
        # Declarations and queue bookkeeping do not change the world a DM saw.
        s.setdefault("world_rev",s["rev"])
        s["rev"]+=1
        if not queue_only:
            s["world_rev"]=s["rev"]
        s["events"]=s["events"][-500:]
        if len(s["inbox"])>200:
            s["inbox"]=[q for q in s["inbox"][:-160] if q["state"]=="open"]+s["inbox"][-160:]
        validate_world(s)
        db.execute("UPDATE snapshot SET rev=?, data=?",(s["rev"],dumps(s)))
        db.executemany("INSERT INTO journal VALUES(?,?,?)",[(e["n"],s["rev"],dumps(e)) for e in g.events])
        result=dict(rev=s["rev"],**g.answer)
        db.execute("INSERT INTO receipts VALUES(?,?,?,?,?)",(pid,uid,dumps(action),s["rev"],dumps(result)))
        return result

    def join(self,token,name="",role=0):
        with self.db(True) as db:
            pid=self.authenticate(db,token,True)
            g=self._game(db)
            if not pid:
                pid=g.add_player(name,role)
                db.execute("UPDATE permissions SET seat=? WHERE hash=?",(pid,digest(token)))
                self._commit(db,g,pid,"_start",dict(join=pid))
            return g.view(pid)

    def view(self,token,since=None,*,watch=None):
        if isinstance(watch,str) and since is not None:
            with self.db() as db:
                pid=self.authenticate(db,token)
                same=since==db.execute("SELECT rev FROM snapshot").fetchone()[0]
            if same:
                self.speech.wait(pid,watch)
        with self.db() as db:
            pid=self.authenticate(db,token)
            rev=db.execute("SELECT rev FROM snapshot").fetchone()[0]
            line=self.speech.current(pid) if isinstance(watch,str) else None
            g=self._game(db) if since!=rev or line else None
            result={"rev":rev} if since==rev else g.view(pid)
            if isinstance(watch,str):
                result["watch"]=""
            if line:
                qid,base,_,text,cursor=line
                q=next((q for q in g.s["inbox"] if q["id"]==qid),None)
                if (q and q["state"]=="open" and not q.get("handoff") and
                        g.s.get("world_rev",rev)<=base<=rev):
                    result.update(watch=cursor,stream=text)
            activity=self.activity
            if activity and activity[0]==pid:
                result["activity"]=activity[1]
            elif pid in self.tasks:
                result["activity"]=self.tasks[pid]
            if self.rendering==pid:
                result["rendering"]=True
            return result

    def preview(self,token,cmd):
        with self.db() as db:
            pid=self.authenticate(db,token)
            return self._game(db).preview(pid,cmd)

    @staticmethod
    def _known(db,pid,uid,action):
        prior=db.execute("SELECT action,answer FROM receipts WHERE seat=? AND uid=?",(pid,nonce(uid))).fetchone()
        if prior:
            require(json.loads(prior[0])==action,"同一请求编号不能用于不同行动")
            return {**json.loads(prior[1]),"replayed":True}

    def declare(self,token,uid,text):
        """A concurrent speaker cannot stale someone else's words."""
        with self.db(True) as db:
            pid=self.authenticate(db,token)
            g=self._game(db)
            action={"declaration":text}
            result=self._known(db,pid,uid,action)
            if not result:
                q=g.declare(pid,text)
                self._attach_shared(db,q)
                result=self._commit(db,g,pid,uid,action,queue_only=True)
            return dict(receipt=result,view=g.view(pid))

    def roll_check(self,token,uid,rev,ticket):
        """Record faces and consume only the ticket. The DM decides what follows."""
        with self.db(True) as db:
            pid=self.authenticate(db,token)
            g=self._game(db)
            action={"roll_check":ticket}
            result=self._known(db,pid,uid,action)
            if not result:
                require(type(rev) is int and isinstance(ticket,str),"检定请求格式错误")
                # The ticket and its immutable expression are the relevant
                # revision. Other seats can roll or move in the meantime.
                prompt=g.s["pending"].get(pid,{})
                require(prompt.get("issued_rev",0)<=rev<=g.s["rev"],"请刷新后确认本次检定")
                g.roll_check(pid,ticket)
                self._attach_shared(db,g.s["inbox"][-1])
                result=self._commit(db,g,pid,uid,action,queue_only=True)
            return dict(receipt=result,view=g.view(pid))

    def dialogue(self,token,after=0,limit=100):
        from itertools import islice
        after=integer(after,0,2**40)
        with self.db() as db:
            pid=self.authenticate(db,token)
            rows=(json.loads(r[0]) for r in db.execute("SELECT data FROM journal WHERE n>? ORDER BY n",(after,)))
            return list(islice(transcript(rows,self._game(db).things,pid),limit))

    def cancel_request(self,qid,*,manual):
        """Close a declaration without a DM turn, event, or change to world_rev."""
        with self.db(True) as db:
            g=self._game(db)
            q=g.request(qid)
            require(manual or not q.get("handoff"),"宣告已交接")
            q["state"]="cancelled"
            # Keep incoming shares available if their intended turn was skipped.
            if q.get("shared_from"):
                pid=q["actor"]
                later=next((r for r in g.pending_requests(pid) if r["event"]>q["event"]),None)
                if later:
                    later["shared_from"]=q["shared_from"]
                else:
                    db.execute("INSERT OR REPLACE INTO config VALUES(?,?)",
                               ("shared_from."+pid,str(q["shared_from"])))
            return self._commit(db,g,"gm","cancel-"+qid,dict(cancel=qid),queue_only=True)

    @staticmethod
    def _selected(db,pid,ids):
        require(isinstance(ids,list) and 1<=len(ids)<=100 and
                all(type(n) is int and 0<n<2**40 for n in ids) and len(set(ids))==len(ids),
                "请选择 1 至 100 条不同的团志消息")
        marks=",".join("?" for _ in ids)
        rows=[json.loads(r[0]) for r in db.execute(
            f"SELECT data FROM journal WHERE n IN ({marks}) ORDER BY n",ids)]
        require(len(rows)==len(ids) and all(pid in e["to"] and speech(e) for e in rows),
                "只能选取本席收到的团志消息")
        return rows

    @staticmethod
    def _attach_shared(db,q):
        # Freeze the delivery interval on the declaration. Retries see exactly
        # the same messages without copying any of their text into the inbox.
        key="shared_from."+q["actor"]
        row=db.execute("SELECT value FROM config WHERE key=?",(key,)).fetchone()
        if row:
            q["shared_from"]=int(row[0])
            db.execute("DELETE FROM config WHERE key=?",(key,))

    def share_journal(self,token,uid,ids,to):
        with self.db(True) as db:
            pid=self.authenticate(db,token)
            action=dict(share_journal=ids,to=to)
            if previous:=self._known(db,pid,uid,action):
                return previous
            g=self._game(db)
            others=[p for p in g.players if p!=pid]
            recipients=others if to=="team" else to
            require(isinstance(recipients,list) and recipients and all(p in others for p in recipients)
                    and len(set(recipients))==len(recipients),"请选择其他已入座的玩家")
            rows=self._selected(db,pid,ids)
            first=g.s["seq"]+1
            for e in rows:
                author={}
                if speech(e)=="player":
                    author=dict(actor=e["actor"],name=e.get("name") or g.things.get(e["actor"],{}).get("name","玩家"))
                g.log(e["text"],recipients,speech(e),**author,forward_of=e["n"],
                      shared_by=pid,shared_name=g.player(pid)["name"])
            db.executemany("INSERT OR IGNORE INTO config VALUES(?,?)",
                           [("shared_from."+p,str(first)) for p in recipients])
            g.answer.update(shared=len(rows),recipients=recipients)
            return self._commit(db,g,pid,uid,action,queue_only=True)

    def notebook(self,token,data):
        """Seat-local free text. Never publish it as a DM page or a world event."""
        with self.db(bool(data),export=False) as db:
            pid=self.authenticate(db,token)
            key="notebook."+pid
            row=db.execute("SELECT value FROM config WHERE key=?",(key,)).fetchone()
            book=json.loads(row[0]) if row else dict(version=0,text="")
            if not data:
                return book
            append=set(data)=={"uid","ids"}
            if append:
                action=dict(append_notes=data["ids"])
                if self._known(db,pid,data["uid"],action):
                    return book
                rows=self._selected(db,pid,data["ids"])
                parts=[]
                for line in transcript(rows,self._game(db).things,pid):
                    by=" · "+line["shared_name"]+" 共享" if line.get("shared_name") else ""
                    parts.append("【"+line.get("name","DM")+by+"】\n"+line["text"])
                text=book["text"]+("\n\n" if book["text"] else "")+"\n\n".join(parts)
            else:
                require(set(data)=={"version","text"} and type(data["version"]) is int and
                        isinstance(data["text"],str),"笔记格式错误")
                text=data["text"]
                if text==book["text"]:
                    return book
                require(data["version"]==book["version"],"笔记已在别处修改，请复制草稿后重新读取")
            require(len(text)<=120000 and all(ord(c)>=32 or c in "\n\r\t" for c in text),
                    "笔记最多 12 万字，不能含控制字符")
            book=dict(version=book["version"]+1,text=text)
            db.execute("INSERT OR REPLACE INTO config VALUES(?,?)",(key,dumps(book)))
            if append:
                db.execute("INSERT INTO receipts VALUES(?,?,?,(SELECT rev FROM snapshot),?)",
                           (pid,data["uid"],dumps(action),"{}"))
            return book

    @staticmethod
    def _check_revision(g,rev,allow_speech):
        require(rev is None or rev==g.s["rev"] or
                (allow_speech and g.s.get("world_rev",g.s["rev"])<=rev<g.s["rev"]),"桌面已变化，请重新读取")

    def resolve(self,qid,cmd,rev=None,uid=None,*,allow_speech=False,step=None):
        return self._step(qid,cmd,None,rev,uid,step,allow_speech)

    def adjudicate(self,qid,ops,rev=None,uid=None,*,step=None,expand_ops=None):
        return self._step(qid,None,ops,rev,uid,step,True,expand_ops)

    def _step(self,qid,cmd,ops,rev,uid,step,allow_speech,expand_ops=None):
        """Each named change is idempotent, not the whole DM turn."""
        action=dict(resolve=qid,command=cmd) if cmd is not None else dict(adjudicate=qid,ops=ops)
        if step is None:
            step=uid or hashlib.sha256(json.dumps(action,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:24]
        step=string(step,100)
        uid=uid or "step-"+digest(qid+" "+step)
        # Registering a new costume may prepend a design once. Use the
        # original DM input as the receipt and replay key on every attempt.
        applied=expand_ops(self,ops) if expand_ops else ops
        with self.db(True) as db:
            prior=self._known(db,"gm",uid,action)
            if prior:
                events=[json.loads(row[0]) for row in db.execute(
                    "SELECT data FROM journal WHERE rev=? ORDER BY n",(prior["rev"],))]
                return dict(prior,step=step,events=events)
            g=self._game(db)
            self._check_revision(g,rev,allow_speech)
            q=g.request(qid)
            require(not any(v.get("key")==step for v in q.get("steps",[])),"步骤名已用，请读取原回执")
            g.ruling(qid,cmd,ops=applied,step=step)
            if applied is not ops:
                q["steps"][-1]["ops"]=ops
            result=self._commit(db,g,"gm",uid,action)
            return dict(result,step=step,events=g.events)

    def dm_rolls(self,qid,ops,rev,*,private_rolls=None):
        """Durable evidence for the DM, without closing the ruling or changing the world."""
        with self.db(True) as db:
            g=self._game(db)
            self._check_revision(g,rev,True)
            q=g.request(qid) if private_rolls is None else None
            saved=q.setdefault("dm_rolls",{}) if q else dict(private_rolls)
            pending={}
            for o in ops:
                require(o.get("op")=="roll" and "key" in o,"分步投骰请单独提交带 key 的 roll")
                key=string(o["key"],64)
                expr=string(o["expr"],20).lower().replace(" ","")
                mode=integer(o.get("mode",0),-1,1)
                parse_roll(expr,mode)
                to=o.get("to","gm")
                if q and to==q["actor"]:
                    to="self"
                if to!="gm":
                    require(audience.seats(g,to,q),"请指定收信人")
                spec=dict(expr=expr,mode=mode,to=to)
                prior=saved.get(key) or pending.get(key)
                if prior:
                    require(all(prior[k]==v for k,v in spec.items()),"此骰已记录，沿用原骰面与受众")
                else:
                    pending[key]=dict(spec,label=string(o.get("label",key),120))
            for key,spec in pending.items():
                d=g.dice.roll(spec["expr"],spec["mode"])
                saved[key]=dict(spec,dice=d)
                to="gm" if spec["to"]=="gm" else audience.seats(g,spec["to"],q)
                g.log(spec["label"]+" · "+notation(d),to,"roll",dice=d,internal=True)
            if pending:
                self._commit(db,g,"gm",secrets.token_hex(10),dict(dm_rolls=qid,keys=list(pending)),queue_only=True)
            return dict(rev=g.s["rev"],dm_rolls=saved,resolved=False,replayed=not pending)

    def handoff(self,qid,reason="manual",*,world_rev=None):
        with self.db(True) as db:
            g=self._game(db)
            q=next((q for q in g.s["inbox"] if q["id"]==qid and q["state"]=="open"),None)
            if q and not q.get("handoff"):
                if world_rev is None:
                    world_rev=g.s.get("world_rev",g.s["rev"])
                q.update(handoff=True,handoff_reason=reason,handoff_rev=world_rev)
                self._commit(db,g,"gm",secrets.token_hex(10),dict(
                    handoff=qid,reason=reason,channel=q["channel"],at=int(time.time())),queue_only=True)
                return q["channel"]

    def retry(self,token,rev):
        """Requeue just the caller's interrupted request. No new declaration or command."""
        with self.db(True) as db:
            pid=self.authenticate(db,token)
            g=self._game(db)
            require(type(rev) is int and rev==g.s["rev"],"桌面已变化，请刷新后重试")
            q,stall=g.stalled(pid)
            require(q and stall["retry"],"当前没有可重试的主持请求")
            # Read the latest board on resume, without replaying an old command.
            q["resume"]=True
            q["retry_rev"]=g.s.get("world_rev",g.s["rev"])
            for k in ("handoff","handoff_reason","handoff_rev"):
                q.pop(k,None)
            self._commit(db,g,pid,secrets.token_hex(10),dict(retry=q["id"]),queue_only=True)
            return g.view(pid)

    @staticmethod
    def apply_reply(g,reply,ops):
        g.reply(reply["id"],reply.get("text",""),ops,reply.get("to"),reply.get("approve",False))
        if reply.get("pages"):
            require(all(row.get("op")=="page" for row in reply["pages"]),"只允许补写笔记")
            g.apply_ops(reply["pages"])

    def direct(self,ops=None,*,reply=None,actor=None,rev=None,uid=None,allow_speech=False,command=None):
        uid=uid or secrets.token_hex(10)
        action=dict(reply=reply,ops=ops,actor=actor)
        if command is not None:
            require(not (reply or actor or ops) and isinstance(command,dict),"请单独提交主持快捷操作")
            action["command"]=command
        with self.db(True) as db:
            prior=self._known(db,"gm",uid,action)
            if prior:
                return dict(prior,events=[json.loads(row[0]) for row in db.execute(
                    "SELECT data FROM journal WHERE rev=? ORDER BY n",(prior["rev"],))])
            g=self._game(db)
            self._check_revision(g,rev,allow_speech)
            if command is not None:
                g.act(None,command,directed=True)
            elif reply:
                self.apply_reply(g,reply,ops)
            else:
                g.apply_ops(ops,g.player(actor) if actor else None)
            answer=self._commit(db,g,"gm",uid,action)
            return dict(answer,events=g.events)

    def history(self,after=0,pid=None,limit=100,token=None):
        after=integer(after,0,2**40)
        limit=integer(limit,1,500)
        with self.db() as db:
            if token is not None:
                pid=self.authenticate(db,token)
            out=[]
            for row in db.execute("SELECT data FROM journal WHERE n>? ORDER BY n",(after,)):
                e=json.loads(row[0])
                if pid and pid not in e["to"]:
                    continue
                if pid:
                    e.pop("to",None)
                    if pid not in e.pop("motion_to",[pid]):
                        e.pop("map_path",None)
                out.append(e)
                if len(out)>=limit:
                    break
            return out

    def recap(self,pid=None,after=0,token=None):
        from .recap import summarize
        after=integer(after,0,2**40)
        with self.db() as db:
            if token is not None:
                pid=self.authenticate(db,token)
            rows=db.execute("SELECT data FROM journal WHERE n>? ORDER BY n",(after,))
            return summarize(self._game(db),pid,(json.loads(row[0]) for row in rows),after)

    def export(self,filename):
        dst=Path(filename)
        require(not dst.exists(),"目标已存在")
        with self.db() as db:
            con=sqlite3.connect(dst)
            try:
                db.backup(con)
            finally:
                con.close()
        dst.chmod(0o600)
