"""Rulers for the DM and player path previews. No line-of-sight or action verdicts."""
from collections import deque
from math import hypot

from . import layout
from .scenery import elevation
from .primitives import dist, footprint, in_room, integer, neighbors, point, require
from .zones import cuts


def locate(g, room, at, map_at=None, level=None, *, plan=None):
    """Project a room-local cell to the board, or resolve a board cell to its room."""
    levels,origins,_=plan or layout.geometry(g)
    if map_at is not None:
        require(at is None,"请只给 at 或 map_at")
        x,z=layout.position(map_at)
        level=level or levels.get(room)
        matches=[]
        for key,origin in origins.items():
            if level is not None and level!=levels[key]:
                continue
            cell=[x-origin[0],z-origin[1]]
            if in_room(g.rooms[key],cell) and (cell not in g.rooms[key].get("void",[]) or key==room):
                matches.append((key,cell))
        if len(matches)>1 and room:
            matches=[m for m in matches if m[0]==room]
        require(len(matches)==1,"请指定楼层和房间内的地图坐标")
        room,at=matches[0]
    require(room in g.rooms and in_room(g.rooms[room],point(at)),"坐标不在房间内")
    result=dict(room=room,at=list(at),level=levels[room],map_at=layout.add(origins[room],at))
    if g.rooms[room].get("terrain",{}).get("land"):
        result["ground_ft"]=5*elevation(g.rooms[room],at)
    return result


def marker(g, obj, plan=None):
    if isinstance(obj,str):
        require(obj in g.things and not g.things[obj].get("removed"),"棋子不存在")
        obj=g.things[obj]
    require(isinstance(obj,dict),"请指定棋子或地图坐标")
    if "id" in obj and not obj.get("kind"):
        return marker(g,obj["id"],plan)
    require("at" in obj or "map_at" in obj,"该物件没有独立的地图位置，可改量其持有者")
    data=locate(g,obj.get("room"),obj.get("at"),obj.get("map_at"),obj.get("level"),plan=plan)
    data.update({k:obj[k] for k in ("id","kind","name","size","open","block","opaque","hidden","effects") if k in obj})
    return data


def relative(a,b):
    if a["level"]!=b["level"]:
        return dict(same_level=False)
    # Use nearest footprint cells, with stable direction for ties.
    def interval(x,w,y,h):
        if x+w<=y:
            return x+w-1,y
        if y+h<=x:
            return x,y+h-1
        return max(x,y),max(x,y)
    sa=a.get("size",(1,1))
    sb=b.get("size",(1,1))
    x,y=zip(*(interval(a["map_at"][i],sa[i],b["map_at"][i],sb[i]) for i in range(2)))
    horizontal=5*hypot(y[0]-x[0],y[1]-x[1])
    result=dict(same_level=True,grid_ft=dist(x,y),straight_ft=round(horizontal,2),
                delta=[y[0]-x[0],y[1]-x[1]],segment=[list(x),list(y)])
    if "ground_ft" in a and "ground_ft" in b:
        rise=b["ground_ft"]-a["ground_ft"]
        result.update(rise_ft=rise,spatial_ft=round(hypot(horizontal,rise),2))
    return result


def nearby(g,key,radius=None,*,plan=None):
    plan=plan or layout.geometry(g)
    src=marker(g,key,plan)
    if radius is not None:
        radius=integer(radius,0,10**6)
    rows=[]
    for obj in g.things.values():
        if obj.get("removed") or not obj.get("room") or obj["id"]==src.get("id"):
            continue
        loc=marker(g,obj,plan)
        offset=relative(src,loc)
        if offset["same_level"] and (radius is None or offset["grid_ft"]<=radius):
            rows.append(dict(loc,**offset))
    return sorted(rows,key=lambda r:(r["grid_ft"],r["id"]))


def measure(g,args):
    """Only the private host can query across the whole board, including hidden pieces."""
    plan=layout.geometry(g)
    source=args.get("source") or args.get("id")
    a=marker(g,source,plan)
    if not any(args.get(k) is not None for k in ("target","at","map_at")):
        return dict(source=a,nearby=nearby(g,source,args.get("range"),plan=plan))
    b=marker(g,args.get("target") or dict(room=args.get("room") or a["room"],at=args.get("at"),
                                         map_at=args.get("map_at"),level=args.get("level") or a["level"]),plan)
    result=dict(source=a,target=b,**relative(a,b))
    if not result["same_level"]:
        return result
    start,end=result["segment"]
    levels,origins,paths=plan
    rooms=[k for k in g.rooms if levels[k]==a["level"]]
    # Report every marked square intersecting this segment, including closed doors.
    # This is geometry. A wall, a rug or a veil of fog has no game meaning here.
    def crosses(cell,size=(1,1)):
        lo,hi=0.,1.
        for i in range(2):
            u=cell[i]-.5-start[i]
            v=u+size[i]
            d=end[i]-start[i]
            if not d:
                if u>0 or v<0:
                    return False
            else:
                s,t=sorted((u/d,v/d))
                lo,hi=max(lo,s),min(hi,t)
        return lo<=hi
    result["rooms"]=[dict(id=k,origin=origins[k],size=g.rooms[k]["size"]) for k in rooms
                     if crosses(origins[k],g.rooms[k]["size"])]
    result["intersections"]=[]
    for obj in g.things.values():
        if obj.get("removed") or obj.get("room") not in rooms or obj["id"] in (a.get("id"),b.get("id")):
            continue
        cell=layout.add(origins[obj["room"]],obj["at"])
        if crosses(cell,obj.get("size",(1,1))):
            result["intersections"].append(marker(g,obj,plan))
    result["zones"]=[z for z in g.s.get("zones",{}).values() if z["room"] in rooms and
                     cuts(dict(z,at=layout.add(origins[z["room"]],z["at"])),start,end)]
    result["doors"]=[dict(id=k,other=g.things[k]["pair"],open=bool(g.things[k].get("open")),cells=path)
                     for k,path in paths.items() if k<g.things[k]["pair"] and g.things[k]["room"] in rooms
                     and any(crosses(cell) for cell in path)]
    return result


def preview(g,p,cmd):
    """Shortest geometric guide over the board this seat was actually sent.

    Bounds, projections, door edges and solid tokens guide the line. No budgets,
    opportunity attacks, hidden objects, status conditions or inferred costs.
    """
    view=g.view(p["id"])
    plan=view["floorplan"]
    rooms={r["id"]:r for r in plan["rooms"]}
    origins={k:r["origin"] for k,r in rooms.items()}
    local=p["room"]
    pieces={obj["id"]:obj for obj in layout.projected(view)}
    target=cmd.get("target")
    if target:
        require(target in pieces,"目标不在这张图上")
        e=pieces[target]
        area=e.get("room",local)
        dest=e["at"]
    elif cmd.get("map_at") is not None:
        require("at" not in cmd and cmd.get("level",plan["level"])==plan["level"],"请指定当前地图上的一点")
        x,z=layout.position(cmd["map_at"])
        matches=[]
        for key,r in rooms.items():
            cell=[x-origins[key][0],z-origins[key][1]]
            if (not cmd.get("room") or cmd["room"]==key) and in_room(r,cell) and cell not in r.get("void",[]):
                matches.append((key,cell))
        require(len(matches)==1,"请指定本席地图上的房间坐标")
        area,dest=matches[0]
        e={"at":dest}
    else:
        area=cmd.get("room") or local
        require(area in rooms,"地点不在这张图上")
        dest=point(cmd["at"])
        require(in_room(rooms[area],dest),"坐标超出房间")
        e={"at":dest}
    start=tuple(layout.add(origins[local],p["at"]))
    end=layout.add(origins[area],dest)
    out=relative({"map_at":start,"level":plan["level"]},{"map_at":end,"level":plan["level"],"size":e.get("size",[1,1])})
    cells={}
    for key,r in rooms.items():
        holes={tuple(pos) for pos in r.get("void",[])}
        w,h=r["size"]
        for x in range(w):
            for z in range(h):
                if (x,z) not in holes:
                    cells[tuple(layout.add(origins[key],(x,z)))]=key
    passages={}
    thresholds=set()
    for link in plan["links"]:
        thresholds.update((link["door"],link["back"]))
        for x,y in zip(link["cells"],link["cells"][1:]):
            x,y=tuple(x),tuple(y)
            passages.setdefault(x,[]).append(y)
            passages.setdefault(y,[]).append(x)
    for obj in pieces.values():
        if obj["id"]==p["id"] or obj["id"] in thresholds or not obj.get("block"):
            continue
        for pt in footprint(obj):
            cells.pop(tuple(layout.add(origins[obj.get("room",local)],pt)),None)
    cells[start]=local
    goals={tuple(end)}
    if target:
        goals={pos for pt in footprint(dict(e,at=end)) for pos in neighbors(pt) if cells.get(pos)==area}
        if not e.get("block"):
            goals.add(tuple(end))
    todo=deque([start])
    prev={start:None}
    while todo:
        here=todo.popleft()
        if here in goals:
            path=[]
            while here!=start:
                path.append(list(here))
                here=prev[here]
            path.reverse()
            local_path=[[x-origins[local][0],z-origins[local][1]] for x,z in path] if area==local and all(
                cells.get(tuple(pt))==local for pt in path) else []
            return dict(out,path=local_path,map_path=path,cost=5*len(path))
        next_cells=passages.get(here,[])[:]
        if here in cells:
            room=cells[here]
            for x,z in neighbors(here):
                if cells.get((x,z))==room and cells.get((here[0],z))==room and cells.get((x,here[1]))==room:
                    next_cells.append((x,z))
        for step in next_cells:
            if step not in prev:
                prev[step]=here
                todo.append(step)
    return dict(out,path=[],map_path=[],cost=None)
