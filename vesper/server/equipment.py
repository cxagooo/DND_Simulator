"""Seat-local equipment. The host records placements, never inferred rule changes."""
from . import appearance
from .primitives import ident, integer, require, string

SLOTS = dict(head="头部", neck="颈部", body="护甲", back="背部", hands="手套", waist="腰部",
             feet="足部", charm="饰品", ring1="戒指一", ring2="戒指二", main="主手", off="副手")
SHIELD = "@shield"  # Old cards may have only a shield marker, with no inventory id.


def preferred(item):
    """A display hint, never an equip restriction or a lookup in private magic data."""
    if item.get("gear_slot") in SLOTS:
        return item["gear_slot"]
    if item.get("model") in ("relic","coin") and any(k in item["name"] for k in ("指环","戒指")):
        return "ring1"
    if item.get("use") == "armor":
        return "body"
    if item.get("use") == "wear":
        return "back"
    return {"armor":"body", "helm":"head", "shield":"off", "relic":"charm", "sword":"main",
            "crossbow":"main", "hammer":"main", "lantern":"main", "brazier":"main"}.get(item.get("model"), "")


def equipped(p, things):
    slots = dict(p.get("gear_slots", {}))
    if p.get("equip"):
        slots["main"] = p["equip"]
    if p.get("worn"):
        worn = things[p["worn"]]
        slot = preferred(worn)
        slots[slot if slot not in ("","main","off") else "back"] = p["worn"]
    if p.get("armor"):
        slots["body"] = p["armor"]
    if p.get("shield") and "off" not in slots:
        shields = [k for k,item in things.items() if item.get("model")=="shield"
                   and item.get("owner")==p["id"] and not item.get("removed") and k not in slots.values()]
        slots["off"] = shields[0] if len(shields)==1 else SHIELD
    # A DM may already have attached a visible miniature (e.g. a hat).
    # Keep it on the board until a ruling explicitly removes it.
    for key,item in things.items():
        if (item.get("parent")!=p["id"] or item.get("kind") not in ("item","prop")
                or item.get("removed") or not p.get("display",{}).get(key,not item.get("hidden") or key in p["known"])):
            continue
        slot = item.get("socket")
        if slot=="hand":
            slot="main"
        if slot in SLOTS:
            slots.setdefault(slot,key)
    return slots


def extras(p, slots, here, bag):
    # The two clients can offer these alongside inventory without duplicating
    # objects in the bag or exposing a hidden attachment.
    options = []
    by_id = {e["id"]:e for e in here}
    for slot,key in slots.items():
        obj = by_id.get(key)
        if obj and obj.get("parent")==p["id"]:
            options.append(dict(id=key,name=obj["name"],model=obj["model"],gear_slot=slot,
                                desc=obj.get("detail",obj["desc"])))
    if slots.get("off")==SHIELD or (p.get("shield_marker") and not any(e["model"]=="shield" for e in bag)):
        options.append(dict(id=SHIELD,name="盾牌",model="shield",gear_slot="off",desc="人物卡上的持盾标记"))
    return options


def validate(p, things):
    extra = p.get("gear_slots", {})
    require(isinstance(extra,dict) and set(extra) <= SLOTS.keys()-{"main"}, "装备部位无效")
    seen = {p.get(k) for k in ("equip","worn","armor")}
    for key in extra.values():
        obj = things.get(ident(key), {})
        require(obj.get("owner")==p["id"] and not obj.get("removed"), "装备引用不在背包内")
        require(key not in seen, "同一物件不能重复穿戴")
        seen.add(key)
    known = p.get("known_sources", {})
    require(isinstance(known,dict) and len(known)<=100, "请按属性登记已知来源")
    for stat, parts in known.items():
        string(stat,48)
        require(isinstance(parts,dict) and len(parts)<=24, "来源需为名称和数值")
        for label, value in parts.items():
            string(label,80)
            integer(value,-10**6,10**6)


def unset(p, slot):
    p.get("gear_slots", {}).pop(slot, None)
    if slot=="back":
        p.get("effects",{}).pop("cloak", None)
    if slot=="off" and "shield" in p:
        p["shield"] = False


def release(p, item, things):
    """Moving or removing an item must not leave a reference on the old card."""
    if p.get("kind")!="player":
        return
    # A legacy fitted costume can temporarily cover an underlying item.
    for slot, key in {**equipped(p, things), **p.get("gear_slots",{})}.items():
        if key==item["id"]:
            unset(p, slot)


def change(g, p, op):
    patch = op.get("slots", {})
    require(isinstance(patch,dict) and patch.keys()<=SLOTS.keys(), "装备部位无效")
    current = equipped(p, g.things)
    patch = {k:v for k,v in patch.items() if current.get(k)!=v}
    attached = {key for key in current.values() if g.things.get(key,{}).get("parent")==p["id"]}
    final = {**current, **patch}
    used = set()
    for slot, key in final.items():
        if key is None:
            continue
        if key==SHIELD and slot=="off" and "shield" in p:
            continue
        item = g.things.get(ident(key), {})
        require((item.get("owner")==p["id"] or key in attached) and not item.get("removed"),
                "只能穿戴本人行囊中的物件或当前可见的随身挂件")
        require(key not in used, "同一物件不能重复穿戴，请同时清空原部位")
        used.add(key)

    if "off" in patch and current.get("off")==SHIELD:
        p["shield_marker"] = True
    # Clear all changed references before setting any, including swaps.
    for slot in patch:
        if current.get(slot) in attached:
            item = g.things[current[slot]]
            g.detach_location(item)
            item["owner"] = p["id"]
        unset(p, slot)
        if slot=="main":
            p["equip"] = ""
        if slot=="body" and p.get("armor"):
            appearance.remove_armor(p, adjust_ac=False)
        if p.get("worn") and (current.get(slot)==p["worn"] or
                              slot=="body" and preferred(g.things[p["worn"]])=="body"):
            p.pop("worn")
    for slot, key in patch.items():
        if key is None:
            continue
        if key==SHIELD:
            p["shield"] = True
            continue
        item = g.things[key]
        if slot=="main":
            p["equip"] = key
        elif slot=="body" and item.get("use")=="armor":
            p["armor"] = key
            if item.get("costume"):
                p.setdefault("layers",{})["costume"] = item["costume"]
        else:
            p.setdefault("gear_slots",{})[slot] = key
            if slot=="back" and item.get("use")=="wear":
                p["effects"]["cloak"] = item.get("hue","211e26")
            if slot=="off" and item.get("model")=="shield":
                p["shield"] = True

    if "sources" in op:
        sources = op["sources"]
        require(isinstance(sources,dict), "请按属性登记已知来源")
        for stat, values in sources.items():
            if values is None:
                p.get("known_sources",{}).pop(stat,None)
            else:
                p.setdefault("known_sources",{})[stat] = values
