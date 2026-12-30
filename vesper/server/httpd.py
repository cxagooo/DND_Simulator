"""Player API and the allowlisted browser bundle. No rules or world edits over HTTP."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
import sqlite3
import traceback
from .dictation import Dictation, MAX_BYTES
from .primitives import RuleError, require
from .store import dumps
from .agent_calls import EFFORTS

class Handler(BaseHTTPRequestHandler):
    server_version="Vesper/2"
    sys_version=""
    def setup(self):
        super().setup()
        self.connection.settimeout(8)

    def log_message(self,*_):
        pass

    def send_json(self,code,data):
        payload=dumps(data).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        from .browser import static
        try:
            static(self,head=self.command=="HEAD")
        except (OSError,TimeoutError):
            return

    do_HEAD=do_GET

    def do_POST(self):
        try:
            token=self.headers.get("Authorization","").removeprefix("Bearer ")
            table=self.server.table
            n=int(self.headers.get("Content-Length","0"))
            if self.path in ("/transcribe/whisper","/transcribe/codex"):
                require(table and self.headers.get_content_type()=="application/octet-stream","需要单声道 PCM 音频")
                require(0<n<=MAX_BYTES and n%2==0,"语音最长 30 秒")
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
            require(0<n<=16384,"消息过长或为空")
            data=json.loads(self.rfile.read(n),parse_constant=lambda _:None)
            require(isinstance(data,dict),"消息格式错误")
            local=ipaddress.ip_address(self.client_address[0]).is_loopback and token in self.server.local_seats
            worker=self.server.worker if local else None
            if self.path in ("/desk","/desk/start","/desk/invite"):
                require(self.server.desk,"本服务没有开团菜单")
                out=self.server.desk.request(self.client_address[0],token,self.path,data)
            elif table is None:
                raise RuleError("请等桌主选择开局")
            elif self.path=="/relief":
                from .browser import relief
                out=relief(table,token,data["target"])
            elif self.path=="/join":
                out=table.join(token,data.get("name",""),data.get("role",0))
            elif self.path=="/view":
                out=table.view(token,data.get("since"),watch=data.get("watch") if self.server.bridge=="codex" else None)
            elif self.path in ("/agents","/agents/call","/effort"):
                require(worker,"仅本机桌主可以查看和调整 Agent")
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
            elif self.path=="/recap":
                out=table.recap(after=data.get("after",0),token=token)
            else:
                raise RuleError("未知接口")
            # The rule record drives animation, never a second text log.
            view=out.get("view",out)
            if "me" in view:
                for event in view["events"]:
                    event.pop("text",None)
            packet=dict(ok=True,data=out,bridge=self.server.bridge,protocol=2,dm_api=1)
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
            return
        except Exception:
            traceback.print_exc()
            self.send_json(500,dict(ok=False,error="未能完成此行动，请通知主持人"))

class Host(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,table,addr=("127.0.0.1",0),bridge="manual"):
        self.desk=None
        self.local_seats=()
        self.worker=None
        self.dictation=Dictation()
        self.table=table
        self.bridge=bridge
        super().__init__(addr,Handler)

    def server_close(self):
        self.dictation.close()
        super().server_close()
