"""Private app-server traffic for the local table owner. Never part of a player view."""
from contextlib import contextmanager,closing
import json
import sqlite3
import threading
import time
import zlib

from .primitives import require,integer
from .store import dumps

EFFORTS=("low","medium","high","xhigh")
DEFAULTS=dict(route="low",dm="high",roleplay="medium",engine="high",dictation="low")

class AgentDesk:
    def __init__(self,table,effort=None):
        self.path=table.path.with_suffix(".agents.sqlite")
        self.lock=threading.RLock()
        self.audio={}  # Audio and unsent transcripts must never hit disk.
        self.live={}
        self.pool=dict(running=[],checking=[],waiting={})
        self.levels=dict(DEFAULTS)
        self.last_run=0
        if self.path.exists():
            with self.db() as db:
                self.last_run=db.execute("SELECT coalesce(max(id),0) FROM calls").fetchone()[0]
                self.levels.update((r,e) for r,e in db.execute("SELECT role,level FROM settings")
                                   if r in DEFAULTS and e in EFFORTS)
        if effort:
            self.levels["dm"]=effort

    @contextmanager
    def db(self):
        with self.lock:
            require(not self.path.is_symlink(),"调用记录不支持符号链接")
            if not self.path.exists():
                self.path.touch(mode=0o600,exist_ok=False)
            with closing(sqlite3.connect(self.path)) as db, db:
                db.row_factory=sqlite3.Row
                db.executescript("""
                    CREATE TABLE IF NOT EXISTS settings(role TEXT PRIMARY KEY,level TEXT);
                    CREATE TABLE IF NOT EXISTS declarations(request TEXT PRIMARY KEY,label TEXT);
                    CREATE TABLE IF NOT EXISTS calls(id INTEGER PRIMARY KEY,role TEXT,request TEXT,
                        effort TEXT,model TEXT,started INTEGER,elapsed INTEGER,status TEXT,thread TEXT);
                    CREATE INDEX IF NOT EXISTS threads ON calls(thread,id);
                    CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY,call INTEGER,payload BLOB);
                    CREATE INDEX IF NOT EXISTS messages_by_call ON messages(call,id);
                """)
                yield db

    def set(self,role,level):
        require(role in DEFAULTS and level in EFFORTS,"请选择 Agent 和推理等级")
        with self.db() as db:
            db.execute("INSERT OR REPLACE INTO settings VALUES(?,?)",(role,level))
            self.levels[role]=level

    def summary(self,row):
        item=dict(row)
        if item["id"]<=self.last_run and item["status"]=="running":
            item.update(status="error",elapsed=0)
        return item

    def overview(self,before=None):
        with self.db() as db:
            rows=db.execute("SELECT calls.*,label FROM calls LEFT JOIN declarations USING(request) "
                            "WHERE id<? AND (role!='dictation' OR id>?) ORDER BY id DESC LIMIT 21",
                            (integer(before,1,2**53) if before is not None else 2**60,self.last_run)).fetchall()
            return dict(levels=self.levels.copy(),pool=self.pool,calls=[self.summary(r) for r in rows[:20]],more=len(rows)>20,
                        live={str(k):v.copy() for k,v in self.live.items()})

    def detail(self,key):
        key=integer(key,1,2**53)
        with self.db() as db:
            row=db.execute("SELECT * FROM calls WHERE id=?",(key,)).fetchone()
            require(row,"找不到这次调用")
            prior=db.execute("SELECT max(id) FROM calls WHERE thread=? AND id<?",(row["thread"],key)).fetchone()[0]
            if row["role"]=="dictation":
                payloads=self.audio.get(key)
                require(payloads is not None,"这次听写的原文已随桌主进程关闭而清除。")
                payloads=payloads.copy()
            else:
                payloads=[r[0] for r in db.execute("SELECT payload FROM messages WHERE call=? ORDER BY id",(key,))]
        events=[json.loads(zlib.decompress(msg)) for msg in payloads]
        return dict(call=self.summary(row),previous=prior,events=events)

    @contextmanager
    def call(self,client,role,request,effort=None,*,label=""):
        level=effort or self.levels[role]
        client.effort=level
        start=time.monotonic()
        with self.db() as db:
            key=db.execute("INSERT INTO calls(role,request,effort,model,started,status) VALUES(?,?,?,?,?,?)",
                (role,request,level,getattr(client,"model",None),int(time.time()*1000),"running")).lastrowid
            if label:
                db.execute("INSERT OR IGNORE INTO declarations VALUES(?,?)",(request,label[:96]))
            if role=="dictation":
                self.audio[key]=[]
            self.live[key]=dict(count=0,text="")
        def record(kind,data):
            if kind=="item/agentMessage/delta":
                # Keep a single provisional message in RAM. Persist its actual completed item once.
                with self.lock:
                    live=self.live[key]
                    if live.get("item")!=data["itemId"]:
                        live.update(item=data["itemId"],text="")
                    live["text"]+=data["delta"]
                return
            payload=zlib.compress(dumps(dict(kind=kind,data=data)).encode(),3)
            with self.db() as db:
                self.live[key]["count"]+=1
                if kind=="agentMessage":
                    self.live[key]["text"]=""
                if role=="dictation":
                    self.audio[key].append(payload)
                else:
                    db.execute("INSERT INTO messages(call,payload) VALUES(?,?)",(key,payload))
                if kind=="session":
                    db.execute("UPDATE calls SET model=?,thread=? WHERE id=?",(data["model"],data["threadId"],key))
        client.audit=record
        status="done"
        try:
            yield record
        except BaseException as exc:
            status="error"
            partial=self.live[key]
            if partial["text"]:
                record("incomplete",dict(itemId=partial["item"],text=partial["text"]))
            record("error",dict(reason=getattr(exc,"reason",type(exc).__name__),stage=getattr(exc,"stage","")))
            raise
        finally:
            client.audit=None
            with self.db() as db:
                self.live.pop(key,None)
                db.execute("UPDATE calls SET elapsed=?,status=? WHERE id=?",
                           (round(1000*(time.monotonic()-start)),status,key))
