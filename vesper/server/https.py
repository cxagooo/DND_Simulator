"""Optional private HTTPS listener for the same table. No proxy or external CA."""
import argparse
from http.server import ThreadingHTTPServer
from ipaddress import IPv4Address
import json
import os
from pathlib import Path
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread

DIRECTORY=Path(__file__).resolve().parents[1]/".tools"/"https"

def provision(address,port=8443,http_port=8274,directory=DIRECTORY):
    """Create a private CA and a server cert for one address. Only share the CA cert."""
    ip=str(IPv4Address(address))
    if ip=="0.0.0.0" or not 0<port<65536 or not 0<http_port<65536 or port==http_port:
        raise ValueError("请指定本机的实际 IPv4 地址及两个不同的端口")
    directory.mkdir(mode=0o700,parents=True,exist_ok=True)
    config=directory/"listener.json"
    ca=directory/"vesper-ca.crt"
    key=directory/"ca.key"
    if config.exists() and json.loads(config.read_text())["address"]!=ip:
        raise ValueError("地址已改变。请先移走旧的 .tools/https 目录，再为新地址生成证书。")
    with TemporaryDirectory(dir=directory) as temp:
        tmp=Path(temp)
        def openssl(*args):
            subprocess.run(["openssl",*args],cwd=tmp,check=True,stdout=subprocess.DEVNULL)
        if not ca.exists() and not key.exists():
            openssl("req","-x509","-newkey","ec","-pkeyopt","ec_paramgen_curve:P-256","-nodes",
                    "-sha256","-days","1825","-subj",f"/CN=Vesper Table CA {ip}",
                    "-addext","subjectKeyIdentifier=hash",
                    "-addext","basicConstraints=critical,CA:TRUE,pathlen:0",
                    "-addext","keyUsage=critical,keyCertSign,cRLSign",
                    "-addext",f"nameConstraints=critical,permitted;IP:{ip}/255.255.255.255,permitted;DNS:vesper.invalid",
                    "-keyout","ca.key","-out","vesper-ca.crt")
            (tmp/"ca.key").replace(key)
            (tmp/"vesper-ca.crt").replace(ca)
        # Older TLS implementations can also interpret a numeric CN as a DNS
        # name. Give the address only as an IP subjectAltName.
        openssl("req","-new","-newkey","ec","-pkeyopt","ec_paramgen_curve:P-256","-nodes",
                "-subj","/O=Vesper Table","-keyout","server.key","-out","server.csr")
        (tmp/"extensions").write_text("subjectKeyIdentifier=hash\nauthorityKeyIdentifier=keyid:always\n"
                                      f"subjectAltName=IP:{ip}\nbasicConstraints=critical,CA:FALSE\n"
                                      "keyUsage=critical,digitalSignature\nextendedKeyUsage=serverAuth\n")
        openssl("x509","-req","-in","server.csr","-CA",ca.resolve(),"-CAkey",key.resolve(),
                "-sha256","-days","365","-extfile","extensions","-out","server.crt")
        openssl("verify","-x509_strict","-CAfile",ca.resolve(),"-verify_ip",ip,"-purpose","sslserver","server.crt")
        (tmp/"listener.json").write_text(json.dumps(dict(address=ip,port=port,http_port=http_port)))
        for name in ("server.key","server.crt","listener.json"):
            (tmp/name).replace(directory/name)
    return ca

class SecureListener(ThreadingHTTPServer):
    def __init__(self,host,address,directory):
        self.host=host
        self.context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.context.load_cert_chain(directory/"server.crt",directory/"server.key")
        super().__init__(address,host.RequestHandlerClass)

    def get_request(self):
        conn,peer=super().get_request()
        # Never block accept() on a slow client's handshake.
        return self.context.wrap_socket(conn,server_side=True,do_handshake_on_connect=False),peer

    def finish_request(self,request,peer):
        request.settimeout(8)
        try:
            request.do_handshake()
        except (ssl.SSLError,ConnectionError,TimeoutError):
            return
        # Keep the actual client IP, current table, access checks and ASR worker.
        self.host.finish_request(request,peer)

def start_listener(host,directory=DIRECTORY):
    config=directory/"listener.json"
    if not config.is_file():
        return
    try:
        spec=json.loads(config.read_text())
        ip=str(IPv4Address(spec["address"]))
        if host.server_port!=spec["http_port"] or host.server_address[0] not in ("0.0.0.0",ip):
            return
        listener=SecureListener(host,(ip,spec["port"]),directory)
    except (OSError,ValueError,KeyError,TypeError,OverflowError) as exc:
        print(f"HTTPS 未启动 · {exc} · HTTP 仍可用",flush=True)
        return
    Thread(target=listener.serve_forever,args=(.2,),daemon=True).start()
    print(f"玩家 HTTPS · https://{ip}:{listener.server_port}/ · 首次需信任 vesper-ca.crt",flush=True)
    return listener

if __name__=="__main__":
    os.umask(0o077)
    cli=argparse.ArgumentParser(description="为本机指定 IP 生成或续签团桌 HTTPS 证书")
    cli.add_argument("address")
    cli.add_argument("--port",type=int,default=8443)
    cli.add_argument("--http-port",type=int,default=8274)
    args=cli.parse_args()
    print("仅将此公有证书交给玩家",provision(args.address,args.port,args.http_port))
