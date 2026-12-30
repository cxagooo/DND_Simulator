"""In-process DM fixture for the isolated Godot tests. No model credentials."""
import threading
from server.bridge import dispatch
from server.store import dumps

def fake_dictation(source,pcm):
    assert len(pcm)>=8000 and len(pcm)%2==0 and any(pcm)
    return {"whisper":"我听一听。","codex":"我只是在试试。"}[source]


def serve(table,decide,*,interrupt_once=None):
    failures=[]
    stop=threading.Event()
    def answer(data):
        q=data["request"]
        if q["channel"]=="outcome":
            assert "error" not in q,q
            return dict(reply=" ".join(q["facts"]) or "你留在原地。",ops_json="[]")
        assert q["channel"]=="declare",q
        text,op=decide(q["actor"],q["text"])
        return dict(reply=text,ops_json=dumps([op] if op else []))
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
                                table.speech.show(q["id"],table.state()["rev"],[q["actor"]],prefix)
                                stop.wait(.55)
                        try:
                            dispatch(table,q["id"],answer)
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
