"""Optional integration check: real Codex app-server, disposable home, local deterministic Responses endpoint."""
import json
import os
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import sys
from tempfile import TemporaryDirectory
from threading import Thread
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server.agent_rpc import Codex,MissingThread,spec
from server.agent import AgentWorker
from server.store import Table,ROOT,DEFAULT
from server.world import load_module


class Responses(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_POST(self):
        raw=self.rfile.read(int(self.headers["Content-Length"]))
        if self.headers.get("Content-Encoding")=="zstd":
            try:
                from compression import zstd
            except ImportError:
                import zstandard as zstd
            raw=zstd.decompress(raw)
        data=json.loads(raw)
        if "vesper-route" in str(data["input"]) and not data.get("tools"):
            self.server.routes=getattr(self.server,"routes",[])+[data]
            count=1000+len(self.server.routes)
            item=done(count)
            item["content"][0]["text"]=json.dumps(dict(route="dm",at=[],target="",reason="主持处理"))
        else:
            self.server.posts.append(data)
            count=len(self.server.posts)
            item=self.server.answer(count,data)
        rid=f"resp_{count}"
        def event(kind,**fields):
            return "event: "+kind+"\ndata: "+json.dumps(dict(type=kind,**fields))+"\n\n"
        out=event("response.created",response=dict(id=rid,status="in_progress"))
        out+=event("response.output_item.added",output_index=0,item=item)
        out+=event("response.output_item.done",output_index=0,item=item)
        out+=event("response.completed",response=dict(id=rid,status="completed",output=[item],
                   usage=dict(input_tokens=100,output_tokens=20,total_tokens=120)))
        raw=out.encode()
        self.send_response(200)
        self.send_header("Content-Type","text/event-stream")
        self.send_header("Content-Length",str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def call(n,tool,**arguments):
    return dict(type="function_call",name=tool,id=f"fc_{n}",call_id=f"call_{n}",arguments=json.dumps(arguments))

def done(n):
    return dict(type="message",role="assistant",id=f"msg_{n}",content=[dict(type="output_text",text="done")])

def home(folder,server):
    (folder/"config.toml").write_text(f"""
model = "gpt-5.4"
model_provider = "local_fixture"
[model_providers.local_fixture]
name = "Local Vesper test"
base_url = "http://127.0.0.1:{server.server_port}/v1"
wire_api = "responses"
requires_openai_auth = false
supports_websockets = false
""")
    return {key:value for key,value in os.environ.items() if key in ("LANG","PATH","SYSTEMROOT","TMPDIR")}|dict(
        CODEX_HOME=str(folder),HOME=str(folder),NO_PROXY="127.0.0.1,localhost")

def main():
    with TemporaryDirectory() as td,ThreadingHTTPServer(("127.0.0.1",0),Responses) as server:
        env=home(Path(td),server)
        # A host may have unrelated integrations configured. They do not belong at a game table.
        with (Path(td)/"config.toml").open("a",encoding="utf-8") as config:
            config.write(f"""
[mcp_servers.unrelated]
command = {json.dumps(sys.executable)}
args = [{json.dumps(str(Path(__file__).resolve()))}, "--unused-fixture", {json.dumps(str(Path(td)/'fixture-started'))}]
""")
        server.posts=[]
        server.answer=lambda n,d:call(n,"vesper_test",text=str(n)) if n in (1,3) else done(n)
        Thread(target=server.serve_forever,daemon=True).start()
        calls=[]
        def check(name,args):
            calls.append((name,args))
            return {"receipt":"receipt-kept"}
        tools=[spec("vesper_test","Test",{"text":{"type":"string"}},["text"])]
        tid=None
        for text in ("hearth-147","later"):
            client=Codex(env=env)
            try:
                tid=client.open("private-instructions",tools,tid)
                client.turn(text,check,timeout=30)
            finally:
                client.close()
        with TemporaryDirectory() as fresh:
            client=Codex(env=home(Path(fresh),server))
            try:
                client.open("private-instructions",tools,tid)
                raise AssertionError("a fresh Codex home must not recover the original thread")
            except MissingThread:
                pass
            finally:
                client.close()
        server.shutdown()
        assert len(server.posts)==4 and [k for k,_ in calls]==["vesper_test"]*2,(len(server.posts),calls)
        for post in (server.posts[0],server.posts[2]):
            assert "vesper_test" in str(post["tools"]),str(post["tools"])[:180]
            assert "hearth-147" in str(post["input"])
            assert "private-instructions" in str(post)
        assert "receipt-kept" in str(server.posts[1]["input"])
        assert "receipt-kept" in str(server.posts[2]["input"])
        assert not (Path(td)/"fixture-started").exists(),"unrelated MCP process was launched"
        for post in server.posts:
            names={tool.get("name",tool["type"]) for tool in post["tools"]}
            assert names<={"message_user","vesper_test"},names
        print("WIRE PASS · Codex start, callback, receipt, stop, resume, memory, lost thread detection, unrelated MCP disabled")
        print("Available tools",[t.get("name",t.get("type")) for t in server.posts[0]["tools"]][:24])

def campaign():
    with TemporaryDirectory() as td,ThreadingHTTPServer(("127.0.0.1",0),Responses) as server:
        env=home(Path(td),server)
        t=Table(Path(td)/"table"/"table.sqlite")
        t.create(load_module(DEFAULT,"gallery"))
        tk=t.invite()
        t.join(tk)
        t.direct([dict(op="play",actor="p1",command=dict(verb="approach",target="suit0"))])
        tracks=json.loads((ROOT/"examples/wolf.json").read_text())[0]["tracks"]
        server.posts=[]
        def respond(n,data):
            if n==1:
                return call(n,"vesper_read",source="character",player="p1")
            if n==2:
                return call(n,"vesper_engine",target="p1",brief="银灰狼盔，搭配轻摆的红披风。",key="wolf_wire_test")
            if n==6:
                return call(n,"engine_validate",tracks=tracks)
            if n==7:
                return call(n,"engine_deliver",tracks=tracks,description="狼首盔和带金边的披风")
            if n==3:
                return call(n,"vesper_adjudicate",ops=[dict(op="fit",id="suit0",to="p1",design="wolf_wire_test",seconds=600,ac=20)])
            if n==4:
                return call(n,"vesper_reply",text="你扣好了甲带。",pages=[dict(id="p1",key="来历",text="甲来自画廊。"),
                              dict(id="gm",key="约定",text="黄昏前归还。")])
            if n==9:
                return call(n,"vesper_read",source="notes")
            if n==10:
                return call(n,"vesper_reply",text="你答应过黄昏前送回去。")
            return done(n)
        server.answer=respond
        Thread(target=server.serve_forever,daemon=True).start()
        for n,line in enumerate(("试穿本团的银甲。","约定什么时候还？")):
            t.declare(tk,"declare-"+str(n),line)
            w=AgentWorker(t,factory=lambda *a:Codex(*a,env=env))
            try:
                w.process(t.state()["inbox"][-1])
                if n==0:
                    assert t.state()["inbox"][-1]["state"]=="answered"
                    assert w.artwork.process()
            finally:
                w.close()
            assert t.setting("host")["status"]=="ready",(len(server.posts),t.setting("host").get("reason"))
        server.shutdown()
        assert len(server.posts)==11,len(server.posts)
        assert len(server.routes)==2 and server.routes[0]["reasoning"]["effort"]=="low"
        calls=w.agents.overview()["calls"]
        assert [(c["role"],c["status"]) for c in calls]==[(r,"done") for r in ["dm","route","engine","dm","route"]],calls
        raw=w.agents.detail(calls[0]["id"])
        assert raw["previous"]==calls[3]["id"]
        assert {"item/tool/call","tool/result","agentMessage","turn/start","thread/resume"}<={e["kind"] for e in raw["events"]}
        assert "你答应过黄昏前送回去。" in str(raw["events"])
        first,smith,last=server.posts[0],server.posts[5],server.posts[-1]
        assert "vesper-dm" in str(first) and "vesper-voice" in str(first) and "dnd-dm" in str(first)
        assert "suit0" in str(first) and "试穿本团的银甲" in str(first)
        initial=[i["text"] for part in first["input"] if part.get("role")=="user"
                 for i in part.get("content",[]) if i["type"]=="input_text"]
        assert w.library.prepare() in "\n".join(initial)
        assert t.setting("host")["model"]=="gpt-5.4"
        assert "engine_deliver" in str(smith["tools"]) and "vesper_adjudicate" not in str(smith["tools"])
        assert "engine_preview" in str(smith["tools"]) and "vesper-engine" in str(smith)
        assert all(t["name"].startswith("engine_") for t in smith["tools"])
        assert "试穿本团的银甲" not in str(smith) and "suit0" not in str(smith)
        assert t.setting("host")["resumed"] and t.view(tk)["me"]["ac"]==20
        assert "黄昏前归还" in str(last["input"]) and len(t.view(tk)["me"]["notes"])==1
        assert t.state()["things"]["suit0"]["owner"]=="p1"
        print("CAMPAIGN PASS · full opening packet · separate engine thread · wearable result · resume + notes")

if __name__=="__main__":
    if "--unused-fixture" in sys.argv:
        Path(sys.argv[-1]).touch()
        raise SystemExit
    main()
    campaign()
