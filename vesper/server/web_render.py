"""Produce a Three.js still of a filtered seat. There is no game or seat key here."""
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
import secrets
import shutil
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread

from . import layout
from .browser import relief_for_view
from .httpd import Handler
from .primitives import RuleError, require


class Still(Handler):
    # This one-shot renderer ignores POST bodies and never polls a live table.
    protocol_version="HTTP/1.0"

    def do_GET(self):
        if self.path=="/snapshot":
            self.path="/"
        super().do_GET()

    def do_POST(self):
        token=self.headers.get("Authorization","").removeprefix("Bearer ")
        if not token.isascii() or not secrets.compare_digest(token,self.server.secret):
            return self.send_error(403)
        if self.path=="/still":
            return self.send_json(200,dict(ok=True,data=self.server.payload))
        if self.path=="/painted":
            self.server.ready=True
            return self.send_json(200,dict(ok=True))
        self.send_error(404)


def snapshot(view,options):
    exe=os.getenv("CHROMIUM_BIN") or next((p for name in (
        "chromium","chromium-browser","google-chrome","google-chrome-stable","msedge","chrome")
        if (p:=shutil.which(name))),None)
    require(exe,"Three.js 快照需要 Chromium 或 Chrome。可用 CHROMIUM_BIN 指定浏览器可执行文件。")
    data=dict(view=view,options=options)
    if options["mode"]=="inspect" and any(
        e["id"]==options["target"] and e.get("variant") for e in layout.projected(view,bag=True)
    ):
        data["detail"]=relief_for_view(view,options["target"])
    with TemporaryDirectory(prefix="vesper-still-") as td, ThreadingHTTPServer(("127.0.0.1",0),Still) as host:
        host.secret=secrets.token_urlsafe(30)
        host.payload=data
        host.ready=False
        thread=Thread(target=host.serve_forever,args=(.04,),daemon=True)
        thread.start()
        tmp=Path(td)
        image=tmp/"still.png"
        env={k:v for k,v in os.environ.items() if not k.startswith("VESPER_")}
        env.update(XDG_DATA_HOME=td,XDG_CACHE_HOME=td,XDG_CONFIG_HOME=td)
        # A fresh, headless browser has neither existing tabs nor extensions.
        # Complete the software compositor pass after the last texture update
        # before Chromium captures this one-off still.
        cmd=[exe,"--headless","--disable-gpu-compositing","--run-all-compositor-stages-before-draw",
             "--disable-extensions","--no-first-run","--no-default-browser-check",
             "--disable-background-networking","--disable-sync","--no-proxy-server","--mute-audio",
             "--enable-unsafe-swiftshader","--use-angle=swiftshader","--disable-dev-shm-usage",
             "--force-device-scale-factor=1","--window-size=1440,864","--virtual-time-budget=1600",
             "--user-data-dir="+str(tmp/"chrome"),"--screenshot="+str(image),
             f"http://127.0.0.1:{host.server_port}/snapshot#still={host.secret}"]
        try:
            proc=subprocess.run(cmd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=45)
        except subprocess.TimeoutExpired as exc:
            raise RuleError("生成 Three.js 快照超时") from exc
        finally:
            host.shutdown()
            thread.join(2)
        require(proc.returncode==0 and host.ready and image.is_file(),
                "无法生成 Three.js 快照，请检查 Chromium 和 WebGL 2 支持。")
        return image.read_bytes()
