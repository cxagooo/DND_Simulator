"""The player transcript, character sheets and the DM's private notes.

The DM keeps a separate audit trail for dice, animations and resuming a game.
Only speech goes on the page. Both player views and exports use this projection.
"""
import json
import os
from pathlib import Path
import tempfile
from .world import fields
from . import bonuses, equipment
from .layout import add, state_geometry


def speech(event):
    if event.get("internal") or event["to"]==["gm"]:
        return None
    kind=event["kind"]
    # Also import genuine speech from the earlier table format.
    if kind in ("player","say","question","team") and "actor" in event:
        if kind=="question" and event["text"].startswith("等待主持裁定 · "):
            return None
        return "player"
    if kind in ("dm","story"):
        return "dm"
    return None


def transcript(events,things,pid=None):
    for event in events:
        if event.get("forward_of") and not pid:
            continue  # the host's complete journal already has the original
        if pid and pid not in event["to"]:
            continue
        role=speech(event)
        if not role:
            continue
        line=fields(event,"n t text shared_by shared_name")
        line["speaker"]=role
        if role=="player":
            line["name"]=event.get("name") or things.get(event.get("actor"),{}).get("name","玩家")
        yield line


def roster(world):
    """Private travelling manifest. Preserve ownership instead of guessing a fate."""
    keys=world.get("meta",{}).get("roster",[])
    return {key:fields(world["things"][key],
                       "name room at inside owner parent hp maximum effects resources removed dead count")
            for key in keys if key in world["things"]}


def resources(world):
    players={}
    levels,origins,_=state_geometry(world)
    for pid in world["players"]:
        p=world["things"][pid]
        card=fields(p,"name role level room at hp maximum base ac slots slot_max hd hd_left wrath wrath_max "
                      "arrows second equip worn armor weapon shield effects prone stable dead saves turn "
                      "speed talents spells cantrips areas hit damage dc init con resources abilities "
                      "attributes saving_throws trained expertise proficiency passive xp spell_attack ammo_label companion")
        card["loadout"]=equipment.equipped(p,world["things"])
        card["bonuses"]=bonuses.rows(world,p,card["loadout"])
        if p.get("companion") in world["things"]:
            card["companion_state"]=fields(world["things"][p["companion"]],"name hp maximum ac resources removed")
        card.update(map_at=add(origins[p["room"]],p["at"]),map_level=levels[p["room"]])
        card["notes"]=world.get("pages",{}).get(pid,{})
        card["bag"]=[fields(e,"id name count empty tag use lit") for e in world["things"].values()
                     if e.get("owner")==pid and not e.get("removed")]
        players[pid]=card
    record=dict(rev=world["rev"],title=world["title"],clock=world["clock"],players=players,trackers=world["fights"])
    if tracked:=roster(world):
        record["roster"]=tracked
    return record


def write_atomic(path,content):
    # Never truncate a user's existing file by following a symlink.
    with tempfile.NamedTemporaryFile("w",dir=path.parent,encoding="utf-8",delete=False) as fp:
        tmp=Path(fp.name)
        try:
            fp.write(content)
            fp.flush()
            os.fsync(fp.fileno())
        except Exception:
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp,path)
    finally:
        tmp.unlink(missing_ok=True)


def publish(db,directory):
    """Called with a SQLite writer lock, after commit. Always regenerate from the
    latest snapshot, including dialogue older than the window kept for Godot."""
    state=json.loads(db.execute("SELECT data FROM snapshot").fetchone()[0])
    rows=(json.loads(row[0]) for row in db.execute("SELECT data FROM journal ORDER BY n"))
    body=[f"# {state['title']} · 团志\n",f"<!-- rev {state['rev']} -->\n"]
    for line in transcript(rows,state["things"]):
        label="玩家 · "+line["name"] if line["speaker"]=="player" else "DM"
        body.append(f"**{label}**\n\n{line['text']}\n")
    write_atomic(directory/"journal.md","\n".join(body))
    cards=resources(state)
    write_atomic(directory/"resources.json",json.dumps(cards,ensure_ascii=False,indent=2)+"\n")
    pages=state.get("pages",{})
    def notebook(title,notes):
        return "\n".join([f"# {title}\n",f"<!-- rev {state['rev']} -->\n",
                          *(f"## {k}\n\n{v}\n" for k,v in notes.items())])
    write_atomic(directory/"dm-notes.md",notebook("DM 笔记",pages.get("gm",{})))
    for pid,card in cards["players"].items():
        stats=f"{card['name']} · {card['role']} {card['level']} 级"
        text=notebook(stats,card["notes"])
        text+="\n## 当前属性和行囊\n\n```json\n"+json.dumps({k:v for k,v in card.items() if k!="notes"},
                                                        ensure_ascii=False,indent=2)+"\n```\n"
        write_atomic(directory/f"character-{pid}.md",text)
