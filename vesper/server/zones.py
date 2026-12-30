"""Area markers, geometry and duration notes."""
from math import hypot
from .primitives import ident, point, integer, in_room, require, string
from .scenery import color

def validate_zone(rooms,z):
    require(z["kind"] in ("fog","light","mark"),"区域类型无效")
    ident(z["id"])
    require(z["room"] in rooms and in_room(rooms[z["room"]],point(z["at"])),"区域中心不在本地点内")
    integer(z["radius"],1,1000)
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

    def shown_zones(self,p,room,kind=None):
        return [z for z in self.zones(room,kind) if self.zone_visible(p,z)]

    @staticmethod
    def zone_visible(p,z):
        default="to" not in z or p["id"] in z["to"]
        return p.get("display",{}).get(z["id"],default)

    def marked(self,p,room,at,kind):
        return any(covers(z,at) for z in self.shown_zones(p,room,kind))

    def hazy(self,room,start,end):
        return any(cuts(z,start,end) for z in self.zones(room,"fog"))

    def focused(self,p):
        return next((z for z in self.s.get("zones",{}).values() if z.get("focus")==p["id"] and self.zone_visible(p,z)),None)

    def zone(self,o,key,room,focus,recipients=None):
        """Duration and focus are notes. Removing a marker is always explicit."""
        zones=self.s.setdefault("zones",{})
        if o["op"]=="unzone":
            if zones.pop(key,None) and key not in self.rooms and key not in self.things:
                for player in self.party():
                    player.get("display",{}).pop(key,None)
            return
        kind=o.get("kind","mark")
        duration=integer(o.get("duration",0),0,10**9)
        z=dict(id=ident(key),room=room,at=point(o["at"]),kind=kind,radius=o["radius"],
               name=o.get("name") or {"fog":"雾气","light":"光照","mark":"标记"}[kind],
               color=o.get("color") or {"fog":"9dc7da","light":"f5d58f","mark":"73d6c3"}[kind],
               until=self.s["clock"]+duration if duration else 0)
        if recipients is not None:
            z["to"]=[] if recipients=="gm" else recipients
        elif key in zones and "to" in zones[key]:
            z["to"]=zones[key]["to"]
        if focus:
            z["focus"]=self.player(focus)["id"]
        validate_zone(self.rooms,z)
        zones[key]=z
