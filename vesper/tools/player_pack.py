"""Build a client-only project archive without host code, keys or adventure data."""
import argparse
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT=Path(__file__).resolve().parents[1]

def player_files():
    client=ROOT/"client"
    for key in ("project.godot","main.tscn","scripts/main.gd","scripts/connection.gd"):
        yield client/key
    for folder,patterns in [("art",["*.png"]),("ui",["*.gd"]),("world",["*.gd","*.gdshader"])]:
        for pattern in patterns:
            yield from sorted((client/folder).glob(pattern))

def bundle(output):
    output=Path(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    with ZipFile(output,"x",compression=ZIP_DEFLATED,compresslevel=5) as z:
        for f in player_files():
            if f.is_symlink() or not f.resolve().is_relative_to(ROOT/"client"):
                raise ValueError(f"无法打包外部文件 {f.name}")
            z.write(f,"vesper-player/"+str(f.relative_to(ROOT/"client")).replace("\\","/"))
        z.write(ROOT/"docs/player.md","vesper-player/加入团桌.md")
    return output

if __name__=="__main__":
    p=argparse.ArgumentParser(description="生成只含玩家端的 Godot 工程压缩包。")
    p.add_argument("--out",default=ROOT/"dist"/"vesper-player.zip")
    try:
        print(bundle(p.parse_args().out))
    except FileExistsError:
        p.error("输出文件已存在。请用 --out 选择新文件名。")
