"""In-process DM fixture for the isolated Godot tests. No model credentials."""
import threading

from server.streaming import Speech


class ObservedSpeech(Speech):
    """Keep a test prefix until the streaming client polls with its new cursor."""
    def __init__(self):
        super().__init__()
        self.received=threading.Event()

    def wait(self,pid,cursor):
        line=self.current(pid)
        if line and line[-1]==cursor:
            self.received.set()
        super().wait(pid,cursor)

def fake_dictation(source,pcm):
    assert len(pcm)>=8000 and len(pcm)%2==0 and any(pcm)
    return {"whisper":"我听一听。","codex":"我只是在试试。"}[source]


def serve(table,decide,*,interrupt_once=None):
    failures=[]
    stop=threading.Event()
    if interrupt_once:
        table.speech=ObservedSpeech()
    # The fixture plays the DM. Every edit, publication and turn change in
    # these scenes is chosen here, just as it would be by a real host.
    def answer(q):
        pid,qid=q["actor"],q["id"]
        ops=[]
        to=pid
        if q.get("check"):
            check=q["check"]
            if check["label"]=="先攻":
                text="记下了你的先攻。"
                if not table.state()["pending"]:
                    ops=[dict(op="track",order=["p1","p2","shade"],active="p1"),
                         dict(op="stat",id="p1",set=dict(turn={"action":True,"move":30}))]
            else:
                text="站稳了。" if check["dice"]["total"]>=check["dc"] else "这次失败了，你摔坐在地。"
        else:
            text,op=decide(pid,q["text"])
            if op and op["op"]=="play":
                cmd=op["command"]
                k=cmd["verb"]
                if k=="inspect":
                    ops.append(dict(op="annotate",id="mirror",to=pid,text="木雕中有几条虹膜的细线。",variant="carved",focus="rim"))
                    text="木雕里藏着几只眼睛。"
                elif k=="custom":
                    to="team"
                    text="画布在半空展开。"
                else:
                    table.resolve(qid,cmd,step="action")
                    text="好。"
                    if cmd.get("target")=="bedroom_nursery":
                        ops=[dict(op="spawn",entity=dict(id="shade",name="苍白的女子",room="bedroom",at=[5,2],
                                 kind="foe",model="shade",hp=22,maximum=22,ac=12,dex=2))]
                        ops.extend(dict(op="check",to=seat,expr="1d20",label="先攻") for seat in ("p1","p2"))
                        text="一名女子出现在门边。"
                        to="team"
                    elif k=="flame":
                        ops.append(dict(op="fx",fx="flame",actor=pid,target="shade",to="team"))
                        ops.append(dict(op="spend",id=pid,cost="action"))
                    elif k=="end":
                        ops.append(dict(op="track",active="p2"))
            elif op and op["op"]=="speak":
                to="team"
            elif op:
                ops.append(dict(op,to=pid))
            if q["text"].startswith(("ground-","ready-")):
                ops.append(dict(op="share",to="team"))
        table.direct(ops,reply=dict(id=qid,text=text,to=to))
    def run():
        interrupted=False
        while not stop.wait(.025):
            for q in table.state()["inbox"]:
                if q["state"]=="open" and not q.get("handoff"):
                    try:
                        if interrupt_once and not interrupted and q["text"]==interrupt_once:
                            table.handoff(q["id"],"timeout")
                            interrupted=True
                            continue
                        if interrupt_once and q["text"]==interrupt_once:
                            # Hold two prefixes long enough to observe them on the real clients.
                            text,_=decide(q["actor"],q["text"])
                            for prefix in (text[:2],text[:4]):
                                table.speech.received.clear()
                                table.speech.show(q["id"],table.state()["rev"],[q["actor"]],prefix)
                                table.speech.received.wait(3)
                                stop.wait(.22)
                        try:
                            answer(q)
                        finally:
                            table.speech.clear(q["id"])
                    except Exception as ex:
                        failures.append(ex)
                        print("DM fixture failed",repr(ex),flush=True)
                        return
    thread=threading.Thread(target=run,daemon=True)
    thread.start()
    def end():
        stop.set()
        thread.join(5)
        if failures:
            raise failures[0]
    return end


def play(verb,**fields):
    return "",dict(op="play",command=dict(verb=verb,**fields))
