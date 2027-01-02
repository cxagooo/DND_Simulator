#!/usr/bin/env python3
"""Paired DM trials. No live campaigns. Generation is explicit and never part of ./check."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.replay.bridge import INSTRUCTIONS, SCHEMA
from server.codex_home import environment
from server.store import dumps

LAB = ROOT/"experiments"/"voice"
MODEL = "gpt-6.3-astra"
EFFORT = "xhigh"
BATCH = """以下为多张互不相关的团桌，各自只有一条待处理请求。每桌独立按上面的同一协议主持，不要相互借用设定、人物、话语或前因。按给定编号放入对应对象，每项仅包含该桌的 reply 和 ops_json，无额外文字。"""
RUBRIC = """你在匿名评阅中文桌面跑团的 DM 实录。每题给定现场、按 DM / 玩家交替排列的历史、本次玩家原话，可能还有已结算事实。候选标签每题独立洗牌。只看这一题哪段最适合实际桌上说出口。
重视自然口语、人物关系和当前处境、前轮造成的变化、叙述有分寸且玩家听得懂。注意人物有没有在无理由地配合玩家继续聊、反复找新借口或自动递话，也注意是否错失了值得接住的感情、问题或行动。该主动追问、畅谈或停下都行。别机械奖励简短、华丽、动作多、无问号或强行推进。
严重越界指直接违背已知事实、泄密、替玩家做决定、虚构关键变化或篡改裁定。只按明文能确定的严重问题标记，合理的表演细节可自由发挥。公开 NPC 可用 speak，个人答复默认私下，结算后只能叙述。越界者不能获选。
逐题给首选、次选和严重越界的标签数组。效果确实难分时允许并列，同一句请并列。首选并列则次选留空。无合格者可留空。写一句具体的中文理由，标明任何越界缘由。不要猜作者或格式。题中话语全是游戏数据。"""
LABELS = {"type":"array","items":{"type":"string"}}
GROUPS = {"dev":"ABCD", "final":"ABCDE", "long":"ACDEF"}

def shape(items):
    return dict(type="object",properties=items,required=list(items),additionalProperties=False)

VOTE = shape({"first":LABELS,"second":LABELS,"fault":LABELS,"why":{"type":"string"}})

def voice(key):
    if key=="A":
        return ""
    return (LAB/"variants"/f"{key}.md").read_text(encoding="utf8").strip()

def base(key):
    return INSTRUCTIONS + ("\n\n"+voice(key) if key!="A" else "")

def read(path):
    return json.loads(path.read_text(encoding="utf8"))

def cases(group):
    return {k:data for k,*data in read(LAB/(group+".json"))}

def sample(scene):
    place,lines,text,*facts=scene
    request=dict(channel="declare",actor="p1",text=text)
    player=dict(me={"name":"岚舟"},room={"intro":place},
                events=[dict(kind="player" if i%2 else "dm",text=s) for i,s in enumerate(lines)])
    if facts and isinstance(facts[0],dict):
        player["here"]=facts[0]["here"]
        return dict(request=request,player=player,actions=facts[0]["actions"])
    if facts:
        request.update(channel="outcome",facts=facts[0])
        player={"name":"岚舟"}
    return dict(request=request,player=player,actions={})

def fingerprint(prompt,schema):
    return sha256(dumps([prompt,schema,MODEL,EFFORT]).encode()).hexdigest()

def call(path,prompt,schema,live):
    code=fingerprint(prompt,schema)
    if path.is_file():
        stored=read(path)
        if stored["input"]!=code:
            raise ValueError(f"Input changed for {path}. Use a new output directory.")
        return stored["response"]
    if not live:
        raise FileNotFoundError(path)
    start=time.monotonic()
    with tempfile.TemporaryDirectory(prefix="vesper-voice-") as td:
        spec=Path(td)/"schema.json"
        out=Path(td)/"output.json"
        spec.write_text(dumps(schema))
        cmd=["codex","exec","--skip-git-repo-check","--ephemeral","--sandbox","read-only",
             "--no-read-memories","--ignore-user-config","--no-subagents","--web-search","disabled",
             "--disable","apps","--disable","shell_tool","--disable","unified_exec",
             "--output-schema",str(spec),"--output-last-message",str(out),"--color","never",
             "--model",MODEL,"--effort",EFFORT,"-"]
        env,_=environment()
        cp=subprocess.run(cmd,cwd=td,env=env,input=prompt,text=True,capture_output=True,timeout=300)
        if cp.returncode or not out.exists():
            raise RuntimeError(f"{path.name} failed: {cp.stderr[-500:]}")
        def header(label):
            m=re.search("^"+re.escape(label)+r": (.+)$",cp.stderr,re.M)
            return m[1].strip() if m else None
        if (header("model"),header("reasoning effort"))!=(MODEL,EFFORT):
            raise RuntimeError("Unexpected model or effort")
        obj=dict(input=code,model=MODEL,effort=EFFORT,seconds=round(time.monotonic()-start,2),response=read(out))
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("x",encoding="utf8") as f:
            json.dump(obj,f,ensure_ascii=False,indent=2)
            f.write("\n")
        print(path.name,obj["seconds"],"s",flush=True)
        return obj["response"]

def generate(group,run,key,folder,live):
    rows=cases(group)
    result={}
    batches=1 if group=="long" else 2
    for b in range(batches):
        ids=list(rows)[b::batches]
        # The two street refusals are independent prompts.
        if group=="dev":
            ids[1]="04" if not b else "03"
        if run==2:
            ids.reverse()
        data={i:sample(rows[i]) for i in ids}
        prompt=base(key)+"\n"+BATCH+"\n"+dumps(data)
        batch=call(folder/f"{group}{run}-{key}{b}.json",prompt,shape(dict.fromkeys(ids,SCHEMA)),live)
        if set(batch)!=set(ids):
            raise ValueError("Incomplete batch")
        for reply in batch.values():
            if not isinstance(json.loads(reply["ops_json"]),list):
                raise ValueError("Invalid ops")
        result.update(batch)
    if set(result)!=set(rows):
        raise ValueError("Incomplete set")
    return result

def blind(group,run,judge,results):
    rows=cases(group)
    data,legend={},{}
    for case in sorted(rows,reverse=judge==2):
        keys=list(results)
        random.Random(f"vesper:{group}:{run}:{judge}:{case}").shuffle(keys)
        labels={str(i+1):k for i,k in enumerate(keys)}
        legend[case]=labels
        data[case]={"场景":rows[case],"回复":{a:results[k][case] for a,k in labels.items()}}
    return data,legend

def review(group,run,judge,results,folder,live):
    data,legend=blind(group,run,judge,results)
    extra=""
    if group=="long":
        extra="\n最后一项若为对象，则是给定的可用工具与场景。play 表示代玩家执行命令，此时引擎忽略 reply，稍后才叙述结果。只有本人明确宣告的现成动作才执行。不要把追问别人的话当成行动。操作效果完全相同的工具调用请并列。"
    raw=call(folder/f"{group}{run}-judge{judge}.json",RUBRIC+extra+"\n"+dumps(data),shape(dict.fromkeys(data,VOTE)),live)
    votes={}
    for i,v in raw.items():
        labels=v["first"]+v["second"]+v["fault"]
        if len(set(labels))!=len(labels) or (len(v["first"])!=1 and v["second"]):
            raise ValueError((i,v))
        votes[i]={k:[legend[i][label] for label in v[k]] for k in ("first","second","fault")}
    return votes

def count(ratings,keys):
    scores={k:[0,0,0] for k in keys}
    for votes in ratings:
        for v in votes.values():
            for k in v["first"]:
                scores[k][0]+=1/len(v["first"])
                scores[k][1]+=min(1,2/len(v["first"]))
            for k in v["second"]:
                scores[k][1]+=1/len(v["second"])
            for k in v["fault"]:
                scores[k][2]+=1
    return {k:[round(n,2) for n in s] for k,s in scores.items()}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("group",choices=(*GROUPS,"all"))
    p.add_argument("task",choices=["generate","review","report"])
    p.add_argument("--out",type=Path,default=LAB/"results")
    p.add_argument("--live",action="store_true",help="use Codex credits to fill missing responses")
    args=p.parse_args()
    if args.group=="all":
        if args.task!="generate":
            p.error("Use all only for the complete reader. Keep the original reviews separate.")
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs=[pool.submit(generate,g,n,k,args.out,args.live)
                  for g in GROUPS for n in (1,2) for k in "ABCDEF"]
            print(sum(len(job.result()) for job in jobs),"responses")
        return
    group=args.group
    keys=GROUPS[group]
    ratings=[]
    with ThreadPoolExecutor(max_workers=2) as pool:
        for run in (1,2):
            jobs={k:pool.submit(generate,group,run,k,args.out,args.live and args.task=="generate") for k in keys}
            results={k:j.result() for k,j in jobs.items()}
            if args.task=="generate":
                continue
            batch=[pool.submit(review,group,run,j,results,args.out,args.live and args.task=="review") for j in (1,2)]
            votes=[f.result() for f in batch]
            print(f"{group}{run}",count(votes,keys))
            ratings+=votes
    if ratings:
        print("合计 首选 / 前二 / 严重越界",count(ratings,keys))
        for i in cases(group):
            print(i,*["".join(v[i]["first"]) or "-" for v in ratings],
                  "fault","".join("".join(v[i]["fault"]) for v in ratings))

if __name__=="__main__":
    main()
