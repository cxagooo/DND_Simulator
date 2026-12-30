"""Old armor costs and restrictions for archived scenarios only."""
from server.appearance import changes as visual,remove_armor
from server.primitives import require,integer,distance

def changes(g,k,o,e,key,to):
    if k in ("design","visual"):
        return visual(g,k,o,e,key,to)
    wearer=g.player(to)
    g.eligible(wearer)
    require(not g.active_fight(wearer),"请在脱离战斗后穿脱护甲")
    if k=="fit":
        require(not wearer.get("armor"),"已有护甲，请先脱下")
        require(e["kind"] in ("prop","item") and not e.get("inside") and not e.get("parent")
                and not e.get("pair") and not e.get("fire"),"无法穿戴这个物件")
        if e.get("owner")!=to:
            require(e.get("room")==wearer["room"] and distance(e,wearer["at"])<=5
                    and g.visible(wearer,e) and g.clear(wearer,e),"请先靠近可接触的护甲")
        require(not any(v.get("parent")==key and not v.get("removed") for v in g.things.values()),
                "先处理仍挂在上面的物件")
        require(e is not wearer and not e.get("dead"),"不能穿戴此目标")
        design=o.get("design")
        require(not design or design in g.s.get("designs",{}),"未注册穿戴造型")
        e.update(kind="item",portable=True,use="armor",armor_ac=integer(o["ac"],0,30),costume=design)
        g._carry(e,wearer)
    require(e.get("owner")==to and e.get("use")=="armor","这件护甲不在本人的行囊")
    toggle(g,wearer,e,seconds=integer(o.get("seconds",0),0,3600))

def toggle(g,p,e,seconds=None):
    g.eligible(p)
    require(not g.active_fight(p) and e.get("owner")==p["id"],"请在战斗外穿脱自己的护甲")
    if p.get("armor")==e["id"]:
        remove_armor(p)
        action="脱下"
        default=300
    else:
        require(not p.get("armor"),"先脱下当前护甲")
        default=600
        action="穿上"
        new_ac=e["armor_ac"]+(2 if p.get("shield") else 0)
        p["armor_adjustment"]=new_ac-p["ac"]
        p["ac"]=new_ac
        p["armor"]=e["id"]
        if e.get("costume"):
            p.setdefault("layers",{})["costume"]=e["costume"]
    g.advance(default if seconds is None else seconds)
    g.log(p["name"]+action+e["name"]+"。",p["room"],"world",actor=p["id"])
