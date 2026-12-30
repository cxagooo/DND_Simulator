"""A deterministic, seat-filtered debrief. Never parse events heard by someone else."""
from .world import render_time

def summarize(g,pid,events,after=0):
    p=g.player(pid)
    lines=[]
    encounters=[]
    current=None
    stats=dict(damage_in=0,damage_out=0,recovered=0,checks=0,reported=0,steps=0)
    count=0
    last=after
    def entry(event):
        return {"n":event["n"],"t":event["t"],"text":event["text"],"kind":event["kind"]}
    for ev in events:
        if pid not in ev["to"] or ev["n"]<=after:
            continue
        count+=1
        last=ev["n"]
        kind=ev["kind"]
        mine=ev.get("actor")==pid
        if mine and kind=="move":
            stats["steps"]+=len(ev.get("path",ev.get("map_path",[])))
        if mine and ev.get("dice") and kind=="roll":
            stats["checks"]+=1
            stats["reported"]+=int(ev["dice"].get("source")=="reported")
        if kind=="damage":
            if ev.get("target")==pid or mine and "target" not in ev:
                stats["damage_in"]+=ev.get("amount",0)
            if ev.get("by")==pid:
                stats["damage_out"]+=ev.get("amount",0)
        if mine and kind=="heal":
            stats["recovered"]+=ev.get("amount",0)
        if ev.get("phase")=="begin":
            current=dict(start=ev["t"],end=None,turns=0,events=[])
            encounters.append(current)
        if kind in ("battle","damage","heal","turn") or (kind=="roll" and mine):
            if current is not None:
                if mine and kind=="turn":
                    current["turns"]+=1
                current["events"].append(entry(ev))
            if ev.get("phase")=="end":
                current["end"]=ev["t"]
                current=None
        if kind in ("world","inspect","party","battle","damage","heal") or (kind=="roll" and mine):
            lines.append(entry(ev))
        if ev.get("travel") and mine:
            current=None
    bag=[o["name"]+(f" ×{o['count']}" if o.get("count",1)>1 else "") for o in g.bag(pid)]
    equipped=g.things[p["equip"]]["name"] if p["equip"] else "空手"
    title=g.s["title"]+"  /  "+p["name"]
    status="已阵亡" if p["dead"] else "已稳定" if p["stable"] else "昏迷" if p["effects"].get("unconscious") else "倒地" if p["prone"] else "未标记异常状态"
    brief=[
        f"{title}     {render_time(g.s['clock'])}    {g.rooms[p['room']]['name']} · {status}",
        f"生命 {p['hp']}/{p['maximum']}     法术位 {p['slots']}/{p['slot_max']}     生命骰 {p['hd_left']}d{p['hd']}     右手 · {equipped}",
        f"已记录 {count} 条见闻，行走 {5*stats['steps']} 尺，投骰及个人检定 {stats['checks']} 次，含实体骰 {stats['reported']} 次。",
        f"伤害结算 · 造成 {stats['damage_out']}，受到 {stats['damage_in']}（含溢出），实际治疗 {stats['recovered']}。",
        "到过的地点    "+"  ·  ".join(g.rooms[k]["name"] for k in g.explored(p)),
        "当前行囊    "+("、".join(bag) or "无"),
    ]
    if lines:
        brief.append("最近的行动与结果")
        for ev in lines[-25:]:
            brief.append(render_time(ev["t"])+"    "+ev["text"])
    # A host can request earlier windows through journal; preserve a compact
    # response on long campaigns, with exact sequence numbers for verification.
    for fight in encounters:
        fight["events"]=fight["events"][-50:]
    return dict(title=title,n=last,after=after,event_count=count,stats=stats,
                fights=encounters[-6:],recent=lines[-25:],text="\n\n".join(brief))
