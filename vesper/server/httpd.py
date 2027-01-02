"""Player API and the allowlisted browser bundle. No rules or world edits over HTTP."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import gzip
import ipaddress
import json
import sqlite3
import traceback
from .dictation import Dictation, MAX_BYTES
from .primitives import RuleError, require
from .store import dumps

class Handler(BaseHTTPRequestHandler):
    server_version="Vesper/2"
    sys_version=""
    # Reuse the connection across view polls, especially on high-latency links.
    protocol_version="HTTP/1.1"
    def setup(self):
        super().setup()
        self.connection.settimeout(8)

    def handle_one_request(self):
        # Request lines and headers are read before do_GET/do_POST, including
        # the first read on a new socket and the next read on a reused one.
        try:
            super().handle_one_request()
        except (ConnectionResetError,ConnectionAbortedError,BrokenPipeError):
            self.close_connection=True

    def log_message(self,*_):
        pass

    def parse_request(self):
        if not super().parse_request():
            return False
        # Serve proxies a remote browser through loopback. Forwarding headers
        # can only reduce access, never prove a local identity.
        forwarded=any(k in self.headers for k in ("Forwarded","X-Forwarded-For",
                      "X-Forwarded-Proto","X-Forwarded-Host","Tailscale-User-Login"))
        self.local=ipaddress.ip_address(self.client_address[0]).is_loopback and not forwarded
        if forwarded and ipaddress.ip_address(self.server.server_address[0]).is_loopback:
            self.send_error(403,"Local table only")
            return False
        return True

    def write_body(self,payload):
        # sendall has a timeout for the whole write. Limit its scope to one
        # block so large responses can continue while the peer is reading.
        view=memoryview(payload)
        for start in range(0,len(view),16384):
            self.wfile.write(view[start:start+16384])

    def send_json(self,code,data):
        payload=dumps(data).encode("utf-8")
        compress=(len(payload)>4096 and self.path in ("/join","/view","/declare","/roll-check","/retry")
                  and "gzip" in self.headers.get("Accept-Encoding",""))
        if compress:
            payload=gzip.compress(payload,compresslevel=4,mtime=0)
        self.send_response(code)
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        if code>=400:
            # Validation may have failed before we consumed the request body.
            self.send_header("Connection","close")
        if compress:
            self.send_header("Content-Encoding","gzip")
        self.send_header("Content-Length",str(len(payload)))
        self.end_headers()
        self.write_body(payload)

    def do_GET(self):
        from .browser import static
        try:
            if "Transfer-Encoding" in self.headers or self.headers.get("Content-Length","0")!="0":
                return self.send_error(400)
            static(self,head=self.command=="HEAD")
        except (OSError,TimeoutError):
            self.close_connection=True

    do_HEAD=do_GET

    def do_POST(self):
        try:
            token=self.headers.get("Authorization","").removeprefix("Bearer ")
            table=self.server.table
            require("Transfer-Encoding" not in self.headers and len(self.headers.get_all("Content-Length",[]))==1,
                    "请提供明确的消息长度")
            n=int(self.headers.get("Content-Length","0"))
            review=self.server.review
            is_dm=review and review.authorized(token)
            if self.path in ("/transcribe/whisper","/transcribe/codex"):
                require(table and self.headers.get_content_type()=="application/octet-stream","需要单声道 PCM 音频")
                require(0<n<=MAX_BYTES and n%2==0,"语音最长 30 秒")
                if not is_dm:
                    with table.db() as db:
                        table.authenticate(db,token)
                source=self.path.rsplit("/",1)[1]
                require(source!="codex" or self.server.bridge=="codex","本桌没有启用 Codex，请选择 Whisper。")
                pcm=self.rfile.read(n)
                require(len(pcm)==n,"录音传输中断")
                self.server.dictation.agents=getattr(self.server.worker,"agents",None)
                text=self.server.dictation.transcribe(source,pcm)
                return self.send_json(200,dict(ok=True,data={"text":text}))
            require(self.headers.get_content_type()=="application/json","需要 JSON")
            require(0<n<=(1500000 if self.path=="/notebook" else 16384),"消息过长或为空")
            data=json.loads(self.rfile.read(n),parse_constant=lambda _:None)
            require(isinstance(data,dict),"消息格式错误")
            worker=self.server.worker if self.local and (is_dm if review else token in self.server.local_seats) else None
            if self.path in ("/desk","/desk/start"):
                require(self.local and self.server.desk,"请在桌主本机打开开团菜单")
                out=self.server.desk.request(self.client_address[0],token,self.path,data)
            elif table is None:
                raise RuleError("请等桌主选择开局")
            elif self.path=="/roles":
                out=table.characters()
            elif self.path=="/choose":
                out=dict(session=table.choose(data["role"],data.get("player")))
            elif self.path in ("/dm/state","/dm/decide","/dm/message","/dm/reply","/dm/approval",
                               "/dm/select","/dm/cancel"):
                require(is_dm,"请使用本次开团的人类 DM 专用链接")
                if self.path=="/dm/state":
                    out=review.snapshot(data.get("rev"),data.get("serial"))
                elif self.path=="/dm/reply":
                    require(set(data)=={"uid","qid","ticket","rev","to","text"},"请提供宣告、收信人和回复正文")
                    out=review.reply(**data)
                elif self.path in ("/dm/select","/dm/cancel"):
                    require(set(data)=={"qid","ticket"},"请只提供宣告编号和审批号")
                    out=review.select(**data) if self.path=="/dm/select" else review.cancel(**data)
                elif review.manual:
                    raise RuleError("本桌由人类 DM 直接主持")
                elif self.path=="/dm/approval":
                    require(set(data)=={"auto_approve"},"请只提供审批模式")
                    out=review.set_auto_approve(data["auto_approve"])
                elif self.path=="/dm/message":
                    require(set(data)=={"uid","text"},"请提供私信编号和文字")
                    out=review.message(data["uid"],data["text"])
                else:
                    require(set(data)=={"ticket","note"},"只接收当前审批号和主持指示")
                    out=review.decide(data["ticket"],data["note"])
            elif self.path=="/relief":
                from .browser import relief
                out=relief(table,token,data["target"])
            elif self.path=="/join":
                out=table.join(token,data.get("name",""),data.get("role",0))
            elif self.path=="/view":
                out=table.view(token,data.get("since"),watch=data.get("watch") if self.server.bridge=="codex" else None)
            elif self.path in ("/agents","/agents/call","/effort"):
                require(worker,"仅本机桌主可以查看和调整 Agent")
                if not is_dm:
                    with table.db() as db:
                        table.authenticate(db,token)
                if self.path=="/agents":
                    out=worker.agents.overview(data.get("before"))
                elif self.path=="/agents/call":
                    out=worker.agents.detail(data["id"])
                else:
                    role=data.get("role","dm")
                    worker.agents.set(role,data["effort"])
                    out=dict(role=role,effort=worker.agents.levels[role])
            elif self.path=="/declare":
                require(set(data)=={"uid","rev","text"} and type(data["rev"]) is int,"只接收玩家发言")
                out=table.declare(token,data["uid"],data["text"])
            elif self.path=="/roll-check":
                require(set(data)=={"uid","rev","ticket"} and type(data["rev"]) is int
                        and isinstance(data["ticket"],str),"只能确认本席已有的检定")
                out=table.roll_check(token,data["uid"],data["rev"],data["ticket"])
            elif self.path=="/retry":
                require(self.server.bridge=="codex" and set(data)=={"rev"},"仅能重试本席中断的自动主持请求")
                out=table.retry(token,data["rev"])
            elif self.path=="/act":
                raise RuleError("请使用新版玩家端，发送文字交给 DM 裁定。")
            elif self.path=="/preview":
                out=table.preview(token,data)
            elif self.path=="/journal":
                out={"events":table.dialogue(token,data.get("after",0))}
            elif self.path=="/journal/share":
                require(set(data)=={"uid","ids","to"},"请选择要共享的消息和玩家")
                out=table.share_journal(token,data["uid"],data["ids"],data["to"])
            elif self.path=="/notebook":
                out=table.notebook(token,data)
            elif self.path=="/recap":
                out=table.recap(after=data.get("after",0),token=token)
            else:
                raise RuleError("未知接口")
            # The event record drives animation, never a second text log.
            view=out.get("view",out)
            if "me" in view:
                for event in view["events"]:
                    event.pop("text",None)
            packet=dict(ok=True,data=out,bridge=self.server.bridge,protocol=2,dm_api=2)
            if worker:
                packet.update(agents=True,effort=worker.agents.levels["dm"])
            self.send_json(200,packet)
        except RuleError as er:
            self.send_json(409,dict(ok=False,error=str(er)))
        except (ValueError,KeyError,TypeError,AttributeError,IndexError,OverflowError,RecursionError):
            self.send_json(400,dict(ok=False,error="请检查指令和参数"))
        except sqlite3.OperationalError:
            self.send_json(503,dict(ok=False,error="桌面正忙，请稍后重试"))
        except (OSError,TimeoutError):
            self.close_connection=True
        except Exception:
            traceback.print_exc()
            self.send_json(500,dict(ok=False,error="未能完成此行动，请通知主持人"))

class Host(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,table,addr=("127.0.0.1",0),bridge="manual"):
        self.desk=None
        self.local_seats=()
        self.worker=None
        self.manual_review=None
        self.https=None
        self.dictation=Dictation()
        self.table=table
        self.bridge=bridge
        super().__init__(addr,Handler)

    @property
    def review(self):
        return getattr(self.worker,"review",None) or self.manual_review

    def enable_https(self,tailscale=False):
        from .https import start_listener
        from .tailnet import announce
        self.https=start_listener(self)
        announce(self,tailscale)

    def attach(self,table,tokens,worker,url):
        self.table,self.local_seats,self.worker=table,tokens,worker
        self.bridge="codex" if worker else "manual"
        self.manual_review=None
        if not worker:
            from .review import ReviewDesk
            self.manual_review=ReviewDesk(table)
            print("人类 DM 专用链接 · 仅供主持人使用，勿发给玩家  "+self.review.url(url),flush=True)

    def server_close(self):
        if self.https:
            self.https.shutdown()
            self.https.server_close()
            self.https=None
        if self.manual_review:
            self.manual_review.stop.set()
        self.dictation.close()
        super().server_close()
