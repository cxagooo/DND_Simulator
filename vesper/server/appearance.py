"""Declarative, hot-reloadable costume and animation components for both renderers."""
from copy import deepcopy
from .primitives import ident,require,integer,string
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
            integer(obj.get("armor_adjustment",0),-10**6,10**6)
        if obj.get("use")=="armor":
            require(obj["kind"]=="item","护甲必须是物品")
            integer(obj["armor_ac"],-999,999)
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
    if k=="fit":
        require(key not in g.players and not e.get("pair"),"请选择独立物件")
        g.detach_location(e)
        e.update(kind="item",owner=to,portable=True,use="armor",
                 armor_ac=integer(o["ac"],-999,999),costume=o.get("design"))
    require(e.get("owner")==to and e.get("use")=="armor","该护甲未归此人所有")
    taking_off=k=="toggle_armor" and wearer.get("armor")==key
    if wearer.get("armor"):
        remove_armor(wearer)
    if not taking_off:
        # The supplied AC is final. No implied shield bonus or time cost.
        wearer["armor_adjustment"]=e["armor_ac"]-wearer["ac"]
        wearer["ac"]=e["armor_ac"]
        wearer["armor"]=key
        if e.get("costume"):
            wearer.setdefault("layers",{})["costume"]=e["costume"]
    g.s["clock"]+=integer(o.get("seconds",0),0,10**9)


def remove_armor(p,*,adjust_ac=True):
    delta=p.pop("armor_adjustment",0)
    if adjust_ac:
        p["ac"]-=delta
    p.pop("armor",None)
    p.get("layers",{}).pop("costume",None)
