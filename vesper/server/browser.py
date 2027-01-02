"""Static browser client, per-seat detail geometry and one local launcher.

A player-facing Host never serves the project directory. The launch panel is
only installed in --web mode and requires a separate, per-process local key.
"""
from copy import copy
from functools import lru_cache
import gzip
import ipaddress
import json
import secrets
import threading
from urllib.parse import urlsplit, urlencode
import webbrowser

from . import layout, lobby, session
from .primitives import require
from .store import ROOT

WEB=ROOT/"web"
# This is a fixed list. No URL segment is used to construct a path on disk.
SOURCES={p:WEB/p for p in ("index.html","style.css","app.js","dm.html","dm.js","dm.css","net.js","dictation.js","agents.js","drafts.js","world.js",
         "miniatures.js","board.js","dice.js","icons.js","hud.js","journal.js","dialogs.js","equipment.js","equipment.css","transfer.js","transfer.css","lobby.js","map.js","mark.svg",
         "vendor/three.module.js","vendor/three.LICENSE")}
for name in ("ancestor","family","rug","faces","elaine","meo","giff"):
    SOURCES[f"art/{name}.png"]=ROOT/"client"/"art"/(name+".png")
    SOURCES[f"art/{name}.webp"]=WEB/"assets"/(name+".webp")
SOURCES["library.json"]=WEB/"assets"/"library.json.gz"
MIME={"html":"text/html; charset=utf-8","js":"text/javascript; charset=utf-8",
      "css":"text/css; charset=utf-8","json":"application/json","png":"image/png","webp":"image/webp","svg":"image/svg+xml"}

def static(handler,head=False):
    url=handler.path.split("?",1)[0]
    key="index.html" if url=="/" else url[1:]
    vary="Accept-Encoding"
    if key.endswith(".png"):
        vary="Accept, Accept-Encoding"
        variant=key[:-4]+".webp"
        if "image/webp" in handler.headers.get("Accept","") and variant in SOURCES and SOURCES[variant].is_file():
            key=variant
    path=SOURCES.get(key)
    if not path or not path.is_file() or path.is_symlink():
        handler.send_error(404)
        return
    # Art is shared among seats. Revalidate it without re-sending the images
    # every time a phone reloads. Private seat responses always use no-store.
    info=path.stat()
    etag=f'W/"{info.st_mtime_ns:x}-{info.st_size:x}"'
    if etag in (v.strip() for v in handler.headers.get("If-None-Match","").split(",")):
        handler.send_response(304)
        handler.send_header("ETag",etag)
        handler.send_header("Vary",vary)
        handler.end_headers()
        return
    raw=path.read_bytes()
    zipped=key=="library.json"
    if zipped and "gzip" not in handler.headers.get("Accept-Encoding",""):
        raw=gzip.decompress(raw)
        zipped=False
    if not zipped and key.endswith((".js",".css",".html")) and "gzip" in handler.headers.get("Accept-Encoding",""):
        raw=gzip.compress(raw,compresslevel=4,mtime=0)
        zipped=True
    handler.send_response(200)
    handler.send_header("ETag",etag)
    handler.send_header("Content-Type",MIME.get(key.split(".")[-1],"text/plain; charset=utf-8"))
    handler.send_header("Content-Length",str(len(raw)))
    if zipped:
        handler.send_header("Content-Encoding","gzip")
    handler.send_header("Vary",vary)
    handler.send_header("Cache-Control","no-cache" if key=="index.html" else "private, max-age=0, must-revalidate")
    handler.send_header("X-Content-Type-Options","nosniff")
    handler.send_header("Referrer-Policy","no-referrer")
    handler.send_header("Cross-Origin-Resource-Policy","same-origin")
    handler.send_header("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'; object-src 'none'")
    handler.end_headers()
    if not head:
        handler.write_body(raw)

@lru_cache(maxsize=1)
def details():
    return json.loads(gzip.decompress((WEB/"assets"/"detail.json.gz").read_bytes()))

def relief(table,token,target):
    return relief_for_view(table.view(token),target)

def relief_for_view(view,target):
    obj=next((e for e in layout.projected(view,bag=True) if e["id"]==target),{})
    # The caller cannot select a variant or supply its own asset name.
    known={"carved":"mirror","masks":"banner.carving","flee":"banner.hunt",
           "lost":"banner.forest","grip":"door.dance","hinge":"cabinet.books.wide","bones":"statue.ivory"}
    key=known.get(obj.get("variant",""))
    require(key and key.split(".")[0]==obj.get("model"),"目前看不清这处细节")
    if key=="door.dance" and obj.get("open"):
        key+=".open"
    return dict(model=details()[key],rev=view["rev"])

class Desk:
    """One local process owns at most one open table. Guests only receive a seat."""
    def __init__(self,args,server,url):
        self.args=args
        self.host=server
        self.url=url
        self.key=secrets.token_urlsafe(32)
        self.lock=threading.Lock()
        self.worker=None
        self.spec=None
        self.seats=[]

    def open(self,args):
        table=session.prepare(args)
        seats,worker=session.start(table,args,self.url)
        self.worker=worker
        self.seats=seats
        self.host.attach(table,seats,worker,self.url)
        self.spec=None

    def request(self,address,token,path,data):
        require(ipaddress.ip_address(address).is_loopback and token.isascii()
                and secrets.compare_digest(token,self.key),"请使用桌主终端显示的本机地址")
        with self.lock:
            if path=="/desk/start":
                require(not self.host.table and self.spec,"本次启动已选桌，请重新打开大厅")
                args=copy(self.args)
                require(data.get("mode") in ("new","resume"),"请选择新团或续团")
                lobby.selection(args,self.spec,data)
                if data.get("mode")=="new" and data.get("name"):
                    from .primitives import string
                    args.name=string(data["name"],12)
                self.open(args)
            else:
                require(path=="/desk","未知入口")
            if self.host.table:
                data=dict(table=self.host.table.path.parent.name,seats=self.seats)
                if self.host.review:
                    data["dm"]=self.host.review.key
                return data
            self.spec=lobby.menu(self.args)
            # Previews use exactly the player scene format. Suppress audit records.
            for card in self.spec["starts"]:
                card["scene"]["events"]=[]
            return dict(menu=self.spec)

def show(url,automatic,background=False):
    print("请自行保管此链接，勿转发。\n"+url,flush=True)
    if automatic and background:
        # Some system browser launchers wait for their first page to load.
        threading.Thread(target=webbrowser.open,args=(url,2),daemon=True).start()
    elif automatic:
        webbrowser.open(url,new=2)

def launch(args):
    from .httpd import Host
    if args.join:
        parts=urlsplit(args.join)
        require(parts.scheme in ("http","https") and parts.hostname and not parts.username,"请提供团桌地址")
        url=parts._replace(fragment="").geturl().rstrip("/")+"/"
        show(url,not args.no_open)
        return 0
    local=args.bind in ("127.0.0.1","localhost","0.0.0.0")
    require(local or not args.lobby and (args.table or args.start),"本机开团菜单请使用默认地址或 --bind 0.0.0.0")
    with Host(None,(args.bind,args.port)) as host:
        url=f"http://{'127.0.0.1' if local else args.bind}:{host.server_port}"
        desk=Desk(args,host,url)
        if local:
            host.desk=desk
        try:
            if not args.lobby and (args.table or args.start):
                desk.open(args)
            host.enable_https(getattr(args,"tailscale",False))
            print("暮影桌 · Three.js  /  Ctrl+C 关闭服务",flush=True)
            show(url+"/"+("#"+urlencode({"host":desk.key}) if local else ""),not args.no_open,background=True)
            host.serve_forever(poll_interval=.25)
        finally:
            if desk.worker:
                desk.worker.stop.set()
                desk.worker.join(5)
    return 0
