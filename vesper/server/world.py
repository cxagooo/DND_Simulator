"""The source of truth is JSON data. A Table transaction owns one working copy."""
from copy import deepcopy
import json
import secrets
from pathlib import Path
from . import layout

from .primitives import (Dice, RuleError, clear_line, dist, distance, footprint, ident, in_room,
                         integer, neighbors, notation, parse_roll, point, require, string, walk)
from .catalog import ABILITIES, ROLES
from .zones import covers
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
               inbox=[],flags=deepcopy(entry.get("flags",{})),memory={},vote={},ended=False,meta=module.get("meta",{}))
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

class World:
    def __init__(self, state, dice=None):
        self.s=state
        self.dice=dice or Dice()
        self.rooms=state["rooms"]
        self.things=state["things"]
        self.players=state["players"]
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

    def foes(self,room):
        return [e for e in self.here(room) if e["kind"]=="foe" and e["hp"]>0 and not e.get("hidden")]

    def bag(self,pid):
        return [e for e in self.things.values() if e.get("owner")==pid and not e.get("removed")]

    def visible(self,p,e):
        if not e or e.get("removed"):
            return False
        if e.get("owner"):
            return e["owner"]==p["id"]
        if e.get("room")!=p["room"] or e.get("inside"):
            return False
        if e.get("hidden") and e["id"] not in p["known"]:
            return False
        return True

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

    def crowded(self,p):
        return {tuple(q["at"]) for q in self.party(p["room"]) if q is not p and not q["dead"]}

    def path_costs(self,p,path):
        crowded=self.crowded(p)
        stride=10 if p["prone"] else 5
        return [stride+(5 if tuple(cell) in crowded else 0) for cell in path]

    def path(self,p,at=None,near=None):
        if near:
            goals=[cell for f in footprint(near) for cell in neighbors(f)]
            if not near.get("block",True):
                goals+=footprint(near)
            if distance(near,p["at"])<=5:
                return []
        else:
            goals=[point(at)]
        return walk(self.rooms[p["room"]],self.block(p["room"],p["id"],p,pass_allies=True),p["at"],goals,
                    crowded=self.crowded(p),stride=10 if p["prone"] else 5)

    def clear(self,src,obj,through_mist=False,cells=None):
        opaque=set()
        for e in self.here(src["room"]):
            if e.get("opaque") and e is not obj and e is not src and not e.get("hidden"):
                opaque.update(footprint(e))
        return any(clear_line(src["at"],cell,opaque) and (through_mist or not self.hazy(src["room"],src["at"],cell))
                   for cell in (footprint(obj) if cells is None else cells))

    def free_at(self,room,at,exclude="",adjacent=False):
        require(room in self.rooms,"地点不存在")
        occ=self.block(room,exclude)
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
        require(not self.s["ended"] and len(self.players)<4, "队伍已经结束或席位已满")
        require(not self.s.get("vote"), "请等休息表决结束")
        entry=self.s["start"]
        room=entry["room"]
        require(room not in self.s["fights"], "出生点正在战斗，暂时不能加入")
        idx=len(self.players)
        pid=f"p{idx+1}"
        require(pid not in self.things,"模组占用了玩家编号")
        p=deepcopy(ROLES[integer(role,0,len(ROLES)-1)])
        name=string(name,12) if name else p["name"]
        taken={x["name"] for x in self.party()}
        if name in taken and name==p["name"]:
            name=name+"·"+str(idx+1)
        require(name not in taken,"角色名已被使用")
        p.update(id=pid,kind="player",name=name,face=role,room=room,at=self.free_at(room,entry["at"]),
                 maximum=p["hp"],base=p["hp"],level=1,slot_max=p["slots"],wrath_max=p["wrath"],
                 hd_left=1,second=1,arrows=20,known=[],observed={},tried={},visited=[room],crossings=[],equip="",
                 prone=False,stable=False,dead=False,saves=[0,0],effects={},last_rest=-86400,turn={})
        self.players.append(pid)
        self.things[pid]=p
        starters=entry.get("gear",[])+entry.get("first_gear",[])*(idx==0)+entry.get("by_role",{}).get(str(role),[])
        for j,gear in enumerate(starters):
            key=f"{pid}_g{j}"
            require(key not in self.things,"模组占用了随身物品编号")
            self.things[key]=dict(deepcopy(gear),id=key,kind="item",owner=pid)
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
            require(set(stats)<={"slots","hp","wrath","hd_left","second","arrows","prone"},"开局角色状态错误")
            p.update(deepcopy(stats))
        self.log(f"{name} 加入冒险 · {p['role']}","team","party",actor=pid)
        self.log(entry.get("intro",self.rooms[room]["intro"]),pid,"dm")
        return pid

    def _release(self,e):
        prev=self.things.get(e.get("owner"))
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

    def advance(self,seconds):
        require(0<=seconds<=86400,"时间跨度无效")
        self.s["clock"]+=seconds
        for z in list(self.s.get("zones",{}).values()):
            if z["until"] and z["until"]<=self.s["clock"]:
                self.clear_zone(z["id"])
        for e in list(self.things.values()):
            if e.get("burn") is None or not e.get("room"):
                continue
            age=self.s["clock"]-e["burn"]
            stage=3 if age>=120 else 2 if age>=60 else 1
            if stage>e.get("fire",1):
                e["fire"]=stage
                self.log(e["name"]+("烧成焦黑的残骸，火势正沿墙蔓延。" if stage==3 else "旁的墙板也冒出了火苗。"),e["room"],"world")
            if stage==3:
                e["ruined"]=True
        for p in self.party():
            if isinstance(p["effects"].get("light"),int) and p["effects"]["light"]<=self.s["clock"]:
                p["effects"].pop("light")
            if p.get("wake",10**12)<=self.s["clock"] and p["stable"] and not p["dead"]:
                self.restore(p,1)

    def witnesses(self,source,radius=30,sight=True,hearing=False):
        """Find the people who could witness a local event, excluding the source."""
        result=[]
        room=source["room"]
        for e in self.here(room):
            if (e.get("kind") not in ("npc","foe","player") or not e.get("hp",1) or
                e.get("hidden") or not e.get("at") or distance(source,e["at"])>radius or e is source):
                continue
            eyes=sight and (not source.get("hidden") or source["id"] in e.get("known",[])) and self.clear(e,source)
            ears=hearing and not e.get("effects",{}).get("deaf")
            if eyes or ears:
                result.append(dict(id=e["id"],feet=distance(source,e["at"]),sight=bool(eyes),hearing=bool(ears)))
        return result

    def remember(self,key,text):
        notes=self.s["memory"].setdefault(key,[])
        notes.append(string(text,2000))
        # The complete public dialogue also remains available in the journal.
        del notes[:-100]

    def spend_time(self,p,seconds=6):
        if p["room"] not in self.s["fights"]:
            # No wall-clock billing for reading, latency, or simultaneous combats.
            self.advance(seconds)

    def armament(self,p):
        return self.things.get(p.get("equip"),{}).get("weapon_spec",{})

    def ammunition(self,p,spec):
        return next((x for x in self.bag(p["id"]) if x.get("tag")==spec.get("ammo") and x.get("count",1)>0),None) if spec.get("ammo") else None

    def lit(self,p):
        return bool(self.rooms[p["room"]].get("light","dim")=="bright" or p["effects"].get("light") or
                    any(covers(z,p["at"]) for z in self.zones(p["room"],"light")) or
                    any((e.get("lit") or e.get("fire") or e.get("effects",{}).get("light"))
                        and self.visible(p,e) and distance(e,p["at"])<=15 and self.clear(p,e)
                        for e in self.here(p["room"])))

    def acts(self,p,e):
        kind=e["kind"]
        if e.get("owner"):
            acts=["look","drop","give"]
            if e.get("use"):
                acts+=["use"]
            if e.get("use") not in ("wear","armor"):
                acts+=["unequip" if p["equip"]==e["id"] else "equip"]
            return acts
        acts=["approach","inspect"]
        if 5<distance(e,p["at"])<=30:
            acts.append("gaze")
        if kind=="door":
            acts=(["enter","close"] if e.get("open") else ["open"])+acts
        if kind=="container":
            acts=["close" if e.get("open") else "open"]+acts
        if kind=="item" or e.get("portable"):
            acts=["take"]+acts
        if e.get("fire"):
            acts=["douse"]+acts
        elif e.get("fuel") and not e.get("ruined"):
            acts.append("ignite")
        if kind=="player" and not e["hp"] and not e["dead"]:
            acts=["aid"]+acts
        if e.get("use"):
            acts.append("use")
        if kind in ["npc","foe"] or "durability" in e or e.get("on",{}).get("attack"):
            acts.append("attack")
        return acts

    def permitted(self,p,spec,source=None):
        scopes={"either","scene"}
        if source and source.get("owner")==p["id"]:
            scopes={"either","carried"}
            if source["id"]==p["equip"]:
                scopes.add("held")
        return (spec.get("scope","either") in scopes and
                all(k in p["known"] for k in spec.get("know",[])) and
                all(k in [e["id"] for e in self.bag(p["id"])] for k in spec.get("items",[])) and
                all(self.s["flags"].get(k,False)==v for k,v in spec.get("when",{}).items()))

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
                       team=[q["name"] for q in self.party(k)],links=[],path=[]) for k in p["visited"]}
        for key in p.get("crossings",[]):
            e=self.things.get(key,{})
            twin=self.things.get(e.get("pair"),{})
            if e.get("removed") or twin.get("removed") or twin.get("room") not in places or e.get("room") not in places:
                continue
            if twin["id"] not in p["crossings"] or e.get("hidden") and key not in p["known"]:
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
        o=fields(e,"id kind name model at size yaw wall offset parts open fire lit ruined hue count prone dead effects parent socket scale skin")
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
            if self.hazy(p["room"],p["at"],e["at"]):
                o["obscured"]=True
        if e.get("owner"):
            o["held"]=p["equip"]==e["id"]
            if e.get("use")=="armor":
                o["armor_ac"]=e["armor_ac"]
            if e.get("use")=="potion":
                o["aid_ally"]=True
            if p.get("worn")==e["id"] or p.get("armor")==e["id"]:
                o["worn"]=True
            if "detail" in e:
                o["detail"]=e["detail"]
        if e["kind"]=="player":
            o.update(fields(e,"role hp maximum level face shield"))
            if e["equip"]:
                o["hand"]=fields(self.things[e["equip"]],"id name model skin hue parts")
        if e["kind"]=="foe":
            o["wound"]="濒危" if e["hp"]*4<=e["maximum"] else ("受伤" if e["hp"]*2<=e["maximum"] else "")
        return o

    def pending_requests(self,pid):
        """Keep historical, superseded transfers in the DM inbox only."""
        own=[q for q in self.s["inbox"] if q["actor"]==pid]
        revision=self.s.get("world_rev",self.s["rev"])
        for q in own:
            if q["state"]!="open":
                continue
            if (q is not own[-1] and q.get("handoff") and q.get("handoff_reason")=="ruling"
                    and q["channel"]=="declare" and "facts" not in q
                    and q.get("handoff_rev")!=revision):
                continue
            yield q

    def stalled(self,pid):
        """Queue order and the revision fence select the same request in view and retry."""
        blocked=None,{}
        for q in self.pending_requests(pid):
            if q.get("handoff"):
                reason=q.get("handoff_reason","manual")
                # Never replay a player action against a different world. A
                # stored outcome can always be narrated with its original audience.
                same=q.get("handoff_rev")==self.s.get("world_rev",self.s["rev"])
                if reason not in ("manual","legacy") and "facts" not in q and (
                        not same or q["channel"]!="declare" or self.player(pid)["room"]!=q["room"]):
                    reason="stale"
                can_retry=reason not in ("manual","legacy","stale")
                status=dict(reason=reason,retry=can_retry,narration="facts" in q)
                if can_retry:
                    return q,status
                if blocked[0] is None:
                    blocked=q,status
        return blocked

    def view(self,pid):
        p=self.player(pid)
        s=self.s
        area=p["room"]
        f=s["fights"].get(area)
        room=fields(self.rooms[area],"id name floor theme size intro decor void light angle fog tint energy terrain")
        room.setdefault("floor","场景")
        room.setdefault("theme","manor")
        here=[self.public_entity(p,e) for e in self.here(area) if self.visible(p,e)]
        # Number only the objects that this player can see. Reserving gaps for
        # secret contents would reveal information even with the cabinet shut.
        slots={}
        for obj in here:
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
        ticket=fields(s["pending"].get(pid,{}),"id kind label choices expr dc mode")
        if ticket.get("kind")=="check" and "roll" in ticket["choices"]:
            ticket["roll_now"]=True
        if self.report_count(ticket):
            ticket["report_count"]=self.report_count(ticket)
        order=[]
        if f:
            for key in f["order"]:
                e=self.things[key]
                if self.visible(p,e):
                    order.append(dict(id=key,name=e["name"],active=key==f["active"],value=f["init"][key]))
        party=[]
        for other in self.party():
            q=fields(other,"id name role face hp maximum dead level stable")
            q["near"]=other["room"]==area
            q["location"]=self.rooms[other["room"]]["name"] if other["room"] in p["visited"] else "远处"
            party.append(q)
        private=fields(p,"id at name role face level hp maximum base ac shield speed init hit damage dc con weapon talents arrows cantrips spells slots slot_max wrath wrath_max hd hd_left second equip prone dead stable saves effects turn")
        private["bright"]=self.lit(p)
        private["areas"]=p.get("areas",[])
        private["focus"]=(self.focused(p) or {}).get("name","")
        private["obscured"]=self.hazy(area,p["at"],p["at"])
        private["abilities"]={k:list(ABILITIES[k]) for k in ["attack"]+p["spells"]+["dodge","dash","disengage","stand","aid"]}
        private["notes"]=s.get("pages",{}).get(pid,{})
        weapon=self.armament(p)
        if weapon.get("ranged"):
            private["arrows"]=sum(e.get("count",1) for e in self.bag(pid) if e.get("tag")==weapon["ammo"])
            private["abilities"]["shoot"]=[self.things[p["equip"]]["name"],weapon["range"],"动作",f"射击 · {weapon['damage']}。每次射击消耗一支弩矢。"]
            private["spells"]=list(dict.fromkeys(p["spells"]+["shoot"]))
        elif weapon:
            private.update(hit=weapon.get("hit",p["hit"]),damage=weapon["damage"],weapon=self.things[p["equip"]]["name"])
        elif not p.get("shield") and not p["equip"] and p.get("versatile"):
            private.update(damage=p["versatile"],weapon=p["weapon"]+" · 双手")
        bag=[self.public_entity(p,e) for e in self.bag(pid)]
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
                    places=[self.rooms[r]["name"] for r in p["visited"]],routes=routes,
                    zones=[fields(z,"id room at kind radius until name color") for z in self.zones(area)])
