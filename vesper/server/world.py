"""The source of truth is JSON data. A Table transaction owns one working copy."""
from copy import deepcopy
import json
import secrets
from pathlib import Path
from . import bonuses, equipment, layout, shortcuts

from .primitives import (Dice, RuleError, clear_line, dist, distance, footprint, ident,
                         integer, parse_roll, point, require, string)
from .catalog import ABILITIES, ROLES, STRUCTURAL
from .threshold import doorway

def blank(module, start=None):
    module=deepcopy(module)
    require(module.get("version")==1, "模组需要 version 1")
    entry=module.get("starts",{}).get(start or module.get("default","main"))
    require(entry, "没有此开局")
    def indexed(rows):
        result={}
        for v in rows:
            key=ident(v["id"])
            require(key not in result, "编号重复 "+key)
            result[key]=v
        return result
    world=dict(rev=0,seq=0,clock=entry.get("time",0),title=module["title"],version=1,
               rooms=indexed(module["rooms"]),things=indexed(module["things"]),
               start=entry,start_id=start or module.get("default","main"),origin=module.get("id","custom"),players=[],events=[],fights={},pending={},
               inbox=[],flags={**module.get("flags",{}),**entry.get("flags",{})},
               memory=module.get("memory",{}),vote={},ended=False,meta=module.get("meta",{}))
    for k in ("zones","designs","pages","roles"):
        if k in module:
            world[k]=module[k]
    if "roles" in world:
        require(isinstance(world["roles"],list) and 1<=len(world["roles"])<=4,"需要一至四张预设人物卡")
    for key,changes in entry.get("patch",{}).items():
        for attr,value in changes.items():
            if value is None:
                world["things"][key].pop(attr,None)
            else:
                world["things"][key][attr]=deepcopy(value)
    for obj in entry.get("add",[]):
        key=ident(obj["id"])
        require(key not in world["things"],"开局道具重名")
        world["things"][key]=deepcopy(obj)
    return world

def load_module(path,start=None):
    path=Path(path)
    require(path.stat().st_size<4*1024*1024, "模组过大")
    return blank(json.loads(path.read_text(encoding="utf-8")),start)

def render_time(seconds):
    return ("%02d:%02d:%02d"%(seconds//3600,seconds//60%60,seconds%60) if seconds>=3600
            else "%02d:%02d"%(seconds//60,seconds%60))

def fields(item, keys):
    return {k:item[k] for k in keys.split() if k in item}

def role_choices(source):
    """Public menu entries come from the templates, never the live seats."""
    keys="name role level portrait" if "roles" in source else "role"
    return [fields(card,keys) for card in source.get("roles",ROLES)]

class World:
    def __init__(self, state, dice=None):
        self.s=state
        self.dice=dice or Dice()
        self.rooms=state["rooms"]
        self.things=state["things"]
        self.players=state["players"]
        self.roles=state.get("roles",ROLES)
        self.events=[]
        self.fx=[]
        self.answer={}
        self._flow=0

    def player(self, pid):
        require(pid in self.players,"席位不存在")
        return self.things[pid]

    def here(self,room):
        return [e for e in self.things.values() if e.get("room")==room and not e.get("removed")]

    def party(self, room=None):
        return [self.things[i] for i in self.players if room is None or self.things[i]["room"]==room]

    def bag(self,pid):
        return [e for e in self.things.values() if e.get("owner")==pid and not e.get("removed")]

    def visible(self,p,e):
        if not e or e.get("removed"):
            return False
        if e.get("owner"):
            return e["owner"]==p["id"]
        if e.get("room")!=p["room"] or e.get("inside"):
            return False
        if e["id"]==p["id"]:
            return True
        if e.get("parent") and not self.visible(p,self.things.get(e["parent"])):
            return False
        return p.get("display",{}).get(e["id"],not e.get("hidden") or e["id"] in p.get("known",[]))

    def get(self,p,tid,bag=False):
        thing=self.things.get(ident(tid))
        require(self.visible(p,thing) and bool(thing.get("owner"))==bag,"目前无法接触该目标")
        return thing

    def block(self,room,exclude="",viewer=None,pass_allies=False):
        cells={tuple(c) for c in self.rooms[room].get("void",[])}
        for e in self.here(room):
            if pass_allies and e["kind"]=="player":
                continue
            if e["id"]==exclude or e.get("inside") or e.get("hidden") and (not viewer or not self.visible(viewer,e)):
                continue
            if e.get("block",e["kind"] in ("player","foe","npc","door")) and not e.get("dead"):
                cells.update(footprint(e))
        return cells

    def clear(self,src,obj,through_mist=False,cells=None):
        opaque=set()
        for e in self.here(src["room"]):
            if e.get("opaque") and e is not obj and e is not src and not e.get("hidden"):
                opaque.update(footprint(e))
        return any(clear_line(src["at"],cell,opaque) and (through_mist or not self.hazy(src["room"],src["at"],cell))
                   for cell in (footprint(obj) if cells is None else cells))

    def free_at(self,room,at,exclude="",adjacent=False,reserved=()):
        require(room in self.rooms,"地点不存在")
        occ=self.block(room,exclude)
        occ.update(reserved)
        r=self.rooms[room]
        choices=[(dist(at,[x,z]), (x-at[0])**2+(z-at[1])**2, abs(2*x-r["size"][0]+1)+abs(2*z-r["size"][1]+1),z,x) for z in range(r["size"][1]) for x in range(r["size"][0])
                 if (x,z) not in occ and (not adjacent or dist(at,[x,z])==5)]
        require(choices, "周围没有空位")
        *_,z,x=min(choices)
        return [x,z]

    def log(self,text,to,kind="story",*,passage=None,**extra):
        if isinstance(to,list):
            require(to and all(i in self.players for i in to),"收听席位无效")
            audience=to[:]
        elif to=="team":
            audience=self.players[:]
        elif to in self.rooms:
            audience=[p["id"] for p in self.party(to)]
        else:
            require(to in self.players or to=="gm","没有这个收信人")
            audience=[to]
        self.s["seq"]+=1
        event=dict(n=self.s["seq"],t=self.s["clock"],text=string(text,4000),kind=kind,to=audience,**extra)
        if isinstance(to,str) and to in self.rooms:
            event["scene"]=to
            if extra.get("path"):
                levels,origins,_=layout.geometry(self)
                event.update(level=levels[to],map_path=[layout.add(origins[to],cell) for cell in extra["path"]])
            if event.get("map_path") and event.get("actor") in self.players and len(self.players)>1:
                event["motion_to"]=layout.motion_viewers(self,to,event["actor"],extra.get("path",()),passage)
        self.s["events"].append(event)
        self.events.append(event)
        return event

    def add_player(self,name="",role=0):
        entry=self.s["start"]
        room=entry["room"]
        idx=len(self.players)
        pid=f"p{idx+1}"
        require(pid not in self.things,"模组占用了玩家编号")
        role=integer(role,0,len(self.roles)-1)
        p=deepcopy(self.roles[role])
        gear_list=p.pop("gear",[])
        notes=p.pop("notes",{})
        companion=p.pop("companion",None)
        name=string(name,12) if name else p["name"]
        taken={x["name"] for x in self.party()}
        if name in taken and name==p["name"]:
            suffix=idx+1
            while f"{p['name']}·{suffix}" in taken:
                suffix+=1
            name=f"{p['name']}·{suffix}"
        require(name not in taken,"角色名已被使用")
        seat=entry["at"]
        if "formation" in entry:
            plan=self.s["meta"].get("formations",{}).get(entry["formation"])
            require(plan and plan["room"]==room,"开局编队与地点不符")
            seat=point(plan["marks"].get(pid,seat)[:2])
        try:
            at=self.free_at(room,seat)
        except RuleError:
            at=point(seat)
        p.update(id=pid,kind="player",name=name,face=role,room=room,at=at,
                 maximum=p["hp"],base=p["hp"],level=p.get("level",1),slot_max=p["slots"],wrath_max=p["wrath"],
                 hd_left=p.get("level",1),second=p.get("second",1),arrows=p.get("arrows",20),
                 known=[],observed={},tried={},visited=[room],crossings=[],equip="",
                 prone=False,stable=False,dead=False,saves=[0,0],effects={},last_rest=-86400,turn={})
        self.players.append(pid)
        self.things[pid]=p
        if notes:
            self.s.setdefault("pages",{}).setdefault(pid,{}).update(notes)
        if companion:
            self.add_companion(p,companion)
        starters=entry.get("gear",[])+entry.get("first_gear",[])*(idx==0)+entry.get("by_role",{}).get(str(role),[])
        for j,gear in enumerate(starters+gear_list):
            key=f"{pid}_g{j}"
            require(key not in self.things,"模组占用了随身物品编号")
            self.things[key]=dict(deepcopy(gear),id=key,kind="item",owner=pid)
            if self.things[key].pop("worn",False):
                p["worn"]=key
        if idx==0:
            for door in entry.get("crossings",[]):
                self.remember_route(p,self.things[door])
            for key in entry.get("carry",[]):
                self._carry(self.things[key],p)
            for obj in entry.get("first_items",[]):
                if "role" not in obj or obj["role"]==role:
                    match=next((e for e in self.bag(pid) if e.get("tag")==obj["tag"]),None)
                    require(match and set(obj["set"])<={"name","count","empty","desc"},"未找到开局随身物件")
                    match.update(deepcopy(obj["set"]))
            if entry.get("worn"):
                coat=self.get(p,entry["worn"],True)
                require(coat.get("use")=="wear","缺少开局服饰")
                p.update(worn=coat["id"])
                p["effects"]["cloak"]=coat.get("hue","211e26")
            stats=entry.get("first_stats",{}).get(str(role),{})
            require(isinstance(stats,dict) and not (STRUCTURAL|{"kind"}).intersection(stats),
                    "开局卡片保留席位身份和地图引用")
            p.update(deepcopy(stats))
        self.log(f"{name} 加入冒险 · {p['role']}","team","party",actor=pid)
        self.log(entry.get("intro",self.rooms[room]["intro"]),pid,"dm")
        return pid

    def add_companion(self,p,companion):
        """A companion is a separate piece. Reserve a place without taking a future seat."""
        key=p["id"]+"_companion"
        require(key not in self.things,"模组占用了伙伴编号")
        meta=self.s["meta"]
        for plan in meta.get("formations",{}).values():
            marks=plan["marks"]
            if p["id"] not in marks:
                continue
            occupied=set()
            for tag,cell in marks.items():
                occupied.update(footprint(dict(at=cell[:2],size=self.things.get(tag,{}).get("size",[1,1]))))
            marks[key]=self.free_at(plan["room"],marks[p["id"]][:2],reserved=occupied)
        start=meta.get("formations",{}).get(self.s["start"].get("formation"),{})
        at=start.get("marks",{}).get(key) or self.free_at(p["room"],p["at"])
        self.things[key]=dict(companion,id=key,kind="npc",master=p["id"],room=p["room"],at=at[:])
        p["companion"]=key
        meta.setdefault("roster",[]).append(key)

    def _release(self,e):
        prev=self.things.get(e.get("owner"))
        if prev:
            equipment.release(prev,e,self.things)
        if prev and prev.get("armor")==e["id"]:
            from .appearance import remove_armor
            remove_armor(prev)
        if prev and prev.get("equip")==e["id"]:
            prev["equip"]=""
        if prev and prev.get("worn")==e["id"]:
            prev.pop("worn",None)
            prev["effects"].pop("cloak",None)
        for k in ("owner","at","room","inside","socket","parent","size","wall","offset","yaw"):
            e.pop(k,None)
        e["block"]=False

    def _carry(self,e,p):
        self._release(e)
        e.update(owner=p["id"],hidden=False)

    def _put(self,e,room,at):
        self._release(e)
        e.update(room=room,at=at[:],hidden=False)

    def ticket(self,p,kind,label,choices,**private):
        pid=p["id"]
        require(pid not in self.s["pending"],"请先处理已有请求")
        t=dict(id=secrets.token_hex(6),kind=kind,label=label,choices=choices,**private)
        self.s["pending"][pid]=t
        return t

    def report_count(self,ticket):
        if not self.s.get("physical") or "roll" not in ticket.get("choices",{}):
            return 0
        if ticket["kind"] in ("initiative","drain","death","concentration"):
            return 1
        if ticket["kind"]=="check" and parse_roll(ticket["expr"],ticket["mode"])[:2]==(1,20):
            return 2 if ticket["mode"] else 1
        return 0

    def remember(self,key,text):
        notes=self.s["memory"].setdefault(key,[])
        notes.append(string(text,2000))
        # The complete public dialogue also remains available in the journal.
        del notes[:-100]

    def armament(self,p):
        return self.things.get(p.get("equip"),{}).get("weapon_spec",{})

    def lit(self,p):
        return bool(self.rooms[p["room"]].get("light")=="bright" or p.get("effects",{}).get("light") or
                    self.marked(p,p["room"],p["at"],"light"))

    def remember_route(self,p,e):
        twin=self.things[e["pair"]]
        for side in (e,twin):
            if side["room"] not in p["visited"]:
                p["visited"].append(side["room"])
            known=p.setdefault("crossings",[])
            if side["id"] not in known:
                known.append(side["id"])

    def explored(self,p):
        """Only the doors this seat crossed. Never guess links from proximity."""
        places={k:dict(id=k,name=self.rooms[k]["name"],floor=self.rooms[k].get("floor",""),
                       team=[q["name"] for q in self.party(k) if
                       self.visible(dict(p,room=k),q) and p.get("display",{}).get(k,True)],links=[],path=[]) for k in p["visited"] if k==p["room"] or p.get("display",{}).get(k,True)}
        for key in p.get("crossings",[]):
            e=self.things.get(key,{})
            twin=self.things.get(e.get("pair"),{})
            if e.get("removed") or twin.get("removed") or twin.get("room") not in places or e.get("room") not in places:
                continue
            if twin["id"] not in p["crossings"] or not self.visible(dict(p,room=e["room"]),e):
                continue
            places[e["room"]]["links"].append(dict(door=key,place=twin["room"],wall=e.get("wall",""),name=e["name"]))
        todo=[p["room"]]
        places[p["room"]]["path"]=[p["room"]]
        for here in todo:
            for link in places[here]["links"]:
                dest=places[link["place"]]
                if dest["path"]:
                    continue
                dest["path"]=places[here]["path"]+[dest["id"]]
                dest["first"]=places[here].get("first",link["door"])
                todo.append(dest["id"])
        return places

    def public_entity(self,p,e):
        o=fields(e,"id kind name model at size yaw wall offset parts open fire lit ruined hue count prone dead effects parent socket scale skin quiet pick_box")
        if e.get("layers"):
            o["visuals"]=[group for key in e["layers"].values() for group in self.s["designs"][key]]
        o["desc"]=e.get("desc","")
        if e["kind"] in ("container","door"):
            o["open"]=bool(e.get("open"))
        if e["kind"]=="door":
            sight=doorway(self,p,e)
            if sight is not None:
                o["outlook"]=sight
        o["block"]=e.get("block",e["kind"] in ("player","foe","npc","door")) and not e.get("dead")
        o["actions"]=self.acts(p,e)
        o["extra"]={k:v["label"] for k,v in e.get("commands",{}).items()
                    if not v.get("dm_only") and self.permitted(p,v,e)}
        if e["id"] in p["observed"]:
            o.update(p["observed"][e["id"]])
        if e.get("room")==p["room"]:
            o["feet"]=distance(e,p["at"])
            if self.marked(p,p["room"],e["at"],"fog"):
                o["obscured"]=True
        if e.get("owner"):
            o["held"]=p["equip"]==e["id"]
            if e.get("use")=="armor":
                o["armor_ac"]=e["armor_ac"]
            if e.get("use")=="potion":
                o["aid_ally"]=True
            if p.get("worn")==e["id"] or p.get("armor")==e["id"]:
                o["worn"]=True
        if e["kind"]=="player":
            o.update(fields(e,"role hp maximum level face portrait shield"))
            if e["equip"] and (p is e or p.get("display",{}).get(e["equip"],True)):
                o["hand"]=fields(self.things[e["equip"]],"id name model skin hue parts")
                held=self.things[e["equip"]]
                if held.get("layers"):
                    o["hand"]["visuals"]=[track for key in held["layers"].values() for track in self.s["designs"][key]]
        if e["kind"]=="foe":
            o["wound"]=e.get("wound","")
        return o

    def pending_requests(self,pid):
        return (q for q in self.s["inbox"] if q["state"]=="open" and q["actor"]==pid)

    def stalled(self,pid):
        """A host reads current facts before resuming, even if another seat moved."""
        blocked=None,{}
        for q in self.pending_requests(pid):
            if not q.get("handoff"):
                continue
            reason=q.get("handoff_reason","manual")
            retry=reason not in ("manual","legacy")
            info=dict(reason=reason,retry=retry,narration="facts" in q)
            if retry:
                return q,info
            if blocked[0] is None:
                blocked=q,info
        return blocked

    def sheet_gear(self,p,private):
        """Equipping a miniature never rewrites values recorded on the card."""
        if self.armament(p).get("ranged"):
            weapon=self.things[p["equip"]]
            private["abilities"]["shoot"]=[weapon["name"],weapon["weapon_spec"].get("range",0),"","射击"]
            private["spells"]=list(dict.fromkeys(p["spells"]+["shoot"]))

    def view(self,pid):
        p=self.player(pid)
        s=self.s
        area=p["room"]
        f=next((f for k,f in s["fights"].items() if
                (pid in f["to"] if "to" in f else k==area or pid in f["order"])),None)
        room=fields(self.rooms[area],"id name floor theme size intro decor void light angle fog tint energy terrain")
        levels,origins,_=layout.geometry(self)
        room.update(origin=origins[area],map_level=levels[area])
        room.setdefault("floor","场景")
        room.setdefault("theme","manor")
        here=[self.public_entity(p,e) for e in self.here(area) if self.visible(p,e)]
        # Number only the objects that this player can see. Reserving gaps for
        # secret contents would reveal information even with the cabinet shut.
        slots={}
        for obj in here:
            obj["map_at"]=layout.add(origins[area],obj["at"])
            if obj.get("socket")=="shelf":
                contents=slots.setdefault(obj["parent"],[])
                obj["shelf_index"]=len(contents)
                contents.append(obj)
        for contents in slots.values():
            for obj in contents:
                obj["shelf_count"]=len(contents)
        routes=self.explored(p)
        for entry in routes[area]["links"]:
            for obj in here:
                if obj["id"]==entry["door"]:
                    obj["leads"]=routes[entry["place"]]["name"]
        prompt=s["pending"].get(pid,{})
        ticket=fields(prompt,"id kind label choices expr mode")
        if prompt.get("show_dc") and "dc" in prompt:
            ticket["dc"]=prompt["dc"]
        if ticket.get("kind")=="check" and "roll" in ticket["choices"]:
            ticket["roll_now"]=True
        if self.report_count(ticket):
            ticket["report_count"]=self.report_count(ticket)
        order=[]
        if f:
            for key in f["order"]:
                e=self.things[key]
                if (("to" in f or self.visible(p,e)) and p.get("display",{}).get(key,True)
                        and p.get("display",{}).get(e.get("room"),True)):
                    order.append(dict(id=key,name=e["name"],active=key==f["active"],value=f.get("init",{}).get(key)))
        party=[]
        for other in self.party():
            if other is not p and (not p.get("display",{}).get(other["id"],not other.get("hidden"))
                    or p.get("display",{}).get(other["room"]) is False):
                continue
            q=fields(other,"id name role face portrait hp maximum dead level stable")
            q["near"]=other["room"]==area
            q["location"]=self.rooms[other["room"]]["name"] if other["room"] in p["visited"] else "远处"
            party.append(q)
        if len(party)>4:
            party.sort(key=lambda q:q["id"]!=pid)
        private=fields(p,"id at name role face level hp maximum base ac shield speed init hit damage dc con weapon talents arrows cantrips spells slots slot_max wrath wrath_max hd hd_left second equip prone dead stable saves effects turn resources")
        private.update(fields(p,"portrait attributes saving_throws trained expertise proficiency passive xp spell_attack ammo_label companion"))
        companion=self.things.get(p.get("companion"))
        if companion and self.visible(p,companion):
            private["companion_state"]=fields(companion,"name hp maximum ac resources")
        private.update(map_at=layout.add(origins[area],p["at"]),map_level=levels[area])
        private["bright"]=self.lit(p)
        private["areas"]=p.get("areas",[])
        private["focus"]=(self.focused(p) or {}).get("name","")
        private["obscured"]=self.marked(p,area,p["at"],"fog")
        private["abilities"]={k:list(ABILITIES.get(k,(k,0,"",""))) for k in ["attack"]+p["spells"]+["dodge","dash","disengage","stand","aid"]}
        private["abilities"].update(p.get("abilities",{}))
        private["notes"]=s.get("pages",{}).get(pid,{})
        self.sheet_gear(p,private)
        private["loadout"]=equipment.equipped(p,self.things)
        private["gear_pending"]=any(q.get("text","").startswith("【装备调整】") for q in self.pending_requests(pid))
        private["transfer_pending"]=any(q.get("text","").startswith("【物品转移】") for q in self.pending_requests(pid))
        private["slot_names"]=equipment.SLOTS.copy()
        private["bonuses"]=bonuses.rows(s,p,private["loadout"])
        bag=[]
        positions={item:slot for slot,item in private["loadout"].items()}
        for item in self.bag(pid):
            obj=self.public_entity(p,item)
            obj["gear_slot"]=equipment.preferred(item)
            if item["id"] in positions:
                obj["equipped_slot"]=positions[item["id"]]
                if not obj["held"]:
                    obj["worn"]=True
            bag.append(obj)
        private["quickbar"]=shortcuts.build(private,bag)
        private["gear_options"]=equipment.extras(p,private["loadout"],here,bag)
        from .records import transcript
        dialogue=list(transcript(s["events"],self.things,pid))[-100:]
        journal=[]
        for ev in reversed(s["events"]):
            if pid in ev["to"]:
                item=fields(ev,"n t text kind actor target dice fx path map_path level at camera")
                if "motion_to" in ev and pid not in ev["motion_to"]:
                    item.pop("map_path",None)
                journal.append(item)
            elif pid in ev.get("motion_to",()):
                # Neighbouring seats see the pawn follow the corridor without
                # receiving dialogue, rolls, effects or private room notes.
                journal.append(dict(fields(ev,"n t actor map_path level"),kind="motion",text=""))
            if len(journal)==100:
                break
        journal.reverse()
        _,stall=self.stalled(pid)
        return dict(title=s["title"],rev=s["rev"],time=render_time(s["clock"]),clock=s["clock"],
                    me=private,party=party,bag=bag,room=room,here=here,events=journal,dialogue=dialogue,
                    floorplan=layout.projection(self,p),
                    handoff=bool(stall),**({"interruption":stall} if stall else {}),
                    ticket=ticket,vote=s["vote"],ended=s["ended"],round=f["round"] if f else 0,
                    order=order,active=f["active"] if f and any(o["active"] for o in order) else "",
                    waiting=sum(1 for _ in self.pending_requests(pid)),
                    places=[self.rooms[r]["name"] for r in routes],routes=routes,
                    zones=[fields(z,"id room at kind radius until name color") for z in self.shown_zones(p,area)])
