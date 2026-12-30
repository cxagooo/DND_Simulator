"""Immutable floor geometry. Authoring coordinates stay local in existing saves.

Only server-selected, open links are sent to the player. A client never needs a
copy of the complete adventure, a door graph, hidden clues, or a second save.
"""
from collections import deque
from functools import lru_cache
from pathlib import Path
import json
import re
from .primitives import RuleError, require, distance, integer

NORMAL={"E":(1,0),"W":(-1,0),"N":(0,-1),"S":(0,1)}

@lru_cache(maxsize=16)
def authored(origin):
    if isinstance(origin,str) and re.fullmatch(r"[A-Za-z][A-Za-z_0-9-]{0,47}",origin):
        file=Path(__file__).resolve().parents[1]/"modules"/"layouts"/(origin+".json")
        if file.is_file():
            return json.loads(file.read_text(encoding="utf8"))
    return {}

def add(a,b):
    return [a[0]+b[0],a[1]+b[1]]

def line(vertices):
    """Expand orthogonal waypoints, including the two door cells."""
    path=[vertices[0]]
    for x,z in vertices[1:]:
        u,v=path[-1]
        require(x==u or z==v,"过道转弯处缺少坐标")
        length=abs(u-x)+abs(v-z)
        require(length<=512,"过道过长")
        if length:
            dx,dz=(x-u)//length,(z-v)//length
            path.extend([u+dx*i,v+dz*i] for i in range(1,length+1))
    return path

def corridor(start,end,blocked):
    # Used for dynamic additions and unplanned modules. Avoid all other rooms.
    seen={tuple(start):None}
    todo=deque(seen)
    while todo and len(seen)<32000:
        pos=todo.popleft()
        if pos==tuple(end):
            cells=[]
            while pos is not None:
                cells.append(list(pos))
                pos=seen[pos]
            return cells[::-1]
        for delta in NORMAL.values():
            step=tuple(add(pos,delta))
            if step not in seen and step not in blocked:
                seen[step]=pos
                todo.append(step)
    return []

def position(cell):
    require(isinstance(cell,(list,tuple)) and len(cell)==2,"地图原点需要 [x,z]")
    return [integer(v,-4096,4096) for v in cell]

def geometry(game):
    return state_geometry(game.s)

def state_geometry(state):
    rooms=tuple((k,r.get("floor",""),r.get("map_level",""),*r["size"],tuple(map(tuple,r.get("void",()))),
                 tuple(r.get("origin",()))) for k,r in state["rooms"].items())
    doors=tuple((k,e["room"],e["pair"],e["wall"],*e["at"]) for k,e in state["things"].items()
                if e.get("pair") and e.get("wall") in NORMAL and e.get("model")!="stairs"
                and e.get("room") in state["rooms"] and not e.get("removed"))
    return compile_plan(state.get("origin",""),rooms,doors)

@lru_cache(maxsize=32)
def compile_plan(module,rooms,doors):
    design=authored(module)
    fixed={name:(layer,position(pos)) for layer,items in design.get("levels",{}).items() for name,pos in items.items()}
    levels={}
    origins={}
    walls={k:(name,twin,side,[x,z]) for k,name,twin,side,x,z in doors}
    sizes={}
    occupied={}
    gaps={}
    def cells(k,xy):
        x,z=xy
        w,h=sizes[k]
        return {(x+i,z+j) for i in range(w) for j in range(h) if (i,j) not in gaps[k]}
    def put(k,xy):
        footprint=cells(k,xy)
        require(not occupied[levels[k]].intersection(footprint),"房间与本层已有房间重叠 · "+k)
        occupied[levels[k]].update(footprint)
        origins[k]=xy
    labels={}
    for k,floor,layer,*_ in rooms:
        if k in fixed or layer:
            labels.setdefault(floor,set()).add(layer or fixed[k][0])
    for k,floor,layer,w,h,void,custom in rooms:
        # A new room with an unambiguous floor label joins its authored board.
        default=next(iter(labels[floor])) if len(labels.get(floor,()))==1 else floor
        levels[k]=layer or (fixed[k][0] if k in fixed else default)
        sizes[k]=w,h
        gaps[k]=set(void)
        occupied.setdefault(levels[k],set())
        if custom or k in fixed:
            put(k,position(custom) if custom else fixed[k][1])
    # Align ordinary pairs automatically. Hand-placed modules may override any
    # origin. Rooms with no known neighbour are placed in separate free space.
    todo=set(levels)-origins.keys()
    while todo:
        before=len(todo)
        for name,twin,side,pos in walls.values():
            if name not in origins or twin not in walls:
                continue
            other,_,side2,pos2=walls[twin]
            if other not in todo or levels[name]!=levels[other]:
                continue
            dx,dz=NORMAL[side]
            x,z=add(origins[name],pos)
            for n in range(1,130):
                initial=[x+dx*n-pos2[0],z+dz*n-pos2[1]]
                if not occupied[levels[name]].intersection(cells(other,initial)):
                    put(other,initial)
                    todo.remove(other)
                    break
        if len(todo)==before:
            k=next(r for r in levels if r in todo)
            put(k,[max((c[0] for c in occupied[levels[k]]),default=-3)+3,0])
            todo.remove(k)
    paths={}
    for key,(name,twin,side,pos) in walls.items():
        if key in paths or twin not in walls:
            continue
        other,back,side2,pos2=walls[twin]
        if levels[name]!=levels[other] or back!=key or name==other:
            continue
        a,b=add(origins[name],pos),add(origins[other],pos2)
        u,v=add(a,NORMAL[side]),add(b,NORMAL[side2])
        bends=design.get("bends",{})
        via=bends.get(key,list(reversed(bends.get(twin,[]))))
        busy=occupied[levels[name]]
        try:
            path=line([a,*via,b])
        except RuleError:
            path=[]
        if len(path)<2 or path[1]!=u or path[-2]!=v or any(tuple(c) in busy for c in path[1:-1]):
            inner=corridor(u,v,busy) if tuple(u) not in busy and tuple(v) not in busy else []
            if not inner:
                # A wall-less legacy teleport must not become a walkable shortcut.
                # Explicitly mounted floor doors must leave a clearable opening.
                if name in fixed or other in fixed or any(r[0] in (name,other) and r[-1] for r in rooms):
                    raise RuleError("门外无法布置连续过道，请移动房间或调整门位 · "+key)
                continue
            path=[a,*inner,b]
        busy.update(map(tuple,path[1:-1]))
        paths[key]=path
        paths[twin]=path[::-1]
    return levels,origins,paths

def host_layout(g,room):
    """Unfiltered geometry for the local author, never a player response."""
    levels,origins,paths=geometry(g)
    return dict(level=levels[room],origin=origins[room],passages={
        key:cells for key,cells in paths.items() if g.things[key]["room"]==room})

def connected(g,p,plan=None):
    """Visible board topology. The DM may pin or mask rooms for each seat."""
    levels,origins,paths=plan or geometry(g)
    origin=p["room"]
    routes={origin:[]}
    frontier=deque([origin])
    links=[]
    seen=set()
    display=p.get("display",{})
    while frontier:
        rid=frontier.popleft()
        for door in g.here(rid):
            k=door["id"]
            if k not in paths or k in seen or not door.get("open"):
                continue
            pair=g.things[door["pair"]]
            target=pair["room"]
            if (not g.visible(dict(p,room=rid),door) or not pair.get("open") or
                display.get(target) is False or display.get(pair["id"]) is False):
                continue
            seen.update((k,pair["id"]))
            links.append(dict(door=k,back=pair["id"],a=rid,b=target,cells=paths[k],
                              side=door["wall"],reverse=pair["wall"],far=pair["at"]))
            if target not in routes:
                routes[target]=routes[rid]+[k]
                frontier.append(target)
    for key,show in display.items():
        if show and key in levels and levels[key]==levels[origin]:
            routes.setdefault(key,[])
    # Both door ids describe one moving leaf. Keep its physical hinge on the
    # same side when the current room or observing seat changes.
    order={key:i for i,key in enumerate(g.things)}
    for link in links:
        pair=[g.things[link[key]] for key in ("door","back")]
        mount=min(pair,key=lambda e:(bool(e.get("hidden")),not bool(e.get("skin")),order[e["id"]]))
        if mount.get("hidden") and mount["id"] not in p["known"]:
            # The link already exposes both thresholds. Keep its position stable
            # without disclosing the reverse face of a two-sided secret door.
            mount=dict(room=mount["room"],at=mount["at"],wall=mount["wall"],model=pair[0]["model"])
        link["fixture"]={key:mount[key] for key in ("room","wall","at","model","skin","offset","scale","size","yaw")
                         if key in mount}
    return routes,links

def low_corners(room,links):
    """A passage wrapping an outer corner would disappear behind the next wall.

    Mark just the short stretch of railing on that adjoining wall. Use room
    axes for the indices so they do not depend on which way a door was opened.
    """
    x,z=room["origin"]
    w,h=room["size"]
    limits={}
    for link in links:
        if room["id"] not in (link["a"],link["b"]):
            continue
        side=link["side" if room["id"]==link["a"] else "reverse"]
        for u,v in link["cells"][1:-1]:
            if u not in (x-1,x+w) or v not in (z-1,z+h):
                continue
            ns,ew=("N" if v<z else "S"),("W" if u<x else "E")
            if side==ew:
                limits.setdefault(ns,[0,0])[int(u>x)]=min(2,(w-1)//2)
            if side==ns:
                limits.setdefault(ew,[0,0])[int(v>z)]=min(2,(h-1)//2)
    return limits

def motion_viewers(g,room,actor,steps,passage=None):
    """Freeze visibility when an animation happens, separately from speech."""
    if actor not in g.players:
        return []
    watchers=[actor]
    for p in g.party():
        if p["id"]==actor or p.get("display",{}).get(actor) is False:
            continue
        if room==p["room"] and passage is None:
            watchers.append(p["id"])
            continue
        routes,links=connected(g,p)
        if room not in routes or not g.visible(dict(p,room=room),g.player(actor)):
            continue
        if passage is not None and not any(passage in (l["door"],l["back"]) for l in links):
            continue
        watchers.append(p["id"])
    return watchers

def motion_seats(g,piece,trail,destination):
    """An animation is public only on boards already showing the whole route.

    Send no event text, dice or room names. A manually supplied private line
    stays private unless the DM opts in. Endpoints alone are insufficient.
    """
    plan=geometry(g)
    _,origins,_=plan
    start=piece["room"]
    cells=[add(origins[start],piece["at"]),*trail]
    viewers=[]
    for p in g.party():
        if piece["id"]==p["id"]:
            viewers.append(p["id"])
            continue
        if not g.visible(dict(p,room=start),piece):
            continue
        if piece.get("concealed") and not p.get("display",{}).get(piece["id"]):
            continue
        routes,links=connected(g,p,plan)
        if start not in routes or destination not in routes:
            continue
        passages={tuple(pos) for link in links for pos in link["cells"]}
        def shown(cell):
            if tuple(cell) in passages:
                return True
            for key in routes:
                x,z=origins[key]
                w,d=g.rooms[key]["size"]
                if (x<=cell[0]<x+w and z<=cell[1]<z+d
                        and [cell[0]-x,cell[1]-z] not in g.rooms[key].get("void",[])):
                    return True
            return False
        if all(map(shown,cells)):
            viewers.append(p["id"])
    return viewers

def projected(view,*,bag=False):
    """The same seat-filtered pieces for previews, actions and close-up renderers."""
    pieces=view["here"]+view.get("floorplan",{}).get("others",[])
    return pieces+view["bag"] if bag else pieces

def in_projection(g,p,key):
    return any(e["id"]==key for e in projection(g,p)["others"])

def projection(g,p):
    """Decor, public pieces and paths are separate from the local action API."""
    plan=geometry(g)
    levels,origins,paths=plan
    rid=p["room"]
    routes,links=connected(g,p,plan)
    rooms=[]
    others=[]
    zones=[]
    twins={edge["back"] for edge in links}
    for name,route in routes.items():
        r=g.rooms[name]
        item={k:r[k] for k in ("id","name","size","floor","theme","decor","terrain","void","angle","fog","energy","tint") if k in r}
        item.update(origin=origins[name],visited=name==rid or name in p["visited"])
        if corners:=low_corners(item,links):
            item["corners"]=corners
        rooms.append(item)
        if name==rid:
            continue
        observer=dict(p,room=name,at=g.things[g.things[route[-1]]["pair"]]["at"] if route else [0,0])
        eye=add(origins[rid],p["at"])
        shelf={}
        for e in g.here(name):
            if (not g.visible(observer,e) or e.get("inside") or
                    (e.get("concealed") and not p.get("display",{}).get(e["id"])) or
                    e["id"] in twins or e.get("parent") and (not g.visible(observer,g.things.get(e["parent"])) or
                    (g.things[e["parent"]].get("concealed") and not p.get("display",{}).get(e["parent"])) or e["parent"] in twins)):
                continue
            piece=g.public_entity(observer,e)
            # public_entity adds detail only from this seat's own observations.
            # A room boundary must not undo a DM's explicit annotation.
            for prop in ("outlook","leads"):
                piece.pop(prop,None)
            if "detail" in piece:
                piece["remote"]=True
            cell=add(origins[name],e["at"])
            piece.update(room=name,room_name=r["name"],via=route,map_at=cell,
                         feet=distance(dict(e,at=cell),eye))
            if piece.get("socket")=="shelf":
                shelf.setdefault(piece["parent"],[]).append(piece)
            others.append(piece)
        for row in shelf.values():
            for index,obj in enumerate(row):
                obj.update(shelf_index=index,shelf_count=len(row))
        zones.extend({k:z[k] for k in ("id","room","at","radius","color","kind","name","until") if k in z}
                     for z in g.shown_zones(p,name))
    return dict(level=levels[rid],rooms=rooms,links=links,others=others,zones=zones)
