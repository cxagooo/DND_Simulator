"""复核已保存的 DM 盲评或重建试验输入，不调用模型，不接触存档。"""
import argparse
import json
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent
ORDERS = {1: "PGUKRVDF", 2: "VFGRDKPU", 3: "HLNTZ"}
ARMS = {1: "ABCDEF", 2: "ABCDEF", 3: "ADEF"}
CHECKS = {"F1": {1: ORDERS[1], 2: ORDERS[2]},
          "F2": {1: "PGUKRVDFTLHZ", 2: "VFGRDKPUZHLT"}}


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def prompt(variant, batch):
    """历史试验保持原提示。live 使用当前项目的主持 Skill。"""
    data = load("prompts.json")
    cases = {case["id"]: case for case in load("scenes.json")}
    if variant == "live":
        text = (ROOT.parents[1] / "skills/dnd-dm/SKILL.md").read_text(encoding="utf-8")
    else:
        parts = ["before"]
        if variant in "BDE":
            parts.append("motive")
        if variant == "F":
            parts.append("branch")
        if variant in CHECKS:
            parts.append(variant)
        parts.extend(["common", "old_example" if variant in "AC" else "short_example", "after"])
        text = "".join("".join(data[k]) for k in parts)
    text += "\n---\n\n# 本次分立片段\n"
    for key in CHECKS.get(variant, ORDERS)[batch]:
        case = cases[key]
        text += f"\n## {key}\n{case['scene']}\n{case['event']}\n"
        if variant == "E":
            text += "当事人此刻　" + case["now"] + "\n"
        if variant in "CDE":
            hint = data["phase" if variant == "E" else "brief"].get(case["phase"])
            if hint:
                text += "当场主持提示　" + hint + "\n"
    return text


def read_responses():
    with (ROOT / "responses.jsonl").open(encoding="utf-8") as f:
        rows = [json.loads(line) for line in f]
    expected = {(b, k, v) for b in ORDERS for k in ORDERS[b] for v in ARMS[b]}
    expected.update((b, k, v) for v, batches in CHECKS.items()
                    for b, order in batches.items() for k in order)
    assert len(rows) == len(expected)
    assert {(r["batch"], r["scene"], r["variant"]) for r in rows} == expected
    for r in rows:
        assert r["reply"].strip() and len(r["rank"]) == 2
        rated = r["variant"] in "ABCDE" and r["batch"] <= 2
        assert len(r["ratings"]) == (2 if rated else 0)
        if r["variant"] in CHECKS:
            assert r["rank"] == [None, None]
        for flag, *scores in r["ratings"]:
            assert flag in (0, 1) and len(scores) == 3 and all(0 <= x <= 2 for x in scores)
    compared = [r for r in rows if r["variant"] not in CHECKS]
    for batch, order in ORDERS.items():
        for scene in order:
            block = [r for r in compared if r["batch"] == batch and r["scene"] == scene]
            for j in (0, 1):
                ranks = [r["rank"][j] for r in block]
                if scene in "DF":
                    assert all(v is None for v in ranks)
                else:
                    assert sorted(ranks) == [0] * (len(block) - 2) + [1, 2]
    return rows


def report(rows):
    print("版本  第一阶段均分   原场景首选/前二  新场景首选/前二")
    for name in ARMS[1]:
        group = [r for r in rows if r["variant"] == name and r["scene"] not in "DF"]
        scores = [0 if flag else sum(values) for r in group for flag, *values in r["ratings"]]
        results = [f"{mean(scores):.3f}" if scores else "—"]
        for extra in (False, True):
            ranks = [v for r in group if (r["batch"] == 3) == extra for v in r["rank"]]
            results.append(f"{ranks.count(1)}/{sum(bool(v) for v in ranks)}" if ranks else "—")
        print(name, *results, sep="     ")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--prompt", choices=[*ARMS[1], *CHECKS, "live"], help="输出独立试验输入")
    actions.add_argument("--scene", choices=[c["id"] for c in load("scenes.json")], help="查看各版原文")
    parser.add_argument("--batch", type=int, choices=ORDERS, default=1)
    args = parser.parse_args()
    if args.prompt:
        allowed = [*ARMS[args.batch], "live"] + [v for v in CHECKS if args.batch in CHECKS[v]]
        if args.prompt not in allowed:
            parser.error("该组没有参加这一轮")
        print(prompt(args.prompt, args.batch), end="")
    elif args.scene:
        for row in read_responses():
            if row["scene"] == args.scene:
                print(f"第{row['batch']}批 · {row['variant']}\n{row['reply']}\n")
    else:
        report(read_responses())


if __name__ == "__main__":
    main()
