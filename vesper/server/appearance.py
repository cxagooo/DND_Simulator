"""Declarative, hot-reloadable costume and animation components for both renderers."""
from copy import deepcopy
from .primitives import ident,require,integer,distance,string
from .scenery import number,vector,validate_parts

ALLOWED={"shape","at","size","end","radius","rotate","material","color","taper","energy","skin","model","image","scale","vertices"}

def validate_tracks(tracks):
    require(isinstance(tracks,list) and 1<=len(tracks)<=12,"每件造型有 1 至 12 组部件")
    combined=[]
    for group in tracks:
        require(isinstance(group,dict) and set(group)<={"parts","period","poses","phase"},"未知造型字段")
        parts=group["parts"]
        require(isinstance(parts,list) and parts,"每组至少一件")
        for part in parts:
            require(isinstance(part,dict) and set(part)<=ALLOWED,"只能使用几何字段")
            if "skin" in part:
                string(part["skin"],40)
            if part.get("shape")=="picture":
                require(part["image"] in ("ancestor","family","rug","faces"),"图片不在本地公开图集中")
            if "size" in part:
                vector(part["size"],.001,12)
        combined.extend(parts)
        poses=group.get("poses",[{}])
        require(isinstance(poses,list) and 1<=len(poses)<=24,"关键帧数超限")
        number(group.get("period",2),.4,300)
        number(group.get("phase",0),0,1)
        for pose in poses:
            require(isinstance(pose,dict) and set(pose)<={"at","rotate","scale"},"只能调整位置、角度与缩放")
            vector(pose.get("at",[0,0,0]),-8,8)
            vector(pose.get("rotate",[0,0,0]),-720,720)
            number(pose.get("scale",1),.01,6)
    validate_parts(combined)

def validate_designs(s):
    designs=s.get("designs",{})
    require(isinstance(designs,dict) and len(designs)<=256,"造型库过大")
    for key,tracks in designs.items():
        ident(key)
        if tracks!=[]:
            validate_tracks(tracks)
    for obj in s["things"].values():
        if obj.get("removed"):
            continue
        layers=obj.get("layers",{})
        require(isinstance(layers,dict) and len(layers)<=6,"最多六个外观层")
        for slot,design in layers.items():
            ident(slot)
            require(design in designs,"造型不存在")
        if obj.get("armor"):
            item=s["things"].get(obj["armor"])
            require(item and not item.get("removed") and item.get("owner")==obj["id"]
                    and item.get("use")=="armor","护甲必须在穿戴者行囊中")
            integer(obj["armor_adjustment"],-30,30)
        if obj.get("use")=="armor":
            require(obj["kind"]=="item","护甲必须是物品")
            integer(obj["armor_ac"],0,30)
            if obj.get("costume"):
                require(obj["costume"] in designs,"未找到护甲造型")

def changes(g,k,o,e,key,to):
    if k=="design":
        name=ident(o["key"])
        tracks=o["tracks"]
        if not (tracks==[] and o.get("pending") is True):
            validate_tracks(tracks)
        store=g.s.setdefault("designs",{})
        require(not store.get(name) or store[name]==tracks or tracks==[],"造型名已使用，另取一个名字")
        if store.get(name) and tracks==[]:
            return
        store[name]=deepcopy(tracks)
        return
    require(e and not e.get("removed"),"外观目标不存在")
    if k=="visual":
        name=ident(o["key"])
        require(name!="costume","costume 为穿戴保留")
        if o["design"] is None:
            e.setdefault("layers",{}).pop(name,None)
        else:
            require(o["design"] in g.s.get("designs",{}),"请先注册造型")
            e.setdefault("layers",{})[name]=ident(o["design"])
        return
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

def remove_armor(p):
    p["ac"]-=p.pop("armor_adjustment",0)
    p.pop("armor",None)
    p.get("layers",{}).pop("costume",None)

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
