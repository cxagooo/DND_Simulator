"""Admission for overlapping declarations and optimistic, per-step world checks."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import dataclass, field
import sqlite3
import threading

from .agent_rpc import AgentError
from .game import Game
from .store import Table


class Conflict(Exception):
    """The calculation refers to an older version of something it actually uses."""


class Defer(Exception):
    """Hand a speculative job back to the main DM without approving another tool."""


@dataclass
class Job:
    request: dict
    side: bool = False
    decision: dict = field(default_factory=dict)
    retry: int = 0
    overlap: threading.Event = field(default_factory=threading.Event)
    future: object = None

    @property
    def qid(self):
        return self.request["id"]


# These fields have dedicated ordering/receipt semantics, never patch them as
# ordinary world data. Notebook chapters and individual pieces are independent.
INTERNAL = {"events","seq","rev","world_rev","inbox"}
MAPS = {"things","memory","rooms","flags","pending","zones","designs"}
MISSING = object()


def entries(state):
    for name, value in state.items():
        if name in INTERNAL:
            continue
        if name == "pages":
            for owner, pages in value.items():
                for key, text in pages.items():
                    yield (name, owner, key), text
        elif name in MAPS:
            for key, item in value.items():
                yield (name, key), item
        else:
            yield (name,), value


def changed(before, after):
    return {key for key in before.keys() | after.keys()
            if before.get(key, MISSING) != after.get(key, MISSING)}


class TaskTable(Table):
    """One task's handle on the same SQLite table. Never hold a lock over inference.

    Validate both the declared dependencies and actual writes under BEGIN
    IMMEDIATE. Keep the original versions of untouched rows across tool calls.
    """
    def __init__(self, table, state, job):
        super().__init__(table.path, table.dice)
        self.speech = table.speech
        self.job = job
        self.base = dict(entries(state))
        self.request = next(q for q in state["inbox"] if q["id"]==job.qid)
        self.actor = job.request["actor"]
        self.watch = {self.actor}
        self.rooms = {state["things"][self.actor]["room"]}
        self.scenes = set()
        self.notes = set()
        self.keys = set()
        self.all_world = False
        self.before = None
        self.observe(job.decision)
        for key, obj in state["things"].items():
            if obj["name"] in job.request["text"] or key in job.request["text"].split():
                self.watch.add(key)

    def observe(self, data):
        if isinstance(data, list):
            for item in data:
                self.observe(item)
        elif isinstance(data, dict):
            for key, value in data.items():
                if key in ("id","target","player","by","owner","inside","parent","actor","door"):
                    if isinstance(value,str):
                        self.watch.add(value)
                if key in ("ids","subjects") and isinstance(value,list):
                    self.watch.update(item for item in value if isinstance(item,str))
                if key=="room" and isinstance(value,str):
                    self.rooms.add(value)
                if isinstance(value,(dict,list)):
                    self.observe(value)
            if data.get("source")=="notes":
                self.notes.add(data.get("player","gm"))
            if data.get("source")=="roster":
                self.watch.update(self.base.get(("meta",),{}).get("roster",[]))
            if data.get("op")=="flag":
                self.keys.add(("flags",data.get("key")))
            if data.get("op")=="page" or {"id","key","text"}<=data.keys():
                self.keys.add(("pages",data.get("id"),data.get("key")))

    def check(self, state):
        q = next((q for q in state["inbox"] if q["id"]==self.job.qid),None)
        if not q or q["state"]!="open" or q.get("handoff"):
            raise AgentError("stopped","closed")
        if self.request!=q:
            raise Conflict("request")
        live = dict(entries(state))
        for path in changed(self.base, live):
            kind, key = path[0], path[-1]
            if path in self.keys or self.all_world or kind in ("players","ended","vote","fights","physical","clock","zones"):
                raise Conflict(kind)
            if kind=="rooms" and key in self.rooms:
                raise Conflict("room")
            if kind=="pages" and path[1] in self.notes | {self.actor}:
                raise Conflict("notes")
            if kind in ("things","memory","pending") and key in self.watch:
                raise Conflict(kind)
            if kind=="things":
                for item in (live.get(path,{}), self.base.get(path,{})):
                    if item.get("room") in self.scenes:
                        raise Conflict("scene")
                    if any(item.get(k) in self.watch for k in ("owner","inside","parent")):
                        raise Conflict("contents")
                    if item.get("room") in self.rooms and (item.get("kind")=="door" or item.get("opaque")):
                        raise Conflict("sight")
        return live

    def _check_revision(self, g, rev, allow_speech):
        self.before = deepcopy(self.check(g.s))

    def _commit(self, db, g, pid, uid, action, *, queue_only=False):
        if self.before is None:
            raise RuntimeError("missing task revision check")
        after = dict(entries(g.s))
        writes = changed(self.before, after)
        if writes & changed(self.base, self.before):
            raise Conflict("write")
        result = super()._commit(db,g,pid,uid,action,queue_only=queue_only)
        self.request = next((q for q in g.s["inbox"] if q["id"]==self.job.qid),None)
        for key in writes:
            if key in after:
                self.base[key] = deepcopy(after[key])
            else:
                self.base.pop(key,None)
        self.before = None
        return result


class TaskPool:
    """Only the scheduler changes membership. The inbox is the durable queue."""
    LIMIT = 10

    def __init__(self, worker):
        self.worker = worker
        self.active = {}
        self.waiting = {}
        self.checking = {}
        self.retries = {}
        self.wake = threading.Event()
        self.paused = False

    def submit(self, fn, *args):
        future = self.executor.submit(fn, *args)
        future.add_done_callback(lambda _: self.wake.set())
        return future

    def execute(self, job, guarded):
        host = self.worker
        runner = host.parallel_host() if job.side else host
        try:
            runner.process(job.request, job if guarded else None)
        finally:
            if job.side:
                runner.close()

    def collect(self):
        for qid, job in list(self.active.items()):
            if not job.future.done():
                continue
            del self.active[qid]
            try:
                job.future.result()
            except Conflict as exc:
                # A new attempt always uses the latest request (including all
                # accepted steps and dice). Drain before trying it exclusively.
                self.retries[qid] = (job.retry+1, str(exc))
            except Defer:
                self.waiting[qid] = set(self.active)
            except sqlite3.OperationalError:
                self.waiting[qid] = set(self.active)
            except Exception as exc:
                print("主持任务异常",qid,type(exc).__name__,flush=True)
                self.worker.table.handoff(qid,"internal")
        if not self.active:
            self.paused = False

    def assess(self, state, q, others):
        try:
            return self.worker.dispatcher.assess(Game(state),q,others)
        except Exception as exc:
            # Invalid or missing advice cannot grant concurrent execution.
            return dict(wait_for=[o["id"] for o in others], reason=type(exc).__name__)

    def start(self, request, guarded, decision=None):
        side = any(not job.side for job in self.active.values())
        job = Job(request, side, decision or {})
        job.retry, reason = self.retries.pop(job.qid,(0,""))
        if job.retry:
            job.decision = dict(route="dm",retry=job.retry,conflict=reason,
                                reason="原方案冲突。按最新请求重新裁定，沿用已提交的步骤和骰面。")
        if self.active:
            for running in self.active.values():
                running.overlap.set()
                self.worker.table.speech.clear(running.qid)
            job.overlap.set()
        self.waiting.pop(job.qid,None)
        self.active[job.qid] = job
        job.future = self.submit(self.execute,job,guarded)
        if not guarded or job.retry:
            self.paused = True

    def tick(self, state):
        w = self.worker
        queue = {q["id"]:q for q in state["inbox"] if q["state"]=="open" and not q.get("handoff")}
        for items in (self.waiting,self.retries,self.checking):
            for qid in items.keys()-queue.keys():
                items.pop(qid)
        auto = not w.review or w.review.auto_approve
        serial = bool(state["fights"]) or not auto
        if serial or self.paused or self.retries:
            # Combat and manual review keep their existing single active DM.
            self.checking.clear()
            self.waiting.clear()
            if queue and not self.active:
                qid = next(iter(self.retries),next(iter(queue)))
                selected = w.review.selected if not auto else None
                if selected in queue:
                    qid = selected
                self.start(queue[qid],not serial)
            return
        earlier = []
        for qid,q in queue.items():
            if w.stop.is_set() or len(self.active)>=self.LIMIT:
                break
            if qid not in self.active:
                self.admit(state,q,earlier)
            earlier.append(q)

    def admit(self,state,q,earlier):
        qid = q["id"]
        blockers = self.waiting.get(qid)
        if blockers is not None:
            blockers.intersection_update(o["id"] for o in earlier)
            if blockers:
                return
            self.start(q,True)
            return
        # A later job can already be running when an earlier deferred one
        # resumes. Its admission included that deferred job in the comparison.
        check = self.checking.get(qid)
        if not earlier and not check:
            self.start(q,True)
            return
        if check is None:
            if len(self.checking)+len(self.active) < self.LIMIT:
                self.checking[qid] = self.submit(self.assess,state,q,earlier.copy())
            return
        if not check.done():
            return
        del self.checking[qid]
        answer = check.result()
        blockers = set(answer["wait_for"]).intersection(o["id"] for o in earlier)
        if blockers:
            self.waiting[qid] = blockers
        elif "route" in answer:
            self.start(q,True,answer)
        else:
            self.start(q,True)

    def run(self):
        w = self.worker
        with ThreadPoolExecutor(max_workers=self.LIMIT,thread_name_prefix="vesper-task") as self.executor:
            state = None
            while not w.stop.is_set():
                self.wake.wait(.12)
                self.wake.clear()
                if w.stop.is_set():
                    break
                try:
                    self.collect()
                    if w.review and not self.active:
                        w.chat()
                    updated = w.table.changes_since(state["rev"] if state else None)
                    if updated is not None:
                        state = updated
                    self.tick(state)
                    w.table.tasks = {**{q["actor"]:"routing" for q in state["inbox"] if q["id"] in self.checking},
                                     **{job.request["actor"]:"thinking" for job in self.active.values()}}
                    w.agents.pool = dict(running=list(self.active),checking=list(self.checking),
                                         waiting={k:sorted(v) for k,v in self.waiting.items()})
                except sqlite3.OperationalError:
                    self.wake.wait(.15)
        w.table.tasks = {}
        w.agents.pool = dict(running=[],checking=[],waiting={})
