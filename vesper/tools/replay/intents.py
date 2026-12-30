"""Map a natural-language suggestion to a visible, cancellable player decision.

The model can choose one normal player action. Its arguments are rebuilt from a
small vocabulary and actual visible targets. Only Game.act can execute it.
"""
from copy import deepcopy
from .catalog import ABILITIES
from server.primitives import require, ident, point, in_room

BASE={
    "move":"走到","approach":"靠近","inspect":"细看","gaze":"原地观察","open":"打开","close":"关上",
    "enter":"通过","take":"拿取","use":"使用","give":"交给同伴","equip":"手持","unequip":"收好",
    "drop":"放下","douse":"泼水灭火","ignite":"点燃","light":"切换光亮术","shield":"切换盾牌",
    "custom":"互动","cloud":"施放云雾术","dismiss":"结束专注"
}
ACTIONS={**BASE,**{k:v[0] for k,v in ABILITIES.items()}}
NO_TARGET={"light","shield","second","stand","dodge","dash","disengage","move","unequip","cloud","dismiss"}
HELD={"drop","give","equip"}

def prompt_proposal(game,p,cmd):
    game.eligible(p)
    verb=cmd["verb"]
    require(verb in ACTIONS,"请改为单一玩家动作")
    clean={"verb":verb}
    label=ACTIONS[verb]
    notes=[]
    view=game.view(p["id"])
    if verb in ABILITIES:
        require(verb in view["me"]["abilities"],"角色没有这种能力")
        name,feet,cost,_=view["me"]["abilities"][verb]
        label=name
        notes.append(cost)
    if verb not in NO_TARGET:
        key=ident(cmd["target"])
        held=any(e["id"]==key for e in game.bag(p["id"]))
        thing=game.get(p,key,held)
        if verb in HELD:
            require(held,"这件物品不在手边")
        elif verb not in ("use","custom"):
            require(not held,"请选择场景目标")
        if verb=="custom":
            spec=thing.get("commands",{}).get(ident(cmd["key"]))
            require(spec and game.permitted(p,spec,thing),"这个操作还不可用")
            clean["key"]=cmd["key"]
            label=spec["label"]
        elif verb in ABILITIES:
            require(any(e["id"]==key and e["feet"]<=feet for e in view["here"]) and game.clear(p,thing),
                    "目标超出范围或无法看见")
            require(thing["kind"]=="player" if verb in ("heal","aid") else "attack" in game.acts(p,thing),
                    "请选择合适的目标")
        else:
            require(verb in game.acts(p,thing),"这个操作还不可用")
        label+="「"+thing["name"]+"」"
        clean["target"]=key
        if verb=="give" or (cmd.get("to") and verb=="use"):
            who=game.get(p,cmd["to"])
            require(who["kind"]=="player","请选择一位队员")
            clean["to"]=who["id"]
            label+=" → "+who["name"]
    if verb in ("move","cloud"):
        clean["at"]=point(cmd["at"])
        require(in_room(game.rooms[p["room"]],clean["at"]),"坐标越界")
        if verb=="cloud":
            require("cloud" in p.get("areas",[]),"你不会这项区域法术")
            clean["confirm"]=True
            notes.append("一环 · 半径 20 尺 · 专注")
        label+="第 %d 列、第 %d 行"%(clean["at"][0]+1,clean["at"][1]+1)
    if verb in ("move","approach"):
        route=game.preview(p["id"],clean)
        require(route["ok"],"移动力不足")
        notes.append(str(route["cost"])+" 尺")
        if route["danger"]:
            notes.append("有借机风险")
    if verb=="enter" and game.active_fight(p):
        notes.append("离开战场，可能遭受借机攻击")
    if verb=="ignite":
        notes.append("有蔓延风险")
    if verb=="unequip":
        require(p["equip"],"右手空着")
        label+=game.things[p["equip"]]["name"]
    if verb in ("attack","shoot","flame","bolt","spark","missile","custom","move","approach","enter","ignite"):
        clean["confirm"]=True
    label="确认"+label+("   ·   "+"   ·   ".join(notes) if notes else "")+"？"
    return clean,label

def scene_stamp(game,p,cmd):
    # Only the pieces that determine the declared intent. Free chat, unrelated
    # journal traffic and other seats' views must not stale a valid confirmation.
    ticket=game.view(p["id"])
    target=cmd.get("target")
    objects=[e for e in ticket["here"] if e["id"] in (target,cmd.get("to"))]
    return deepcopy(dict(room=p["room"],me=ticket["me"],bag=ticket["bag"],targets=objects,turn=ticket["active"]))
