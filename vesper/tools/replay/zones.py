from server.zones import Zones as Markers, validate_zone, covers, cuts
from server.primitives import ident, integer, require, point, notation, in_room
from math import hypot

class Zones(Markers):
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
