"""Bounded dice language, validation, and five-foot movement geometry."""
import heapq
import math
import re
import secrets

class RuleError(Exception):
    """An expected refusal. Callers discard the whole transaction."""

def require(ok, message):
    if not ok:
        raise RuleError(message)

def string(value, limit=128):
    require(isinstance(value, str) and 0 < len(value.strip()) <= limit
            and not any(ord(c) < 32 and c not in "\n\t" for c in value), "文字为空、过长或格式错误")
    return value.strip()

def integer(n, low=-1000, high=1000):
    require(type(n) in (int, float) and math.isfinite(n) and int(n)==n and low<=n<=high, "数值超出范围")
    return int(n)

def ident(value):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,47}", value), "编号格式错误")
    return value

def parse_roll(expr, mode=0):
    m=re.fullmatch(r"(\d{0,2})[dD](\d{1,3})([+-]\d{1,2})?", string(expr,20).replace(" ",""))
    require(m, "请使用 1d20+3、2d6 等骰式")
    n, sides, mod = int(m[1] or 1),int(m[2]),int(m[3] or 0)
    require(1<=n<=30 and 2<=sides<=100, "一次允许 1–30 颗骰，每颗 2–100 面")
    require(mode in (-1,0,1) and (not mode or (n,sides)==(1,20)), "优劣势仅适用于单颗 d20")
    return n,sides,mod

class Dice:
    def __init__(self, source=None):
        self.draw = source or (lambda sides: secrets.randbelow(sides)+1)

    def roll(self, expr, mode=0, crit=False):
        n,sides,mod=parse_roll(expr,mode)
        faces=[integer(self.draw(sides),1,sides) for _ in range(2 if mode else n*(2 if crit else 1))]
        kept=max(faces) if mode==1 else min(faces) if mode==-1 else sum(faces)
        return dict(expr=expr,faces=faces,kept=kept,mod=mod,total=kept+mod,mode=mode,crit=crit)

    def personal(self,ticket,expr,mode=0):
        """Only an authorized personal d20 ticket may supply physical faces."""
        if "reported" not in ticket:
            return self.roll(expr,mode)
        faces=iter(ticket["reported"])
        d=Dice(lambda _:next(faces)).roll(expr,mode)
        d["source"]="reported"
        return d

def notation(d):
    sign="+" if d["mod"]>0 else "−"
    bonus=f" {sign} {abs(d['mod'])}" if d["mod"] else ""
    faces=" + ".join(map(str,d["faces"]))
    if d["mode"]:
        faces=("优势 " if d["mode"]>0 else "劣势 ")+"/".join(map(str,d["faces"]))+f" 取 {d['kept']}"
    return ("实体骰 " if d.get("source")=="reported" else "")+faces+bonus+(f" = {d['total']}" if bonus or len(d["faces"])>1 else "")

def dist(a,b):
    return 5*max(abs(a[0]-b[0]),abs(a[1]-b[1]))

def footprint(e):
    x,z=e["at"]
    w,h=e.get("size",[1,1])
    return [(x+i,z+j) for j in range(h) for i in range(w)]

def distance(e, point):
    return min(dist(cell,point) for cell in footprint(e))

def in_room(room,pos):
    return 0<=pos[0]<room["size"][0] and 0<=pos[1]<room["size"][1]

def point(pos):
    require(isinstance(pos,(tuple,list)) and len(pos)==2, "格坐标应为 [x,z]")
    return [integer(v,0,127) for v in pos]

def neighbors(p):
    x,z=p
    for i,j in ((0,-1),(1,0),(0,1),(-1,0),(1,-1),(1,1),(-1,1),(-1,-1)):
        yield (x+i,z+j)

def walk(room, blocked, start, goals, *, crowded=frozenset(), stride=5):
    """A* with impassable corners and passable, non-terminal allied squares."""
    start=tuple(start)
    targets={tuple(cell) for cell in goals if in_room(room,cell)}
    if start in targets:
        return []
    targets-=blocked
    targets-=crowded
    require(targets, "这里没有可以落脚的空格")
    def heuristic(p):
        return min(dist(p,t) for t in targets)
    q=[(heuristic(start),0,start)]
    costs={start:0}
    prev={}
    while q:
        _,cost,p=heapq.heappop(q)
        if cost!=costs[p]:
            continue
        if p in targets:
            path=[]
            while p!=start:
                path.append(list(p))
                p=prev[p]
            return path[::-1]
        for f in neighbors(p):
            next_cost=cost+stride+(5 if f in crowded else 0)
            if (not in_room(room,f) or f in blocked or next_cost>=costs.get(f,10**8)
                or (p[0],f[1]) in blocked or (f[0],p[1]) in blocked):
                continue
            costs[f]=next_cost
            prev[f]=p
            heapq.heappush(q,(next_cost+heuristic(f),next_cost,f))
    raise RuleError("通路被挡住了")

def clear_line(a,b,opaque):
    """Supercover on integer grid. An exact corner is closed only by two blockers."""
    x,y=a
    dx,dy=b[0]-x,b[1]-y
    sx,sy=(1 if dx>0 else -1),(1 if dy>0 else -1)
    nx,ny=abs(dx),abs(dy)
    ix=iy=0
    while ix<nx or iy<ny:
        step=(1+2*ix)*ny-(1+2*iy)*nx
        if step==0:
            if (x+sx,y) in opaque and (x,y+sy) in opaque:
                return False
            x+=sx
            ix+=1
            y+=sy
            iy+=1
        elif step<0:
            x+=sx
            ix+=1
        else:
            y+=sy
            iy+=1
        if (x,y) in opaque and (x,y)!=tuple(b):
            return False
    return True
