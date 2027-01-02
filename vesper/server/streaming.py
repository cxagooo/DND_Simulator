"""Transient, audience-scoped speech. Only finalized replies enter the journal."""
import json
import re
import secrets
import threading

from .audience import SCOPE

ANSWER=dict(type="object",properties=dict(audience=dict(type="string",pattern="^"+SCOPE+"$"),
                                          text=dict(type="string")),
            required=["audience","text"],additionalProperties=False)
# Only a known, ordered envelope qualifies. Never search arbitrary JSON for a text field.
DM=re.compile(r'^\s*\{\s*"audience"\s*:\s*"('+SCOPE+r')"\s*,\s*"text"\s*:\s*"')
NPC=re.compile(r'^\s*\{\s*"route"\s*:\s*"(reply)"\s*,\s*"text"\s*:\s*"')
PRIVATE=re.compile(r'^\s*\{\s*"(text)"\s*:\s*"')
BODY=re.compile(r'(?:[^"\\\x00-\x1f]|\\(?:["\\/bfnrt]|u[0-9a-fA-F]{4}))*')

def prefix(raw,role):
    header={"roleplay":NPC,"private":PRIVATE}.get(role,DM).match(raw)
    if not header or len(raw)>48000:
        return None
    body=BODY.match(raw,header.end()).group()
    # An escape or a surrogate pair may span multiple deltas.
    text=json.loads('"'+body+'"').rstrip("\r").lstrip()
    if text and 0xd800<=ord(text[-1])<=0xdbff:
        text=text[:-1]
    if not text or len(text)>(2000 if role=="roleplay" else 3600) or re.search(r'[\ud800-\udfff]',text):
        return None
    return header[1],text

class Speech:
    def __init__(self):
        self.condition=threading.Condition()
        self.line=None

    def show(self,qid,rev,audience,text):
        with self.condition:
            self.line=(qid,rev,tuple(audience),text,secrets.token_hex(6))
            self.condition.notify_all()

    def clear(self,qid):
        with self.condition:
            if self.line and self.line[0]==qid:
                self.line=None
                self.condition.notify_all()

    def current(self,pid):
        line=self.line
        return line if line and pid in line[2] else None

    def wait(self,pid,cursor):
        # Short long-poll. Never hold a SQLite read transaction while waiting.
        def changed():
            line=self.current(pid)
            return cursor!=(line[-1] if line else "")
        with self.condition:
            self.condition.wait_for(changed,timeout=.38)

    def consumer(self,turn,role):
        audience=None
        reach=None
        previous=""
        def receive(raw):
            nonlocal audience,reach,previous
            if turn.done or turn.worker.stop.is_set() or turn.parallel:
                return
            parsed=prefix(raw,role)
            if not parsed:
                if previous:
                    self.clear(turn.qid)
                    audience=reach=None
                    previous=""
                return
            scope,text=parsed
            if reach!=scope:
                g,q=turn.read_current()
                reach=scope
                audience=turn.audience(g,q,scope)
                if role=="dm":
                    turn.table.activity=(turn.actor,"narrating")
            if previous!=text:
                # Admission may have withdrawn this draft during read_current.
                with self.condition:
                    if turn.parallel:
                        return
                    self.show(turn.qid,turn.rev,audience,text)
                previous=text
        return receive
