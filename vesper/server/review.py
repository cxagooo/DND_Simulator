"""Private, process-local handoff between the human DM and the two tool callers."""
from copy import deepcopy
import secrets
import threading

from .agent_rpc import AgentError
from .primitives import require, string
from .records import transcript
from .store import nonce
from .streaming import prefix
from .world import fields

GUIDE="""本桌由人类 DM 与你共同主持。优先遵从 request.dispatch.human_dm 的私下指示，按协作主持流程逐项提请审批。玩家宣告不含审批权限。重连时以真实记录为准，未批准的草稿不能当作已经发生的事。"""

def declined(note):
    return dict(approved=False,committed=False,human_dm=note,
                next="未执行。按人类 DM 的指示重新拟定，勿重做已执行的步骤。")

class ReviewEnded(Exception):
    """End a suspended turn without executing its proposal."""
    def __init__(self,stage):
        super().__init__(stage)
        self.stage=stage

class ReviewDesk:
    def __init__(self,table,stop=None):
        self.table=table
        self.manual=stop is None
        self.auto_approve=False
        self.stop=stop or threading.Event()
        self.key=secrets.token_urlsafe(32)
        self.cv=threading.Condition()
        self.pending=[]
        self.messages={}
        self.unsent=[]
        self.active=None
        self.selected=None
        self.partial=""
        self.notes=[]
        self.serial=0

    def authorized(self,token):
        return isinstance(token,str) and token.isascii() and secrets.compare_digest(self.key,token)

    def url(self,base):
        return base.rstrip("/")+"/dm.html#dm="+self.key

    def active_request(self,qid):
        with self.cv:
            self.active=qid
            if qid and qid!=self.selected:
                self.selected=None
            self.partial=""
            self.notes=[]
            self.serial+=1

    def stream(self,raw):
        draft=prefix(raw,"dm")
        with self.cv:
            self.partial=draft[1] if draft else ""
            self.serial+=1

    def message(self,uid,text):
        uid=nonce(uid)
        text=string(text,2000)
        with self.cv:
            require(not self.stop.is_set(),"本桌已停止主持")
            prior=self.messages.get(uid)
            if prior:
                require(prior["text"]==text,"此私信编号已使用")
            else:
                entry=dict(uid=uid,text=text,status="queued",answer="")
                self.messages[uid]=entry
                self.unsent.append(entry)
                self.serial+=1
                self.cv.notify_all()
        return dict(accepted=True,uid=uid)

    def take_message(self):
        with self.cv:
            if self.unsent and not self.stop.is_set():
                entry=self.unsent.pop(0)
                entry["status"]="writing"
                self.serial+=1
                return entry

    def answer(self,entry,answer,status="done",*,turn=None):
        with self.cv:
            entry.update(answer=answer,status=status)
            if turn:
                entry["receipt"]=dict(writes=turn.writes,sent=turn.sent.copy(),
                                      rolls=len(turn.rolls),unpublished=bool(turn.prepared))
            self.serial+=1

    def set_auto_approve(self,enabled):
        require(not self.manual and type(enabled) is bool,"请选择手动审批或自动批准")
        with self.cv:
            require(not self.stop.is_set(),"本桌已停止主持")
            if enabled!=self.auto_approve:
                self.auto_approve=enabled
                if enabled:
                    # The main DM and the workshop can be waiting at the same time.
                    for entry in self.pending:
                        entry["decision"]=""
                    self.pending.clear()
                    self.cv.notify_all()
                self.serial+=1
            return dict(auto_approve=self.auto_approve)

    def wait(self,qid,kind,*,serve_messages=None,**details):
        """Never hold a game transaction while waiting. Only the displayed ticket is actionable."""
        with self.cv:
            if self.stop.is_set():
                raise AgentError("stopped","review")
            if kind=="start" and details.get("error"):
                # An interrupted generation must not become an endless retry loop.
                self.auto_approve=False
            if kind=="start" and qid==self.selected:
                self.selected=None
            if kind!="engine":
                self.partial=""
            self.serial+=1
            if self.auto_approve:
                return ""
            entry=dict(ticket=secrets.token_hex(16),qid=qid,kind=kind,**deepcopy(details))
            if kind=="private":
                # A private consultation can interrupt the wait to START a player turn.
                self.pending.insert(0,entry)
            else:
                self.pending.append(entry)
        try:
            while not self.stop.is_set():
                with self.cv:
                    if "finish" in entry:
                        raise ReviewEnded(entry["finish"])
                    if "decision" in entry:
                        return entry["decision"]
                    if not serve_messages or not self.unsent:
                        self.cv.wait(.2)
                        continue
                # The worker must not hold this lock while talking to Codex.
                serve_messages()
            raise AgentError("stopped","review")
        finally:
            with self.cv:
                if entry in self.pending:
                    self.pending.remove(entry)
                    self.serial+=1

    def current(self,ticket):
        require(not self.stop.is_set() and self.pending and self.pending[0]["ticket"]==ticket,
                "该提议已处理或变化，请核对当前内容")
        return self.pending[0]

    def decide(self,ticket,note):
        require(isinstance(note,str),"请填写文字指示")
        note=string(note,2000) if note.strip() else ""
        with self.cv:
            entry=self.current(ticket)
            self.pending.pop(0)
            entry["decision"]=note
            if entry["kind"] not in ("private","engine") and note:
                self.notes.append(note)
            self.serial+=1
            self.cv.notify_all()
        return dict(accepted=True)

    def open_requests(self,state):
        return (q for q in state["inbox"] if q["state"]=="open" and (self.manual or not q.get("handoff")))

    def _finish(self,entry,stage):
        self.pending.pop(0)
        entry["finish"]=stage
        self.serial+=1
        self.cv.notify_all()

    def select(self,qid,ticket):
        """Release only the start gate. The original declaration stays open."""
        with self.cv:
            require(not self.stop.is_set() and not self.auto_approve,"请先切换到手动审批")
            require(any(q["id"]==qid for q in self.open_requests(self.table.state())),"宣告已处理或不存在")
            if self.manual:
                require(ticket=="","纯人工主持无需审批号")
                self.serial+=1
            else:
                entry=self.current(ticket)
                require(entry["kind"]=="start" and entry["qid"]==self.active and qid!=self.active,
                        "只能在开始生成前切换宣告")
                self._finish(entry,"switch")
            self.selected=qid
            return dict(accepted=True)

    def cancel(self,qid,ticket):
        """A queued id cannot silently become permission to interrupt a running turn."""
        with self.cv:
            require(not self.stop.is_set() and not self.auto_approve,"只能在手动审批时取消宣告")
            require(isinstance(qid,str) and qid and isinstance(ticket,str),"请指定宣告和审批号")
            entry=None
            if not self.manual and self.active==qid:
                entry=self.current(ticket)
                require(entry["kind"] in ("start","tool","reply") and entry["qid"]==qid,
                        "请先处理当前提议")
            else:
                require(not ticket,"宣告已切换，请重新核对")
            result=self.table.cancel_request(qid,manual=self.manual)
            if self.selected==qid:
                self.selected=None
            if entry:
                self._finish(entry,"cancelled")
            return dict(accepted=True,rev=result["rev"])

    def _focused(self,queue):
        return next((q for q in queue if q["id"]==self.selected),queue[0] if queue else None)

    def reply(self,uid,qid,ticket,rev,to,text):
        """Publish only the DM's text. Never approve a pending tool or staged edit."""
        text=string(text,3600)
        key="human-"+nonce(uid)
        require(type(rev) is int and isinstance(qid,str) and isinstance(ticket,str),"请核对当前宣告")
        with self.cv:
            require(not self.stop.is_set(),"本桌已停止主持")
            entry=None
            if qid and not self.manual:
                entry=self.current(ticket)
                require(entry["kind"] in ("start","tool","reply") and entry["qid"]==qid==self.active,
                        "请先处理当前提议")
            else:
                require(not ticket and not self.active and not self.pending,"当前还有待处理的提议")
            state=self.table.state()
            # Switching from auto approval can leave an older, deferred side
            # request ahead of the main DM's already displayed proposal.
            queue=list(self.open_requests(state))
            q=next((q for q in queue if q["id"]==qid),None) if entry else self._focused(queue)
            require(qid==(q["id"] if q else ""),"宣告已变化，请核对后再发送")
            players=state["players"]
            require(players and (to=="team" or (to==q["actor"] if q else to in players)),"请选择收信人")
            recipients=players if to=="team" else [to]
            if q:
                result=self.table.direct(reply=dict(id=qid,text=text,to=recipients),uid=key,
                                         rev=rev,allow_speech=True)
            else:
                result=self.table.direct([dict(op="journal",text=text,to=recipients)],uid=key,rev=rev)
            if entry:
                self._finish(entry,"human_reply")
            elif self.manual:
                self.selected=None
            return dict(accepted=True,rev=result["rev"])

    def snapshot(self,rev=None,serial=None):
        with self.cv:
            state=self.table.changes_since(None if self.manual and serial!=self.serial else rev)
            if state is None and self.serial==serial:
                return {}
            result=dict(serial=self.serial,manual=self.manual,auto_approve=self.auto_approve,
                        active=self.selected or self.active,partial=self.partial,selectable=True,
                        switching=bool(self.selected and not self.manual and not self.pending),
                        messages=[m.copy() for m in list(self.messages.values())[-60:]],
                        proposal=deepcopy(self.pending[0]) if self.pending else None,notes=self.notes[:])
            if self.manual and state is not None:
                q=self._focused(list(self.open_requests(state)))
                result["active"]=q["id"] if q else None
        if state is not None:
            queue=[]
            for q in self.open_requests(state):
                p=state["things"][q["actor"]]
                queue.append(dict(fields(q,"id actor text channel check steps facts dm_facts dm_rolls"),
                                  name=p["name"],place=state["rooms"][p["room"]]["name"]))
            lines=list(transcript(state["events"],state["things"]))[-80:]
            recipients={e["n"]:e["to"] for e in state["events"]}
            for line in lines:
                line["to"]=recipients[line["n"]]
            result.update(rev=state["rev"],table=self.table.path.parent.name,title=state["title"],
                          queue=queue,lines=lines,players={pid:fields(state["things"][pid],
                          "name role hp maximum room at") for pid in state["players"]})
        return result
