"""Record one of the fictional trials. No existing campaign, external model or download."""
import argparse
from pathlib import Path
import subprocess
import sys
from threading import Thread
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server.httpd import Host
from server.store import ROOT

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path)
    p.add_argument("--scene",choices=("raven","moths"),default="raven")
    args=p.parse_args()
    output=(args.out or ROOT/".local"/"qa"/f"agent-{args.scene}.mp4").resolve()
    if output.exists():
        p.error("输出已存在，请另选文件名")
    output.parent.mkdir(exist_ok=True,parents=True)
    with Host(None) as server:
        thread=Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            subprocess.run(["node","tools/agent_clip.cjs",f"http://127.0.0.1:{server.server_port}/",str(output),args.scene],
                           cwd=ROOT,timeout=230,check=True)
        finally:
            server.shutdown()
            thread.join(2)
