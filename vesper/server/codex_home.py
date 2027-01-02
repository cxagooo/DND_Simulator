"""Private Codex state for the table service. Never change the parent environment."""
import json
import os
from pathlib import Path
import re
import shutil
import tempfile

from .primitives import require


def homes():
    personal=Path(os.getenv("CODEX_HOME") or Path.home()/".codex").expanduser().resolve()
    state=Path(os.getenv("XDG_STATE_HOME") or Path.home()/".local"/"state").expanduser()
    target=Path(os.getenv("VESPER_CODEX_HOME") or state/"vesper"/"codex-home").expanduser().absolute()
    require(not target.is_symlink() and target.resolve()!=personal,"跑团 Codex 目录必须独立于日常目录")
    return personal,target.resolve()


def _rollout(home,thread):
    root=home/"sessions"
    path=next(root.glob(f"*/*/*/rollout-*-{thread}.jsonl"),None)
    if path is not None:
        require(path.is_file() and path.resolve()==path,"主持会话文件路径无效")
    return path


def import_thread(personal,target,thread):
    """Import only the table's own rollout. Codex builds its own local indexes."""
    if not isinstance(thread,str) or not re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}",thread):
        return
    if _rollout(target,thread):
        return
    source=_rollout(personal,thread)
    if not source:
        return
    dest=target/source.relative_to(personal)
    require(dest.resolve()==dest,"主持会话目录无效")
    dest.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with source.open("rb") as src:
        header=json.loads(src.readline())
        meta=header.get("payload",{})
        require(header.get("type")=="session_meta" and meta.get("id")==thread
                and meta.get("originator")=="vesper","只允许导入暮影桌创建的主持会话")
        src.seek(0)
        with tempfile.TemporaryDirectory(dir=dest.parent) as folder:
            staged=Path(folder)/"rollout"
            with staged.open("xb") as out:
                os.chmod(staged,0o600)
                shutil.copyfileobj(src,out)
            require(staged.stat().st_size==source.stat().st_size,"原主持仍在写入，请稍后重试")
            # Publish atomically without replacing a newer game-side history.
            try:
                os.link(staged,dest)
            except FileExistsError:
                pass


def environment(thread=None):
    personal,target=homes()
    target.mkdir(mode=0o700,parents=True,exist_ok=True)
    if os.name=="posix":
        stat=target.stat()
        require(stat.st_uid==os.getuid() and not stat.st_mode&0o077,"跑团 Codex 目录需要仅本人可读写")
    env={k:v for k,v in os.environ.items() if not k.startswith(("VESPER_","GODOT_"))
         and k not in ("CODEX_THREAD_ID","CODEX_SESSION_ID","CODEX_TOOL_CALL_ID","CODEX_SQLITE_HOME","CODEX_LOG_DIR")}
    env["CODEX_HOME"]=str(target)
    flags=[]
    for key,path in (("sqlite_home",target),("log_dir",target/"log")):
        flags.extend(["-c",key+"="+json.dumps(str(path),ensure_ascii=False)])
    # An explicitly configured home manages its own account and provider.
    if not os.getenv("VESPER_CODEX_HOME"):
        auth=target/"auth.json"
        source=personal/"auth.json"
        if source.is_file() and not auth.exists() and not auth.is_symlink():
            try:
                auth.symlink_to(source)
            except FileExistsError:
                pass
        if not (target/"config.toml").exists() and (personal/"config.toml").is_file():
            flags.extend(_preferences(personal/"config.toml"))
    if thread:
        import_thread(personal,target,thread)
    return env,flags


def _preferences(path):
    # Do not share projects, MCP servers, hooks or the writable config file.
    try:
        import tomllib
    except ImportError:  # Python 3.10 uses Codex defaults.
        return []
    with path.open("rb") as src:
        config=tomllib.load(src)
    require(config.get("model_provider","openai")=="openai","自定义提供方请在跑团 Codex 目录单独配置")
    flags=[]
    for key in ("model","model_reasoning_effort","service_tier"):
        if isinstance(config.get(key),str):
            flags.extend(["-c",key+"="+json.dumps(config[key],ensure_ascii=False)])
    return flags
