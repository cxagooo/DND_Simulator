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

《黑路》请执行 python3 black-road，选「启程 · 维尔希尔绿洲」。详见 docs/black-road.md。
人类 DM 协作可在大厅选「人类 DM + Codex」，入桌后点「主持台」。终端的 DM 专用链接勿转发给玩家。
保持终端运行。请用支持 WebGL 2 的浏览器打开终端打印的本机地址。
自动主持需要已登录的 Codex CLI。选择本地主持后，可用 python3 dm -t 桌名 inbox 查看宣告。
本包包含 DM 底稿。仅供桌主保存。其他玩家打开团桌地址，点击角色即可入桌。
开团见 docs/browser.md。长会话、资料加载、模型额度和引擎制作见 docs/agent.md。
"""


def web_files():
    for key in ("run","dm","black-road","AGENTS.md","modules/death_house.json","modules/layouts/death_house.json",
                "modules/black_road.json","modules/voices/black_road.json","docs/black-road.md",
                "modules/voices/death_house.json","web/assets/detail.json.gz","examples/clock.json","examples/wolf.json","examples/raven.json","examples/moths.json",
                "docs/browser.md","docs/agent.md","docs/protocol.md","docs/design-log.md","docs/choices.md","docs/player.md","docs/voice.md",
                "docs/voice-comparison.html","preview/shortcuts.png","preview/shortcuts-mobile.png"):
        yield ROOT/key
    # The live server has no dependency on the offline tools/replay package.
    yield from sorted((ROOT/"server").glob("*.py"))
    for skill in ("vesper-dm","vesper-voice","vesper-engine","vesper-route","vesper-roleplay","vesper-dictation","vesper-black-road"):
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
    cli=argparse.ArgumentParser(description="打包含棋盘和模组的 Three.js 桌主版，不含存档和本机凭证。")
    cli.add_argument("--out",type=Path,default=ROOT/"dist"/"vesper-web.zip")
    try:
        print(bundle(cli.parse_args().out))
    except FileExistsError:
        cli.error("文件已存在，请用 --out 选择新文件名。")
