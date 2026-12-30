#!/usr/bin/env python3
"""Assemble a self-contained, local comparison from verified responses only."""
import json
from voice_lab import LAB, ROOT, GROUPS, cases, generate, voice, read
from voice_replay import episode

NAMES = {"A":"原主持", "B":"听口气", "C":"人物意愿", "D":"复听改稿", "E":"综合稿", "F":"接着这一幕演"}
TITLES = {
    "street": ["你可是幽灵啊", "我保护你", "走嘛", "是我吓着你了", "知道了"],
    "dev": ["你可是幽灵啊", "到底哪个弟弟", "纠缠不休", "道歉以后", "老船友拌嘴", "母亲的鞋带",
            "救生船往哪开", "改问谁能盖章", "酒馆里的暗号", "道别之后", "先别开柜子", "圣火术落空"],
    "final": ["借不到的马", "改用篷车", "火油在哪间", "师父的钟绳", "老祖宗在哪儿", "同名的卫兵",
              "桌外的公主", "故人的笔迹", "雨夜解缆", "身后的危险", "迟到的眼睛", "听门失败"],
    "long": ["钟表匠的袖口", "不断加价", "伙夫的小调", "叫伙计开门", "弟弟的决定",
             "巡夜人来了", "我打开院门", "换个办法找狗"],
}

def shown(record):
    for op in json.loads(record["ops_json"]):
        if op["op"] == "play":
            command=op["command"]
            return "〔工具调用〕"+command["verb"]+" · "+command.get("target","")
    return record["reply"]


def build(folder=LAB/"results"):
    data=dict(names=NAMES,titles=TITLES,skills={k:voice(k) for k in NAMES})
    street=read(LAB/"street.json")
    data["street"]=dict(**street,replies={k:episode(k,folder) for k in NAMES})
    for group in GROUPS:
        rows=cases(group)
        assert len(rows)==len(TITLES[group])
        data[group]=dict(scenes=list(rows.values()),replies=[
            {k:[shown(v[i]) for i in rows] for k in NAMES
             for v in [generate(group,run,k,folder,False)]} for run in (1,2)])
    # Never treat player words or model output as executable markup.
    payload=json.dumps(data,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    return (LAB/"reader.html").read_text(encoding="utf8").replace("/*DATA*/",payload)


if __name__=="__main__":
    path=ROOT/"docs"/"voice-comparison.html"
    path.write_text(build(),encoding="utf8")
    print(path)
