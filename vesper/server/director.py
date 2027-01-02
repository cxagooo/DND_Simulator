"""Board storage checks. Validate references and renderer shapes, never adjudicate the fiction."""
from copy import deepcopy
import json
from . import appearance, audience, equipment, layout
from .catalog import MODELS, OPS, ANIMATIONS, STRUCTURAL
from .measure import locate
from .scenery import validate_art, validate_parts, validate_land, number, color
from .zones import validate_zone
from .primitives import RuleError, require, footprint, ident, in_room, integer, point, string

def validate_world(s):
    appearance.validate_designs(s)
    require(s["rooms"],"需要至少一个地点")
    for key,r in s["rooms"].items():
        require(ident(key)==r["id"] and key not in s["things"] and key not in ("gm","team"),"地点编号冲突")
        string(r["name"])
        string(r["intro"],1600)
        string(r.get("floor","场景"),48)
        if "map_level" in r:
            string(r["map_level"],48)
        if "origin" in r:
            layout.position(r["origin"])
        for length in point(r["size"]):
            integer(length,3,60)
        number(r.get("energy",1),.05,3.)
        number(r.get("fog",0),0,1.)
        number(r.get("angle",0),-360,360)
        if "tint" in r:
            color(r["tint"])
        validate_land(r)
        for land in r.get("terrain",{}).get("platforms",[]):
            number(land["height"],.05,30.)
            point(land["at"])
            for axis in point(land["size"]):
                integer(axis,1,60)
            require(all(in_room(r,cell) for cell in footprint(land)),"高台超出地点")
            if "color" in land:
                color(land["color"])
        for item in r.get("decor",[]):
            require(isinstance(item,dict) and item.get("model") in MODELS,"地点装饰模型无效")
            validate_art(item)
            require(in_room(r,point(item["at"])),"装饰超出地点")
        for cell in r.get("void",[]):
            require(in_room(r,point(cell)),"不可达格超出地点")
    for z in s.get("zones",{}).values():
        validate_zone(s["rooms"],z)
    for key,e in s["things"].items():
        require(ident(key)==e["id"] and key not in ("team","gm"),"物件编号无效")
        if e.get("removed"):
            continue
        string(e["name"],80)
        require(e.get("model") in MODELS,"未知模型 "+str(e.get("model")))
        require(e["kind"] in ("foe","npc","prop","container","item","player","door"),"未知种类")
        if "gear_slot" in e:
            require(isinstance(e["gear_slot"],str) and e["gear_slot"] in equipment.SLOTS,"未知装备部位")
        if "desc" in e:
            string(e["desc"],1800)
        require(isinstance(e.get("effects",{}),dict),"效果标记应为字段表")
        require(isinstance(e.get("weapon_spec",{}),dict),"武器资料应为字段表")
        # A legacy item can have durability:null when no counter was set.
        if e.get("durability") is not None:
            integer(e["durability"],-999999,999999)
        if "count" in e:
            integer(e["count"],-999999,999999)
        for attr in ("hp","maximum","speed","ac","hit","init"):
            if attr in e or e["kind"]=="player":
                integer(e[attr],-999999,999999)
        if e["kind"]=="player":
            require(key in s["players"] and not e.get("owner") and not e.get("inside"),"席位必须保留地图坐标")
            equipment.validate(e,s["things"])
            for prop in ("equip","worn","armor"):
                if e.get(prop):
                    obj=s["things"].get(e[prop],{})
                    require(obj.get("owner")==key and not obj.get("removed"),"装备引用不在背包内")
            for attr in ("slots","slot_max","wrath","wrath_max","arrows","hd_left","level","base","hd","dc","second","con"):
                integer(e[attr],-99999,99999)
            require(isinstance(e["saves"],list) and len(e["saves"])==2,"请记录成功及失败次数")
            for value in e["saves"]:
                integer(value,-99999,99999)
            for attr in ("known","visited","crossings","spells","cantrips","areas"):
                require(isinstance(e.get(attr,[]),list),"请提供列表 "+attr)
            require(e["room"] in e["visited"] and all(k in s["rooms"] for k in e["visited"]),"地图记录缺少房间")
            for attr in ("observed","tried","turn","effects","talents","resources","display"):
                require(isinstance(e.get(attr,{}),dict),"请提供字段表 "+attr)
            for value in e.get("display",{}).values():
                require(type(value) is bool,"显示状态应为布尔值")
            for label,value in e.get("resources",{}).items():
                string(label,80)
                if isinstance(value,str):
                    string(value,200)
                else:
                    integer(value,-10**9,10**9)
        if e.get("owner") or e.get("inside"):
            require(not e.get("room") and not (e.get("owner") and e.get("inside")),"物件位置重复")
            parent=e
            seen=set()
            while parent.get("owner") or parent.get("inside"):
                require(parent["id"] not in seen,"归属不能循环")
                seen.add(parent["id"])
                parent=s["things"].get(parent.get("owner") or parent.get("inside"))
                require(parent and not parent.get("removed"),"归属对象不存在")
        else:
            require(e.get("room") in s["rooms"],"物件缺失房间")
            point(e["at"])
            if "size" in e:
                for side in point(e["size"]):
                    integer(side,1,20)
            require(all(in_room(s["rooms"][e["room"]],c) for c in footprint(e)),f"物件 {key} 越界")
        if "parent" in e:
            parent=s["things"].get(e["parent"])
            require(parent and not parent.get("removed") and not parent.get("owner") and e.get("room")==parent.get("room"),"挂点已失效")
            path={key}
            while parent:
                require(parent["id"] not in path,"挂点不能循环")
                path.add(parent["id"])
                parent=s["things"].get(parent.get("parent"))
        if e.get("pair"):
            other=s["things"][e["pair"]]
            require(not other.get("removed") and other.get("pair")==key and e["kind"]==other["kind"]=="door","出口必须双向连接")
            require(bool(e.get("open"))==bool(other.get("open")),"两侧门扇状态不一致")
        validate_art(e)
        if e["kind"]=="player":
            integer(e["face"],0,3)
            for attr in ("role","weapon","damage"):
                string(e[attr],100)
            for spell in e["spells"]+e.get("cantrips",[]):
                string(spell,64)
            for mod in e["talents"].values():
                integer(mod,-99999,99999)
        for cid,v in e.get("commands",{}).items():
            ident(cid)
            string(v["label"],80)
            require(type(v.get("dm_only",False)) is bool,"主持专用标记应为布尔值")
    layout.state_geometry(s)
    for key in s["players"]:
        p=s["things"][key]
        require(p["kind"]=="player" and not p.get("removed"),"不能删除席位")
    for f in s["fights"].values():
        order=f["order"]
        require(isinstance(order,list) and len(set(order))==len(order),"回合顺序无效")
        require(not f["active"] or f["active"] in order,"当前标记不在回合表")
        for k in order:
            require(k in s["things"] and (not s["things"][k].get("removed") or s["things"][k].get("dead")),"回合表引用已失效")
    require(len(json.dumps(s,ensure_ascii=False))<8_000_000,"桌面状态过大，请归档")



class Director:
    """Explicit edits on a transaction's working snapshot. No game loop or hooks."""

    def piece(self,key):
        obj=self.things.get(key)
        require(obj and not obj.get("removed"),"没有这个棋子或物件 · "+str(key))
        return obj

    def sync_children(self,obj,seen=None):
        seen=set() if seen is None else seen
        require(obj["id"] not in seen,"挂点不能循环")
        seen.add(obj["id"])
        for child in self.things.values():
            if child.get("parent")==obj["id"] and not child.get("removed"):
                child.update(room=obj["room"],at=obj["at"][:])
                self.sync_children(child,seen)

    def detach_location(self,e):
        # Preserve scale, orientation, footprint and hidden state when repositioning.
        owner=self.things.get(e.get("owner"))
        if owner:
            equipment.release(owner,e,self.things)
            if owner.get("equip")==e["id"]:
                owner["equip"]=""
            if owner.get("worn")==e["id"]:
                owner.pop("worn",None)
            if owner.get("armor")==e["id"]:
                appearance.remove_armor(owner,adjust_ac=False)
        for attr in ("owner","room","at","inside","parent","socket"):
            e.pop(attr,None)

    def give_count(self,item,recipient,owner,count):
        """Move a checked quantity. A partial handoff leaves the original equipped."""
        require(owner and item.get("owner")==owner,"交出人已不持有这件物品")
        require(recipient["kind"] in ("player","npc","foe") and recipient["id"]!=owner,
                "请指定另一名接收人")
        available=integer(item.get("count",1),1,999999)
        amount=integer(count,1,available)
        if amount==available:
            self.detach_location(item)
            item["owner"]=recipient["id"]
            return
        key=item["id"]
        require(item["kind"] in ("item","prop") and not any(
            not obj.get("removed") and key in (obj.get("inside"),obj.get("owner"),obj.get("parent"))
            for obj in self.things.values()),"有内容物或独立身份的物件不能拆分")
        # Only combine plain, identical supplies. Never infer equivalence from
        # their names or disclose an unidentified enchantment via auto-stacking.
        plain={"id","owner","count","name","model","kind","desc","use","tag"}
        if item.keys()<=plain:
            for other in self.bag(recipient["id"]):
                if ("count" in other and 0<other["count"]<=999999-amount and
                        other==dict(item,id=other["id"],owner=recipient["id"],count=other["count"])):
                    other["count"]+=amount
                    item["count"]=available-amount
                    return
        index=1
        while True:
            suffix="_part"+str(index)
            split=key[:48-len(suffix)]+suffix
            if split not in self.things and split not in self.rooms:
                break
            index+=1
        self.things[split]=dict(deepcopy(item),id=split,count=amount,owner=recipient["id"])
        item["count"]=available-amount

    def relocate(self,e,o,room):
        old=e.get("room")
        before=e.get("at")
        dest=locate(self,room or old,o.get("at"),o.get("map_at"),o.get("level"))
        area,at=dest["room"],dest["at"]
        path=o.get("path")
        trail=o.get("map_path")
        if path is not None:
            require(old==area and isinstance(path,list) and 0<len(path)<=1024 and path[-1]==at and
                    all(in_room(self.rooms[area],point(pt)) for pt in path),"动画路径应在本室且以指定位置结束")
            origin=layout.geometry(self)[1][area]
            trail=[layout.add(origin,pt) for pt in path]
        if trail is not None:
            require(isinstance(trail,list) and 0<len(trail)<=1024 and trail[-1]==dest["map_at"] and
                    old and layout.geometry(self)[0][old]==dest["level"],"地图路径应在同层且以指定位置结束")
            trail=[layout.position(c) for c in trail]
        motion=layout.motion_seats(self,e,trail,area) if trail and o.get("animate") else None
        if e["kind"]=="player":
            if trail and old!=area:
                self.crossed_doors(e,trail)
            if area not in e["visited"]:
                e["visited"].append(area)
        self.detach_location(e)
        e.update(room=area,at=at)
        self.sync_children(e)
        if old!=area or before!=at or trail:
            info=dict(actor=e["id"],internal=True)
            if path:
                info["path"]=path
            to=self.address(o.get("to",e["id"] if e["id"] in self.players else "gm"))
            if trail:
                info.update(map_path=trail,level=dest["level"])
                if motion is not None:
                    info["motion_to"]=list(dict.fromkeys(motion+([] if to=="gm" else to)))
            self.log(f"{e['name']} · {self.rooms[area]['name']} {at}",to,"move",**info)

    def crossed_doors(self,p,trail):
        """Only record actual crossings of drawn passages, never infer a trip from endpoints."""
        plan=layout.geometry(self)
        start=layout.add(plan[1][p["room"]],p["at"])
        steps=[start,*trail]
        _,links=layout.connected(self,p,plan)
        paths={}
        for link in links:
            cells=link["cells"]
            for way,key in ((cells,"door"),(cells[::-1],"back")):
                paths.setdefault(tuple(way[0]),[]).append((way,link[key]))
        for i,cell in enumerate(steps):
            for way,key in paths.get(tuple(cell),[]):
                if steps[i:i+len(way)]==way:
                    self.remember_route(p,self.things[key])

    def animate(self,actor,target,fx,to):
        """A one-shot visual cue. Nothing is spent or inferred from it."""
        require(fx in ANIMATIONS,"请选择受支持的动作画面")
        self.piece(actor)
        self.piece(target)
        viewers=[]
        for pid in to:
            view=self.view(pid)
            drawn={e["id"] for e in layout.projected(view)}
            if actor in drawn and target in drawn:
                viewers.append(pid)
        if viewers:
            self.log("画面 · "+fx,viewers,"animation",internal=True,fx=fx,actor=actor,target=target)
        self.answer.setdefault("animations",[]).append(dict(fx=fx,to=viewers))

    def tracker(self,o,room):
        key=room or "board"
        fights=self.s["fights"]
        old=fights.get(key,{})
        order=o.get("order",old.get("order",[]))
        require(isinstance(order,list),"请提供顺序列表")
        if o["op"]=="peace" or not order:
            if room:
                fights.pop(room,None)
            else:
                fights.clear()
            return
        for pid in order:
            self.piece(pid)
        active=o.get("active",old.get("active")) or ""
        if "active" not in o and active not in order:
            active=""
        values=o.get("init",old.get("init",{}))
        track=dict(order=order,round=integer(o.get("round",old.get("round",1)),0,10**7),
                   active=active,init={k:integer(values[k],-10**6,10**6) for k in order if k in values})
        if "to" in o or "to" in old:
            track["to"]=self.address(o.get("to",old.get("to")))
            require(track["to"]!="gm","仅主持可见时用空席位列表")
        elif not room:
            track["to"]=self.players[:]
        if not room:
            fights.clear()
        fights[key]=track

    def unlink(self,e):
        if e.get("pair"):
            self.things[e.pop("pair")].pop("pair",None)

    def remove_piece(self,e):
        require(e["kind"]!="player","席位保留，隐藏棋子用 display")
        self.unlink(e)
        # Preserve the last location for restoration. Dangling contents,
        # attachments and inventory references are checked at transaction end.
        if e.get("owner"):
            owner=e["owner"]
            self.detach_location(e)
            e["owner"]=owner
        e["removed"]=True
        for key,f in list(self.s["fights"].items()):
            if e["id"] in f["order"]:
                f["order"].remove(e["id"])
                f.get("init",{}).pop(e["id"],None)
                if f.get("active")==e["id"]:
                    f["active"]=""
                if not f["order"]:
                    del self.s["fights"][key]

    def address(self,to,p=None):
        return "gm" if to=="gm" else audience.seats(self,to,getattr(self,"_ruling",None),p and p["id"])

    def apply_ops(self,ops,p=None,source=None):
        require(isinstance(ops,list) and len(ops)<=400,"请分批提交棋盘改动")
        def ref(v):
            if v=="$actor":
                require(p,"需要行动席位")
                return p["id"]
            if v=="$room":
                return (p or source)["room"]
            if v=="$self":
                return source["id"]
            return v
        for o in deepcopy(ops):
            require(isinstance(o,dict) and o.get("op") in OPS,"未识别的棋盘操作 · "+str(o.get("op") if isinstance(o,dict) else o))
            k=o["op"]
            key=ref(o.get("id"))
            to=ref(o.get("to"))
            room=ref(o.get("room"))
            if "to" in o:
                o["to"]=to
            if "by" in o:
                o["by"]=ref(o["by"])
            e=self.things.get(key)
            if k in ("edit","stat","status","give","store","attach","detach","route","relocate","remove",
                     "link","unlink","resource","effect","damage","heal","memory","annotate","reveal","recall",
                     "bind","unbind","extinguish","spend"):
                e=self.piece(key)
            if k in ("design","visual","fit","toggle_armor"):
                appearance.changes(self,k,o,e,key,to)
            elif k=="loadout":
                equipment.change(self,self.player(key),o)
            elif k=="page":
                require(key=="gm" or key in self.players,"找不到笔记或人物卡")
                section=string(o["key"],80)
                require("\n" not in section,"标题不可换行")
                notes=self.s.setdefault("pages",{}).setdefault(key,{})
                if o["text"]=="":
                    notes.pop(section,None)
                else:
                    notes[section]=string(o["text"],12000)
            elif k in ("journal","note"):
                self.log(o["text"],self.address(to or "gm",p),"dm")
            elif k=="share":
                audience.share(self,getattr(self,"_ruling",None),to)
            elif k=="memory":
                self.remember(key,o["text"])
            elif k=="flag":
                self.s["flags"][string(o["key"],80)]=o["value"]
            elif k=="clock":
                require(("set" in o)!=("seconds" in o),"指定时间或增减秒数")
                self.s["clock"]=integer(o["set"] if "set" in o else self.s["clock"]+integer(o["seconds"],-10**10,10**10),0,10**10)
            elif k=="ended":
                require(type(o["value"]) is bool,"请指定布尔值")
                self.s["ended"]=o["value"]
            elif k in ("track","fight","peace"):
                self.tracker(o,room)
            elif k=="spend":
                attr=string(o["cost"],40)
                turn=e.setdefault("turn",{})
                if attr=="move" or "amount" in o:
                    turn[attr]=turn.get(attr,e.get("speed",0) if attr=="move" else 0)-integer(o["amount"],-99999,99999)
                elif attr!="free":
                    turn[attr]=False
            elif k in ("resource","effect"):
                data=e.setdefault("resources" if k=="resource" else "effects",{})
                field=string(o["key"],80)
                if "delta" in o:
                    data[field]=integer(data.get(field,0),-10**9,10**9)+integer(o["delta"],-10**9,10**9)
                elif o["value"] is None:
                    data.pop(field,None)
                else:
                    data[field]=o["value"]
            elif k in ("roll","hit","damage","heal"):
                self.calculation(o,e,p)
            elif k=="clear_vote":
                self.s["vote"]={}
            elif k in ("check","offer","dismiss","dice_policy"):
                self.prompt(o,to)
            elif k in ("edit","stat","status"):
                attrs=o["set"]
                require(isinstance(attrs,dict) and not STRUCTURAL.intersection(attrs),"编号、归属、显示与位置用专用操作")
                if "kind" in attrs:
                    require((attrs["kind"]=="player")== (e["kind"]=="player"),"不能转换席位身份")
                e.update(attrs)
                if e.get("pair") and "open" in attrs:
                    self.things[e["pair"]]["open"]=attrs["open"]
            elif k=="extinguish":
                e.update(fire=integer(o.get("residual",0),0,3))
            elif k in ("bind","unbind"):
                name=ident(o["key"])
                commands=e.setdefault("commands",{})
                if k=="bind":
                    commands[name]=o["command"]
                else:
                    commands.pop(name,None)
            elif k=="formation":
                # Only explicit miniatures. Never recreate losses or unpack cargo.
                plan=self.s["meta"].get("formations",{}).get(o["key"])
                require(plan and plan["room"] in self.rooms,"没有这组预设站位")
                ids=o["ids"]
                require(isinstance(ids,list) and 0<len(ids)<=400 and len(set(ids))==len(ids),"请逐一指定不重复的棋子")
                for tag in ids:
                    obj=self.piece(tag)
                    require(obj.get("room") and not obj.get("parent"),"只移动独立棋子 · "+tag)
                    mark=plan["marks"].get(tag)
                    require(mark,"预设没有此棋子 · "+tag)
                    self.relocate(obj,{"at":mark[:2]},plan["room"])
                    if len(mark)>2:
                        obj["yaw"]=mark[2]
            elif k in ("route","relocate","detach"):
                self.relocate(e,o,room)
            elif k in ("give","store","attach"):
                require(e["kind"]!="player" and not e.get("pair") and key!=to,"席位或双向门请先处理位置或链接")
                parent=self.piece(to)
                if k=="give" and "count" in o:
                    self.give_count(e,parent,ref(o.get("owner",p and p["id"])),o["count"])
                    continue
                self.detach_location(e)
                if k=="attach":
                    e.update(room=parent["room"],at=parent["at"][:],parent=to,socket=ident(o["socket"]))
                    self.sync_children(e)
                else:
                    e["owner" if k=="give" else "inside"]=to
            elif k in ("spawn","grant"):
                d=o["entity"]
                i=ident(d["id"])
                require(i not in self.things and d.get("kind")!="player","编号已占用或种类错误")
                d.setdefault("kind","item" if k=="grant" else "prop")
                d.setdefault("model","relic")
                if k=="grant":
                    self.detach_location(d)
                    d.update(owner=self.piece(to)["id"])
                elif not (d.get("owner") or d.get("inside")):
                    d["room"]=ref(d.get("room",room or "$room"))
                self.things[i]=d
            elif k=="remove":
                self.remove_piece(e)
            elif k=="restore":
                require(e and e.get("removed"),"没有这个已撤下的物件")
                e.pop("removed")
                if "at" in o or "map_at" in o:
                    self.relocate(e,o,room)
            elif k=="link":
                other=self.piece(o["other"])
                require(not e.get("pair") and not other.get("pair") and e is not other,"请先断开旧链接")
                e["pair"]=other["id"]
                other.update(pair=key,open=bool(e.get("open")))
            elif k=="unlink":
                self.unlink(e)
            elif k=="room":
                r=o["area"]
                require(r["id"] not in self.rooms,"地点编号已占用")
                self.rooms[ident(r["id"])]=dict({"floor":"场景","theme":"manor","decor":[],"intro":r["name"]},**r)
            elif k in ("set_room","patch_scene","weather"):
                r=self.rooms[key if k=="set_room" else room]
                if k=="set_room":
                    require("id" not in o["set"],"不能修改地点编号")
                    r.update(o["set"])
                elif k=="patch_scene":
                    r["decor"]=o["decor"]
                else:
                    r.update({v:o[v] for v in ("energy","fog","light","tint") if v in o})
            elif k=="fx":
                actor=ref(o.get("actor","$actor"))
                recipients=self.address(to if to is not None else ("self" if p else actor),p)
                require(recipients!="gm","请给画面选择玩家席位")
                self.animate(actor,ref(o["target"]),o["fx"],recipients)
            elif k in ("zone","unzone"):
                self.zone(o,key,room,ref(o.get("focus")),self.address(to,p) if "to" in o else None)
            elif k=="display":
                require(key in self.rooms or key in self.s.get("zones",{}) or (e and not e.get("removed")),"显示目标不存在")
                require(o["visible"] is None or type(o["visible"]) is bool,"显示状态应为布尔值或 null")
                for pid in self.address(to,p):
                    display=self.player(pid).setdefault("display",{})
                    if o["visible"] is None:
                        display.pop(key,None)
                    else:
                        display[key]=o["visible"]
            elif k in ("reveal","recall","annotate"):
                viewer=self.player(to)
                if k=="reveal":
                    if key not in viewer["known"]:
                        viewer["known"].append(key)
                    viewer.setdefault("display",{}).pop(key,None)
                elif k=="recall":
                    viewer["known"]=[v for v in viewer["known"] if v!=key]
                    viewer["observed"].pop(key,None)
                    viewer.setdefault("display",{}).pop(key,None)
                else:
                    detail=viewer["observed"].setdefault(key,{})
                    detail["detail"]=string(o["text"],1800)
                    for attr in ("variant","focus"):
                        if o.get(attr):
                            detail[attr]=string(o[attr],64)
                    self.log(detail["detail"],to,"inspect",internal=True,target=key)
                    if o.get("close_parts"):
                        validate_parts(o["close_parts"])
                        detail["close_parts"]=o["close_parts"]
            elif k in ("camera","ping"):
                viewer=self.player(to) if k=="camera" else None
                room=viewer["room"] if viewer else room
                at=point(o.get("at",viewer and viewer["at"]))
                require(in_room(self.rooms[room],at),"标记超出场景")
                if viewer:
                    lens={"at":at}
                    for attr,lo,hi in (("pitch",18,83),("yaw",-360,360),("zoom",.65,3)):
                        if attr in o:
                            number(o[attr],lo,hi)
                            lens[attr]=o[attr]
                    if "grid" in o:
                        lens["grid"]=bool(o["grid"])
                    self.log("镜头",to,"camera",camera=lens)
                else:
                    self.log(o.get("text","标记"),self.address(to or room,p),"pin",at=at)
            elif k=="play":
                self.act(ref(o["actor"]),o["command"])
            else:
                raise RuleError("操作缺少实现 · "+k)
