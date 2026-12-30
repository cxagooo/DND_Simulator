"""Temporary areas on the board. Renderer reads the geometry, rules read the effects."""
from math import hypot
from .primitives import ident, point, integer, in_room, require, string, notation
from .scenery import color

def validate_zone(rooms,z):
    require(z["kind"] in ("fog","light","mark"),"区域类型无效")
    ident(z["id"])
    require(z["room"] in rooms and in_room(rooms[z["room"]],point(z["at"])),"区域中心不在本地点内")
    integer(z["radius"],5,120)
    string(z["name"],32)
    color(z["color"])
    integer(z["until"],0,10**10)

def covers(z,pos):
    return hypot(pos[0]-z["at"][0],pos[1]-z["at"][1])*5<=z["radius"]

def cuts(z,a,b):
    # Shortest distance between the projected line segment and a circular zone.
    dx,dz=b[0]-a[0],b[1]-a[1]
    length=dx*dx+dz*dz
    if not length:
        return covers(z,a)
    t=min(1,max(0,((z["at"][0]-a[0])*dx+(z["at"][1]-a[1])*dz)/length))
    return covers(z,[a[0]+t*dx,a[1]+t*dz])

class Zones:
    def zones(self,room,kind=None):
        return [z for z in self.s.get("zones",{}).values() if z["room"]==room and (not kind or z["kind"]==kind)]

    def hazy(self,room,start,end):
        return any(cuts(z,start,end) for z in self.zones(room,"fog"))

    def focused(self,p):
        return next((z for z in self.s.get("zones",{}).values() if z.get("focus")==p["id"]),None)

    def clear_zone(self,key):
        areas=self.s.get("zones",{})
        require(key in areas,"此区域已消失")
        z=areas.pop(key)
        self.log(z["name"]+"消散了。",z["room"],"world")
        if z.get("focus") and self.player(z["focus"])["room"]!=z["room"]:
            self.log("你结束了对"+z["name"]+"的专注。",z["focus"],"world")

    def lose_focus(self,p):
        z=self.focused(p)
        if z:
            self.clear_zone(z["id"])

    def add_zone(self,key,room,at,kind,radius,duration=0,name="",tint="",focus=None):
        areas=self.s.setdefault("zones",{})
        require(key not in areas and len(areas)<48,"区域编号已用或数量过多")
        require(kind in ("fog","light","mark"),"区域类型无效")
        duration=integer(duration,0,86400)
        z=dict(id=ident(key),room=room,at=point(at),kind=kind,radius=radius,
               name=name or {"fog":"雾气","light":"光照","mark":"标记"}[kind],
               color=tint or {"fog":"9dc7da","light":"f5d58f","mark":"73d6c3"}[kind],
               until=self.s["clock"]+duration if duration else 0)
        validate_zone(self.rooms,z)
        if focus:
            p=self.player(focus)
            require(p["hp"],"昏迷时不能保持专注")
            self.lose_focus(p)
            z["focus"]=focus
        areas[key]=z
        self.log(f"{z['name']}覆盖了附近 {z['radius']} 尺。",room,"world",at=z["at"],fx="zone")

    def cast_cloud(self,p,cmd):
        self.eligible(p)
        if cmd["verb"]=="dismiss":
            require(self.focused(p),"没有维持中的区域")
            self.lose_focus(p)
            return
        require("cloud" in p.get("areas",[]),"你尚未掌握该法术")
        require(cmd.get("confirm") is True,"请确认施法区域")
        require(not p["equip"] or not p.get("shield"),"需要腾出一只手")
        at=point(cmd["at"])
        require(in_room(self.rooms[p["room"]],at),"位置超出房间")
        require(hypot(at[0]-p["at"][0],at[1]-p["at"][1])*5<=120 and
                self.clear(p,{"at":at},through_mist=True),"目标点过远或被遮挡")
        self.spend(p,"action")
        self.cast_slot(p)
        self.lose_focus(p)
        self.log(p["name"]+"施放云雾术。雾气停留在原地，遮住了视线。",p["room"],"battle",actor=p["id"])
        self.add_zone("cloud_"+p["id"],p["room"],at,"fog",20,3600,"云雾术",focus=p["id"])
        self.spend_time(p)

    def focus_damage(self,p,amount,a=None,resume="idle"):
        if not self.focused(p) or not p["hp"] or amount<=0:
            return False
        dc=max(10,amount//2)
        if p["id"] in self.s["pending"]:
            # A manual host effect can occur in the middle of another decision.
            # Resolve this exceptional save once, without replacing that ticket.
            self.focus_result(p,{},dc)
            return False
        self.ticket(p,"concentration",f"维持专注 · 体质豁免 1d20{p['con']:+d}，难度 {dc}。",
                    {"roll":"投体质"},enemy=a["id"] if a else None,resume=resume,dc=dc)
        return True

    def focus_result(self,p,t,dc):
        if not self.focused(p):
            return
        d=self.dice.personal(t,f"1d20{p['con']:+d}")
        passed=d["total"]>=dc
        self.log(p["name"]+"维持专注 · "+notation(d)+f" 对 DC {dc} · "+("成功" if passed else "失败"),
                 p["room"],"roll",actor=p["id"],dice=d)
        if not passed:
            self.lose_focus(p)
