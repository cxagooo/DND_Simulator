"""Limited, seat-specific view through a doorway. No new room visit is recorded."""
from math import ceil
from .primitives import footprint

# Direction of travel into the other room from the far threshold, and yaw.
INWARD={"S":(0,-1,0),"N":(0,1,180),"E":(-1,0,90),"W":(1,0,-90)}
WALL={"N":0,"E":-90,"W":90,"S":180}

def doorway(g,p,door):
    sight=door.get("sight",15)
    if (not sight or not door.get("open") or not door.get("pair") or door["model"] not in ("door","arch")
            or p.get("display",{}).get(door["pair"]) is False):
        return None
    twin=g.things[door["pair"]]
    side=twin.get("wall")
    if side not in INWARD:
        return None
    area=twin["room"]
    if p.get("display",{}).get(area) is False:
        return None
    fx,fz,yaw=INWARD[side]
    x0,z0=twin["at"]
    def local(x,z):
        dx,dz=x-x0,z-z0
        return dx*(-fz)+dz*fx,dx*fx+dz*fz
    def in_cone(dx,depth):
        return 0<depth<=sight/5 and abs(dx)<=depth*.51
    pieces=[]
    for item in g.here(area):
        if (item["kind"]=="door" or not g.visible(dict(p,room=area),item) or item.get("parent") or item.get("inside")
                or (item.get("concealed") and not p.get("display",{}).get(item["id"]))
                or item["model"] in ("rug","house","tree","cobweb")):
            continue
        cells=[(local(x,z),[x,z]) for x,z in footprint(item) if in_cone(*local(x,z))]
        if not cells:
            continue
        # Only the forms representing everyday appearance. No id, actions, clue
        # geometry, text, hand contents, room names, rules or hidden children.
        obj={k:item[k] for k in ("name","kind","model","skin","scale","size","hue","open","prone","dead","lit","parts") if k in item}
        x,z=item["at"]
        w,d=item.get("size",[1,1])
        right,depth=local(x+(w-1)*.5,z+(d-1)*.5)
        height=item.get("offset",[0,0,0])[1]
        obj.update(right=right,depth=depth,height=height,yaw=(WALL.get(item.get("wall"),0)+item.get("yaw",0)-yaw)%360,
                   feet=5*min(pos[1] for pos,_ in cells))
        pieces.append(obj)
    pieces.sort(key=lambda obj:(obj["feet"],obj["right"]))
    # Show just a short display base, independent of the true destination size.
    return dict(objects=pieces[:12],extent=ceil(sight/5),
                stone=g.rooms[area].get("theme") in ("crypt","stone"))
