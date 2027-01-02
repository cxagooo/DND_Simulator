"""Explain recorded totals from disclosed card data. Never solve for a missing bonus."""
from functools import lru_cache
import json
from pathlib import Path
import re

SKILLS = {
    "力量":"运动", "敏捷":"体操 巧手 隐匿", "体质":"",
    "智力":"奥秘 历史 调查 自然 宗教", "感知":"驯兽 洞悉 医药 察觉 求生",
    "魅力":"欺瞒 威吓 表演 游说",
}
SKILL_ABILITY = {skill:ability for ability,skills in SKILLS.items() for skill in skills.split()}


@lru_cache(maxsize=1)
def road_profiles():
    # Earlier tables saved the same cards without their source annotations.
    path = Path(__file__).resolve().parents[1]/"modules"/"black_road.json"
    if not path.is_file():
        return []
    return json.loads(path.read_text(encoding="utf-8"))["roles"]


def profile(world,p):
    if "source_profile" in p:
        return p["source_profile"]
    if world.get("origin")=="black_road":
        for template in road_profiles():
            if all(p.get(k)==template.get(k) for k in ("portrait","role","attributes","level")):
                return template.get("source_profile",{})
    return {}


def rows(world,p,slots):
    result = []
    rules = profile(world,p)
    attributes = p.get("attributes",{})
    mods = {key:(int(score)-10)//2 for key,score in attributes.items()}
    prof = p.get("proficiency")
    known = p.get("known_sources",{})
    worn = {k:world["things"][k]["name"] for k in slots.values() if k in world["things"]}

    def add(group,key,label,total,parts=None,*,signed=False,display=None,partial=False):
        # Template breakdowns are complete formulae. A different total invalidates
        # the formula. Explicit seat disclosures may be partial, including zero.
        if not parts or (not partial and sum(parts.values())!=total):
            parts = {}
        if key in known:
            parts = {}
            for name,n in known[key].items():
                if name.startswith("@"):
                    if name[1:] not in worn:
                        continue
                    name = worn[name[1:]]
                parts[name] = parts.get(name,0)+n
        value = display or (f"{int(total):+d}" if signed else str(total))
        result.append(dict(group=group,key=key,label=label,value=value,parts=parts))

    def check(ability,trained=False,expert=False):
        if ability not in mods or (trained or expert) and prof is None:
            return {}
        parts = {ability:mods[ability]}
        if trained:
            parts["熟练"] = prof
        if expert:
            parts["专精"] = prof
        return parts

    ac = {}
    armor = rules.get("armor")
    if ((armor and worn.get(slots.get("body"))==armor) or
            (rules.get("unarmored") and not slots.get("body"))):
        ac.update(rules["ac"])
        if "敏捷" in ac and "敏捷" in mods:
            ac["敏捷"] = min(mods["敏捷"],rules.get("dex_cap",mods["敏捷"]))
        if rules.get("shield") and worn.get(slots.get("off"))==rules["shield"]:
            ac[rules["shield"]] = 2
    # The original Death House cards give only the shield component, not
    # the base AC or its contributors.
    shield_only = world.get("origin")=="death_house" and p.get("shield") and not ac
    add("战斗","ac","护甲等级",p["ac"],{"持盾":2} if shield_only else ac,partial=shield_only)
    attack = rules.get("attack") if p["weapon"]==rules.get("weapon") else None
    hit = check(attack,True)
    damage = check(attack)
    if hit and rules.get("enhancement"):
        hit["武器附魔"] = damage["武器附魔"] = rules["enhancement"]
    add("战斗","hit",p["weapon"]+"命中",p["hit"],hit,signed=True)
    expr = re.fullmatch(r"\d+[dD]\d+([+-]\d+)?",str(p["damage"]))
    add("战斗","damage","武器伤害",int(expr[1] or 0) if expr else None,damage,display=str(p["damage"]))
    add("战斗","init","先攻",p["init"],check("敏捷"),signed=True)
    if "spell_attack" in p:
        magic = check(rules.get("spell"),True)
        add("战斗","spell_attack","法术攻击",p["spell_attack"],magic,signed=True)
        add("战斗","dc","法术豁免 DC",p["dc"],{"基础":8,**magic} if magic else {})
    else:
        add("战斗","dc","豁免难度",p["dc"])
    if "passive" in p:
        parts = {"基础":10,"察觉":p["talents"]["察觉"]} if "察觉" in p["talents"] else {}
        add("战斗","passive","被动察觉",p["passive"],parts)
    add("战斗","speed","速度",p["speed"],display=f'{p["speed"]} 尺')
    add("战斗","maximum","生命上限",p["maximum"])
    for name,score in attributes.items():
        add("属性",name,name,score,rules.get("scores",{}).get(name),display=f"{score}（{mods[name]:+d}）")
    for name,n in p.get("saving_throws",{"体质":p["con"]}).items():
        add("豁免",name+"豁免",name+"豁免",n,check(name,name in rules.get("saves",[])),signed=True)
    for name,n in p["talents"].items():
        parts = check(SKILL_ABILITY.get(name),name in p.get("trained",[]),name in p.get("expertise",[]))
        add("技能",name,name,n,parts,signed=True)
    return result
