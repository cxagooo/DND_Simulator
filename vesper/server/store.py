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
from .records import publish, transcript
from .director import validate_world
from .game import Game
from .streaming import Speech
from .primitives import RuleError, require, integer, ident, notation, parse_roll, string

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
        self.speech=Speech()
        self.rendering=None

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
            require(db.execute("SELECT COUNT(*) FROM permissions WHERE seat IS NOT NULL").fetchone()[0]<4,"已经满员")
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

    @staticmethod
    def authenticate(db,token,new=False):
        row=db.execute("SELECT seat FROM permissions WHERE hash=?",(digest(token),)).fetchone()
        require(row and (new or row[0]),"请检查团桌地址和席位码")
        return row[0]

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
                        g.s.get("world_rev",rev)<=base<=rev and
                        (pid==q["actor"] or pid in q.get("audience",[]))):
                    result.update(watch=cursor,stream=text)
            activity=self.activity
            if activity and activity[0]==pid:
                result["activity"]=activity[1]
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
                g.declare(pid,text)
                result=self._commit(db,g,pid,uid,action,queue_only=True)
            return dict(receipt=result,view=g.view(pid))

    def roll_check(self,token,uid,rev,ticket):
        """One transaction covers the ticket, roll, costs, facts and retry receipt."""
        with self.db(True) as db:
            pid=self.authenticate(db,token)
            g=self._game(db)
            action={"roll_check":ticket}
            result=self._known(db,pid,uid,action)
            if not result:
                require(type(rev) is int and isinstance(ticket,str),"检定请求格式错误")
                self._check_revision(g,rev,allow_speech=True)
                g.roll_check(pid,ticket)
                result=self._commit(db,g,pid,uid,action)
            return dict(receipt=result,view=g.view(pid))

    def dialogue(self,token,after=0,limit=100):
        from itertools import islice
        after=integer(after,0,2**40)
        with self.db() as db:
            pid=self.authenticate(db,token)
            rows=(json.loads(r[0]) for r in db.execute("SELECT data FROM journal WHERE n>? ORDER BY n",(after,)))
            return list(islice(transcript(rows,self._game(db).things,pid),limit))

    def act(self,token,uid,cmd,rev=None):
        """Local rules API for old host scripts. Never exposed by the player server."""
        with self.db(True) as db:
            pid=self.authenticate(db,token)
            g=self._game(db)
            result=self._known(db,pid,uid,cmd)
            if not result:
                if cmd.get("verb") not in ("chat","pin","roll","answer","cancel","vote"):
                    require(rev is None or g.s["rev"]==rev,"桌面已发生变化，请核对后重试")
                g.act(pid,cmd)
                if self.narrate and cmd["verb"]=="consult":
                    # The approval may come from a different process via MCP.
                    g.s["inbox"][-1]["narrate"]=True
                elif self.narrate and cmd["verb"] not in ("chat","pin","look","cancel"):
                    g.narrate_result(g.player(pid))
                result=self._commit(db,g,pid,uid,cmd)
            return dict(receipt=result,view=g.view(pid))

    @staticmethod
    def _check_revision(g,rev,allow_speech):
        require(rev is None or rev==g.s["rev"] or
                (allow_speech and g.s.get("world_rev",g.s["rev"])<=rev<g.s["rev"]),"桌面已变化，请重新读取")

    def resolve(self,qid,cmd,rev=None,uid=None,*,allow_speech=False):
        """Local DM tool. The client has no access to this interface."""
        uid=uid or secrets.token_hex(10)
        action=dict(resolve=qid,command=cmd)
        with self.db(True) as db:
            prior=self._known(db,"gm",uid,action)
            if prior:
                return prior
            g=self._game(db)
            self._check_revision(g,rev,allow_speech)
            if cmd.get("verb")=="sequence":
                g=self._steps(g,qid,cmd["steps"])
            else:
                g.ruling(qid,cmd)
            result=self._commit(db,g,"gm",uid,action)
            return dict(result,events=g.events)

    def _steps(self,g,qid,steps):
        """Save the completed prefix, stopping before the next real player decision."""
        from copy import deepcopy
        from .commands import rule_command
        require(isinstance(steps,list) and 1<=len(steps)<=12,"连续行动步数无效")
        original=next((q for q in g.s["inbox"] if q["id"]==qid),None)
        require(original and original["state"]=="open" and original["channel"]=="declare","行动已经处理")
        pid=original["actor"]
        facts=[]
        audience=original["audience"][:]
        executed=[]
        for raw in steps:
            trial=Game(deepcopy(g.s),self.dice)
            q=next(q for q in trial.s["inbox"] if q["id"]==qid)
            private=q.pop("dm_facts",[])
            q["channel"]="declare"
            q.pop("facts",None)
            q["room"]=trial.player(pid)["room"]
            try:
                cmd=rule_command(trial,q,raw)
                trial.ruling(qid,cmd)
                validate_world(trial.s)
            except (RuleError,KeyError,TypeError,IndexError,ValueError):
                if not executed:
                    raise
                prior=next(r for r in g.s["inbox"] if r["id"]==qid)
                prior["facts"].append("局面改变，后续一步无法执行，已停下。")
                break
            trial.events=g.events+trial.events
            g=trial
            executed.append(cmd)
            facts+=q["facts"]
            if private:
                q["dm_facts"]=private+q.get("dm_facts",[])
            audience=[i for i in audience if i in q["audience"]]
            q.update(facts=facts[:],audience=audience or [pid],command={"verb":"sequence","steps":executed[:]})
            p=g.player(pid)
            if (g.s["pending"] or g.active_fight(p) or p["hp"]<=0 or g.s["ended"] or
                    cmd["verb"] not in ("move","approach","equip","unequip","take","drop","shield") or
                    any("dice" in ev for ev in g.events)):
                break
        return g

    def dm_rolls(self,qid,ops,rev):
        """Durable evidence for the DM, without closing the ruling or changing the world."""
        with self.db(True) as db:
            g=self._game(db)
            self._check_revision(g,rev,True)
            q=next((v for v in g.s["inbox"] if v["id"]==qid),None)
            require(q and q["state"]=="open" and q["channel"]=="declare" and not q.get("handoff")
                    and q["room"]==g.player(q["actor"])["room"],"行动已处理或已移交")
            saved=q.setdefault("dm_rolls",{})
            pending={}
            for o in ops:
                require(o.get("op")=="roll" and "key" in o,"分步投骰请单独提交带 key 的 roll")
                key=string(o["key"],64)
                expr=string(o["expr"],20).lower().replace(" ","")
                mode=integer(o.get("mode",0),-1,1)
                parse_roll(expr,mode)
                to=o.get("to","gm")
                if to==q["actor"]:
                    to="self"
                require(to in ("gm","self","scene"),"分步投骰的受众可选 gm、self 或 scene")
                spec=dict(expr=expr,mode=mode,to=to)
                prior=saved.get(key) or pending.get(key)
                if prior:
                    require(all(prior[k]==v for k,v in spec.items()),"此骰已记录，沿用原骰面与受众")
                else:
                    pending[key]=dict(spec,label=string(o.get("label",key),120))
            for key,spec in pending.items():
                d=g.dice.roll(spec["expr"],spec["mode"])
                saved[key]=dict(spec,dice=d)
                to={"gm":"gm","self":q["actor"],"scene":q["audience"]}[spec["to"]]
                g.log(spec["label"]+" · "+notation(d),to,"roll",dice=d,internal=True)
            if pending:
                self._commit(db,g,"gm",secrets.token_hex(10),dict(dm_rolls=qid,keys=list(pending)),queue_only=True)
            return dict(rev=g.s["rev"],dm_rolls=saved,resolved=False,replayed=not pending)

    def adjudicate(self,qid,ops,rev,uid):
        """Commit a free ruling and its dice once, before narrating any results."""
        action=dict(adjudicate=qid,ops=ops)
        with self.db(True) as db:
            prior=self._known(db,"gm",uid,action)
            if prior:
                return prior
            g=self._game(db)
            self._check_revision(g,rev,True)
            g.ruling(qid,None,ops=ops)
            result=self._commit(db,g,"gm",uid,action)
            return dict(result,events=g.events)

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
            if "facts" not in q:
                q["retry_rev"]=q["handoff_rev"]
            for k in ("handoff","handoff_reason","handoff_rev"):
                q.pop(k,None)
            self._commit(db,g,pid,secrets.token_hex(10),dict(retry=q["id"]),queue_only=True)
            return g.view(pid)

    @staticmethod
    def apply_reply(g,reply,ops):
        g.reply(reply["id"],reply.get("text",""),ops,reply.get("to"),reply.get("approve",False))
        if reply.get("visuals"):
            require(all(row.get("op") in ("visual","design") for row in reply["visuals"]),
                    "已结算的行动只能补充装饰层")
            g.apply_ops(reply["visuals"])
        if reply.get("pages"):
            require(all(row.get("op")=="page" for row in reply["pages"]),"只允许补写笔记")
            g.apply_ops(reply["pages"])

    def direct(self,ops=None,*,reply=None,actor=None,rev=None,uid=None,allow_speech=False):
        uid=uid or secrets.token_hex(10)
        action=dict(reply=reply,ops=ops,actor=actor)
        with self.db(True) as db:
            prior=self._known(db,"gm",uid,action)
            if prior:
                return dict(prior,events=[json.loads(row[0]) for row in db.execute(
                    "SELECT data FROM journal WHERE rev=? ORDER BY n",(prior["rev"],))])
            g=self._game(db)
            self._check_revision(g,rev,allow_speech)
            if reply:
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
