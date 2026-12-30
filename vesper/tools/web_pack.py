"""Package a fresh browser host. Never include saves, local tools or test fixtures."""
import argparse
from pathlib import Path
import re
import sys
from zipfile import ZipFile, ZIP_DEFLATED

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server.browser import SOURCES
from server.agent_context import general_skill
from server.store import ROOT

PREFIX="vesper-web/"
START="""#!/usr/bin/env python3
from pathlib import Path
import runpy
import sys

sys.argv.insert(1,"--web")
runpy.run_path(str(Path(__file__).with_name("run")),run_name="__main__")
"""
GUIDE="""暮影桌 · 浏览器桌主包

解压整个目录，用 Python 3.10 或更高版本打开「启动网页.py」，或在此目录执行

    python3 run --web

保持终端运行。请用支持 WebGL 2 的浏览器打开终端打印的本机地址。
自动主持需要已登录的 Codex CLI。选择本地主持后，可用 python3 dm -t 桌名 inbox 查看宣告。
本包包含 DM 底稿。仅供桌主保存。其他玩家使用桌主提供的团桌地址和独立席位码入桌。
开团见 docs/browser.md。长会话、资料加载、模型额度和引擎制作见 docs/agent.md。
"""


def web_files():
    for key in ("run","dm","AGENTS.md","modules/death_house.json","modules/layouts/death_house.json",
                "modules/voices/death_house.json","web/assets/detail.json.gz","examples/clock.json","examples/wolf.json","examples/raven.json","examples/moths.json",
                "docs/browser.md","docs/agent.md","docs/protocol.md","docs/design-log.md","docs/choices.md","docs/player.md","docs/voice.md",
                "docs/voice-comparison.html"):
        yield ROOT/key
    # The historical one-shot runner is used by source-only voice experiments.
    yield from (f for f in sorted((ROOT/"server").glob("*.py")) if f.name!="bridge.py")
    for skill in ("vesper-dm","vesper-voice","vesper-engine","vesper-route","vesper-roleplay","vesper-dictation"):
        folder=ROOT/"skills"/skill
        yield folder/"SKILL.md"
        yield folder/"agents"/"openai.yaml"
        yield from sorted((folder/"references").glob("*.md"))
    yield from sorted(SOURCES.values())


def bundle(output):
    output=Path(output)
    files=list(web_files())
    for f in files:
        if not f.is_file() or f.resolve()!=f or not f.is_relative_to(ROOT):
            raise ValueError(f"缺失文件或路径不安全 {f.name}")
    output.parent.mkdir(parents=True,exist_ok=True)
    with ZipFile(output,"x",compression=ZIP_DEFLATED,compresslevel=5) as archive:
        skill=general_skill()
        if skill and not skill.is_symlink():
            page=skill.read_text(encoding="utf-8")
            page=re.sub(r"\[([^\]\n]+)\]\(\.\./\.\./design/[^)\n]+\)",r"\1",page)
            archive.writestr(PREFIX+"skills/dnd-dm/SKILL.md",page)
        for f in files:
            key=f.relative_to(ROOT).as_posix()
            # Keep the offline comparison, without bundling raw development runs.
            if key=="docs/voice.md":
                note="> 桌主包附有离线对照页。实验题和原始回执保留在源码的 `experiments/voice/` 目录。\n\n"
                page=re.sub(r"\[([^\]\n]+)\]\(\.\./experiments/voice/[^)\n]+\)",r"\1",f.read_text(encoding="utf-8"))
                archive.writestr(PREFIX+key,note+page)
            elif key=="docs/design-log.md":
                page=f.read_text(encoding="utf-8").replace("](../README.md)","](browser.md)")
                archive.writestr(PREFIX+key,page)
            else:
                archive.write(f,PREFIX+key)
        archive.writestr(PREFIX+"启动网页.py",START)
        archive.writestr(PREFIX+"开始使用.txt",GUIDE)
    return output


if __name__=="__main__":
    cli=argparse.ArgumentParser(description="打包含规则和模组的 Three.js 桌主版，不含存档和席位码。")
    cli.add_argument("--out",type=Path,default=ROOT/"dist"/"vesper-web.zip")
    try:
        print(bundle(cli.parse_args().out))
    except FileExistsError:
        cli.error("文件已存在，请用 --out 选择新文件名。")
