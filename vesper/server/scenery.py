"""A declarative mesh vocabulary for live set dressing. No file or script URLs."""
import re
from .catalog import MODELS
from .primitives import require, integer, string

PARTS={
    "mesh":"at, vertices:ordered [x,y,z] triples, each 3 vertices form a triangle (double sided)",
    "box":"at, size:[width,height,depth]",
    "ball":"at, size:[width,height,depth]",
    "cylinder":"at, size:[width,height,depth], taper?:0..1",
    "rod":"at, end:[x,y,z], radius",
    "light":"at, energy, radius",
    "model":"at, model, scale?, skin?",
    "picture":"at, image:basename, size:[width,height,depth]",
}
def number(n,lo,hi):
    require(type(n) in (int,float) and lo<=n<=hi,"局部尺寸超出范围")

def vector(v,lo,hi):
    require(isinstance(v,list) and len(v)==3,"局部坐标应为 [x,y,z]")
    for n in v:
        number(n,lo,hi)

def color(c):
    require(isinstance(c,str) and re.fullmatch("[A-Fa-f0-9]{6}",c),"颜色使用六位 RGB")

def validate_parts(parts):
    require(isinstance(parts,list) and 1<=len(parts)<=160,"组合造型需要 1 至 160 个部件")
    for part in parts:
        k=part["shape"]
        require(k in PARTS,"没有这种几何体")
        vector(part["at"],-12,12)
        vector(part.get("rotate",[0,0,0]),-360,360)
        if k=="mesh":
            verts=part["vertices"]
            require(isinstance(verts,list) and len(verts)>=3 and len(verts)%3==0,"每三个顶点构成一片三角面")
            for vertex in verts:
                vector(vertex,-8,8)
            for i in range(0,len(verts),3):
                a,b,c=verts[i:i+3]
                u=[x-y for x,y in zip(b,a)]
                v=[x-y for x,y in zip(c,a)]
                require(any(abs(u[j]*v[j-1]-u[j-1]*v[j])>1e-9 for j in range(3)),"不能使用零面积面片")
        color(part.get("color","ffffff"))
        require(part.get("material","plain") in ("plain","metal","wood","glow"),"不支持这种材质")
        if k in ("box","ball","cylinder","picture"):
            vector(part["size"],.001,12)
            number(part.get("taper",1),0,1)
        if k=="rod":
            vector(part["end"],-12,12)
            number(part["radius"],.001,4.)
        elif k=="model":
            require(part["model"] in MODELS and part["model"]!="assembly","不允许递归组合")
            number(part.get("scale",1),.05,6)
        elif k=="picture":
            require(re.fullmatch("[a-zA-Z0-9_-]{1,60}",part["image"]),"画布仅允许本地 art 下的 PNG 名称")
        elif k=="light":
            number(part["energy"],0,5)
            number(part["radius"],.05,10)
    require(sum(len(p["vertices"]) for p in parts if p["shape"]=="mesh")<=3000,"造型顶点超过 3000 个")
    require(sum(p["shape"]=="light" for p in parts)<=3 and sum(p["shape"]=="model" for p in parts)<=14,
            "一次组合最多 3 盏灯和 14 个整件模型")

def validate_land(room):
    """Outdoor boards may specify a linear cross-section at row boundaries."""
    land=room.get("terrain",{}).get("land")
    if land is None:
        return
    require(isinstance(land,dict),"地貌需要字段表")
    for key in ("colors","road_colors"):
        palette=land.get(key,land.get("colors"))
        require(isinstance(palette,list) and 1<=len(palette)<=16,"地表需要 1 至 16 个色号")
        for tint in palette:
            color(tint)
    w,h=room["size"]
    if "road" in land:
        a,b=land["road"]
        integer(a,0,w-1)
        integer(b,a+1,w)
    if "profile" in land:
        heights=land["profile"]
        require(isinstance(heights,list) and len(heights)==h+1,"需要每行两端的标高，相邻行共享边界")
        for y in heights:
            number(y,0,30)
    number(land.get("skyline",3),1,40)
    number(land.get("pitch",38),18,83)
    require(land.get("up","N") in ("N","E","S","W"),"请指定图纸上方的方位")

def elevation(room,at):
    terrain=room.get("terrain",{})
    profile=terrain.get("land",{}).get("profile")
    x,z=at
    height=(profile[z]+profile[z+1])/2 if profile else 0
    for p in terrain.get("platforms",[]):
        if all(a<=i<a+n for a,i,n in zip(p["at"],(x,z),p["size"])):
            height=max(height,p["height"])
    return height

def validate_art(e):
    if "pick_box" in e:
        vector(e["pick_box"]["at"],-16,16)
        vector(e["pick_box"]["size"],.001,32)
    if e["model"]=="assembly" and not e.get("layers"):
        validate_parts(e.get("parts",[]))
    elif "parts" in e:
        validate_parts(e["parts"])
    if "scale" in e:
        number(e["scale"],.05,6)
    if "wall" in e:
        require(e["wall"] in ("N","E","S","W"),"墙面朝向无效")
    if "yaw" in e:
        number(e["yaw"],-360,360)
    if "offset" in e:
        vector(e["offset"],-8,8)
    if "hue" in e:
        color(e["hue"])
    if "skin" in e:
        string(e["skin"],40)
    if "size" in e:
        require(len(e["size"])==2,"占地尺寸需要宽、深")
        for side in e["size"]:
            integer(side,1,20)
    for rule in e.get("clues",[]):
        string(rule["key"],80)
        integer(rule["dc"],1,80)
        integer(rule.get("range",5),5,30)
        string(rule["text"],1400)
        if "close_parts" in rule:
            validate_parts(rule["close_parts"])
