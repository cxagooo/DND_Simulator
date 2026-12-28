"""将一段中文场景说明转换为雾渡桥 v1 地图。仅支持单座双层石桥模板。"""

import argparse
import json
import re
import unicodedata
from pathlib import Path
from tempfile import NamedTemporaryFile


ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "雾渡桥.txt"
OUTPUT = ROOT / "game" / "maps" / "mistford.json"

# 范围由雾渡桥的场景模板限定，原文只用于覆盖明确指定的部分。
LIMITS = {"span": (20, 40), "width": (4, 7), "height": (3.5, 6)}
DEFAULTS = {
    "span": 24.384, "width": 4.8768, "height": 4.572,
    "gate_side": "east", "gate_open": True, "walkway_intact": True,
}
LABELS = {
    "span": "桥长", "width": "桥宽", "height": "桥面与栈道高差",
    "gate_side": "闸门方位", "gate_open": "闸门状态", "walkway_intact": "栈道状态",
}
FEET = 0.3048
NUM = r"[-+]?(?:[0-9]+(?:\.[0-9]+)?|[零〇一二两三四五六七八九十百点]+)"
UNIT = r"英尺|英呎|ft|feet|foot|米|公尺|m(?![a-z])"
SIZE = rf"(?P<number>{NUM})(?P<unit>{UNIT})?"
NOUN = r"(?:桥梁|石桥|桥身|桥面|桥)"
LOWER = r"(?:下层|下方|下面|桥下)?的?木?栈道"
FIELDS = {
    "span": r"全长|长度?|跨度|跨径",
    "width": r"全宽|宽度?",
    "height": (rf"高出(?:{LOWER})?|(?:高于|距离?|离){LOWER}|比{LOWER}高|"
               r"栈道(?:低于桥面|比桥面低)|高度差|高差|落差|高度?"),
}


def number(value):
    """支持十进制数字，以及一百三十一、四点五等中文写法。"""
    if re.fullmatch(r"[-+]?[0-9]+(?:\.[0-9]+)?", value):
        return float(value)
    digits = value.translate(str.maketrans("零〇一二两三四五六七八九点", "001223456789."))
    match = re.fullmatch(r"(?:(\d)百)?(?:(\d?)十)?(0?\d)?(\.\d+)?", digits)
    if not match:
        raise ValueError(f"无法识别数字“{value}”，请改用阿拉伯数字")
    hundreds, tens, ones, fraction = match.groups()
    # “十六”的十位没有显式的“一”。
    if tens == "":
        tens = "1"
    return (100 * int(hundreds or 0) + 10 * int(tens or 0)
            + int(ones or 0) + float(fraction or 0))


def dimensions(text):
    # 允许“桥长 80 英尺，宽 16 英尺”和“80 英尺长、16 英尺宽”。
    # 跳过其他物体自身的尺寸，例如“岗亭宽 2 米”。
    other = r"(?<!岗亭)(?<!闸门)(?<!栈道)(?<!石阶)(?<!河道)(?<![河门墙队村])"
    candidates = []
    for field, label in FIELDS.items():
        prefix = rf"{other}{NOUN}?(?:{label})(?:约为|约有|为约|约|为|有|是|达|:|=)?"
        for match in re.finditer(prefix + SIZE, text):
            candidates.append((field, match))
        for match in re.finditer(rf"{SIZE}的?(?:{label})", text):
            if match["unit"]:
                candidates.append((field, match))
    # 连写时从左到右消费完整字段，避免把“长25米宽5米”读成“25米宽”。
    end = 0
    for field, match in sorted(candidates, key=lambda item: item[1].start()):
        if match.start() >= end:
            yield field, match
            end = match.end()


GATE = r"(?:闸门|[铁木]闸门?|门闸)"
WALKWAY = r"木?栈道"
DIRECTION = r"(?P<side>[东西南北])(?:[侧边岸端]?桥头|岸|侧|端|边)"
LOCATED = r"(?:设在|在|位于|位居|设于|靠近)(?:石?桥的?)?" + DIRECTION
CONNECTOR = (r"(?:的|上|处|设有|有|建有|装有|设置了|一道|一扇|一座|铁制|木制|"
             r"岗亭[和及、]|关闭|开启|打开|敞开|紧闭)*")
STATE = r",?(?:初始|默认|开局|现在|当前|处于|状态|仍然|保持|已|经|被|为|是|着|:|=)*"
STATES = {
    "gate_open": (GATE, "开启|打开|敞开|升起|开着|开放|开",
                  "关闭|关上|关着|落下|紧闭|封闭|锁住|关|未开启|未打开"),
    "walkway_intact": (WALKWAY, "完好|完整|畅通|可通行|修复|未损坏",
                       "损坏|受损|破损|断裂|断开|坍塌|塌陷|拆除|拆毁|摧毁|毁坏|冲毁|冲垮|"
                       "损毁|断了|断|拆|毁|不完整|不可通行|无法通行"),
}


def features(text):
    for pattern in (DIRECTION + CONNECTOR + GATE, GATE + LOCATED):
        for match in re.finditer(pattern, text):
            if match["side"] in "南北":
                raise ValueError("雾渡桥只支持东桥头或西桥头的一道闸门")
            yield "gate_side", "east" if match["side"] == "东" else "west", match[0]
    for field, (obj, yes, no) in STATES.items():
        value = rf"(?:(?P<yes>{yes})|{no})"
        location = rf"(?:{LOCATED})?" if field == "gate_open" else ""
        for pattern in (obj + location + STATE + value, value + r"的" + obj):
            for match in re.finditer(pattern, text):
                yield field, match["yes"] is not None, match[0]


def parse_scene(source_text, seed=42):
    """返回可序列化的地图字典。明确冲突或超出模板时抛出 ValueError。"""
    if type(seed) is not int or not 0 <= seed <= 2**31 - 1:
        raise ValueError("seed 必须为 0 到 2147483647 的整数")
    text = unicodedata.normalize("NFKC", source_text).lower()
    text = re.sub(r"[^\S\n]+", "", text)
    if not re.search(r"雾渡桥|石桥|桥面|桥头|桥长|桥宽|一座桥|过河桥", text):
        raise ValueError("只支持雾渡桥模板，请描述一座东西向石桥")
    unsupported = (r"[两二三四五2-9]座(?:石)?桥|[两二2]道闸门|南北(?:向|走向|两岸)|"
                   r"(?:东[、和]?西|两)(?:桥头|岸)(?:均|各|都)?有(?:一道)?闸门|"
                   r"(?:没有|不存在|无|不设)(?:任何|下层)?(?:石桥|桥|闸门|木?栈道|石阶|岗亭)|"
                   r"吊桥|木桥|断桥|吊索桥")
    conflict = re.search(unsupported, text)
    if conflict:
        raise ValueError(f"雾渡桥模板不支持“{conflict[0]}”，请使用单座东西向石桥及两岸石阶")

    values = DEFAULTS.copy()
    sources = {key: {"kind": "default", "evidence": []} for key in DEFAULTS}

    def record(key, value, evidence):
        entry = sources[key]
        if entry["evidence"] and values[key] != value:
            raise ValueError(f"{LABELS[key]}冲突，“{entry['evidence'][0]}”与“{evidence}”不一致")
        values[key] = value
        entry["kind"] = "text"
        entry["evidence"].append(evidence)

    for key, match in dimensions(text):
        unit = match["unit"]
        if not unit:
            raise ValueError(f"“{match[0]}”缺少单位或单位不支持，请注明英尺或米")
        factor = 1 if unit in ("米", "公尺", "m") else FEET
        meters = round(number(match["number"]) * factor, 6)
        low, high = LIMITS[key]
        if not low <= meters <= high:
            raise ValueError(f"{LABELS[key]}“{match[0]}”超出模板范围 {low}–{high} 米")
        record(key, meters, match[0])
    for field, value, evidence in features(text):
        record(field, value, evidence)
    return {
        "version": 1, "name": "雾渡桥", "seed": seed, **values, "unit": "m",
        "source_text": source_text, "sources": sources,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?", type=Path, default=EXAMPLE, help="UTF-8 场景说明")
    parser.add_argument("-o", "--output", type=Path, default=OUTPUT, help="输出的地图 JSON")
    parser.add_argument("--seed", type=int, default=42, help="场景装饰随机种子，默认 42")
    args = parser.parse_args(argv)
    target = args.output
    try:
        if args.source.resolve() == target.resolve():
            raise ValueError("输入和输出不能是同一个文件")
        scene = parse_scene(args.source.read_text(encoding="utf-8-sig"), args.seed)
        payload = json.dumps(scene, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
        target.parent.mkdir(parents=True, exist_ok=True)
        # 验证通过后一次替换，避免引擎读到写了一半的地图。
        tmp = NamedTemporaryFile(dir=target.parent, delete=False)
        path = Path(tmp.name)
        try:
            with tmp:
                tmp.write(payload.encode("utf-8"))
            path.replace(target)
        finally:
            path.unlink(missing_ok=True)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))

    print(f"已生成 {target}（米）")
    for field, label in LABELS.items():
        evidence = "、".join(scene["sources"][field]["evidence"]) or "模板默认值"
        print(f"  {label} {scene[field]}（{evidence}）")
    print(f"  随机种子 {scene['seed']}")


if __name__ == "__main__":
    main()
