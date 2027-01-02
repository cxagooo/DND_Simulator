"""Recognize the table's private Tailscale Serve route. Never configure Funnel."""
import json
import shutil
import subprocess


def serve_url(config,target):
    for name,site in (config.get("Web") or {}).items():
        domain,_,port=name.rpartition(":")
        if not domain or port!="443" or (config.get("AllowFunnel") or {}).get(name):
            continue
        route=(site.get("Handlers") or {}).get("/") or {}
        if route.get("Proxy","").rstrip("/")==target:
            return "https://"+domain+"/"


def announce(host,enable=False):
    """Plain launches only inspect routes. Explicit setup never replaces a service."""
    if host.server_address[0]!="0.0.0.0":
        return
    if not shutil.which("tailscale"):
        if enable:
            print("未找到 Tailscale，请安装并登录后再启用 Serve。",flush=True)
        return
    target=f"http://127.0.0.1:{host.server_port}"
    cmd=["tailscale","serve","--bg","--https=443",target]
    def status():
        data=subprocess.check_output(["tailscale","serve","status","--json"],
                                     timeout=2,stderr=subprocess.DEVNULL)
        return json.loads(data) or {}
    try:
        config=status()
        url=serve_url(config,target)
        if enable and not url:
            if ("443" in (config.get("TCP") or {}) or config.get("Foreground")
                    or any(name.endswith(":443") for name in config.get("Web") or {})
                    or any(active and name.endswith(":443") for name,active in
                           (config.get("AllowFunnel") or {}).items())):
                print("已有 Tailscale 服务，未改动。请用 tailscale serve status 检查 443 端口。",flush=True)
                return
            result=subprocess.run(cmd,stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=10)
            if result.returncode:
                if "access denied" in (result.stderr+result.stdout).lower():
                    print("Tailscale 需要管理员权限。请在本机终端执行一次以下命令。\nsudo "
                          +" ".join(cmd),flush=True)
                else:
                    print("Tailscale Serve 未启动。请在本机终端检查。\n"+" ".join(cmd),flush=True)
                return
            url=serve_url(status(),target)
        if url:
            print(f"玩家 Tailscale HTTPS · {url} · 无需安装自签证书",flush=True)
        elif enable:
            print("尚未确认 Tailscale 入口，请用 tailscale serve status 检查。",flush=True)
    except (OSError,subprocess.SubprocessError,ValueError):
        if enable:
            print("无法确认 Tailscale Serve 状态。请检查登录和 tailscale serve status。",flush=True)
