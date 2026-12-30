"""Validated data operations for module hooks, host tools and bounded agent replies."""
from copy import deepcopy
import json
from . import layout
from . import appearance
from .catalog import MODELS, OPS, ABILITIES
from .scenery import validate_art, number, color
from .zones import validate_zone
from .primitives import (RuleError, require, dist, distance, footprint, ident, in_room, integer,
                         notation, parse_roll, point, string, walk)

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
        for land in r.get("terrain",{}).get("platforms",[]):
            number(land["height"],.05,3.)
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
        if "desc" in e:
            string(e["desc"],1800)
        if e["kind"] in ("player","foe"):
            integer(e["hp"],0,9999)
            integer(e["maximum"],0,9999)
            require(e["hp"]<=e["maximum"],"生命超出上限")
            require(e["hp"]>0 or e["kind"]=="player","敌人生命不能为零")
            integer(e.get("swings",1),1,6)
            parse_roll(e.get("damage","1d6"))
            integer(e.get("hit",4),-30,40)
            integer(e.get("ac",12),0,100)
            integer(e.get("speed",30),0,200)
        if e["kind"]=="player":
            require(key in s["players"],"席位只能通过加入建立")
            if e["equip"]:
                require(s["things"][e["equip"]].get("owner")==key,"手持物不在背包内")
            for attr in ("slots","wrath","arrows","hd_left","level","base"):
                integer(e[attr],0,9999)
            require(e["maximum"]<=e["base"] and e["slots"]<=e["slot_max"] and e["wrath"]<=e["wrath_max"],"角色资源超过上限")
            require(e["hp"]>0 or e["dead"] or e["prone"],"零生命人物应倒地")
        if e.get("owner"):
            require(e["owner"] in s["players"] and not e.get("room") and e["kind"]!="player","归属错误")
        elif e.get("inside"):
            require(s["things"][e["inside"]]["kind"]=="container" and not s["things"][e["inside"]].get("removed"),"容器无效")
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
        if e["kind"]=="door":
            integer(e.get("sight",15),0,30)
        if e.get("weapon_spec"):
            spec=e["weapon_spec"]
            parse_roll(spec["damage"])
            integer(spec.get("hit",0),-30,30)
            if spec.get("ranged"):
                integer(spec["range"],5,800)
                ident(spec["ammo"])
        if e["kind"]=="player":
            require(all(k in ABILITIES for k in e["spells"]),"未知技能")
            require(isinstance(e["talents"],dict) and len(e["talents"])<=24,"技能表格式错误")
            for mod in e["talents"].values():
                integer(mod,-30,30)
            integer(e["hd"],2,100)
            integer(e["speed"],5,200)
            integer(e["level"],1,20)
            integer(e["dc"],1,40)
            integer(e["face"],0,3)
            require(isinstance(e["turn"],dict) and isinstance(e["effects"],dict),"角色状态类型错误")
        require(len(e.get("commands",{}))<=16,"每件物品最多提供 16 个扩展动作")
        for cid,v in e.get("commands",{}).items():
            ident(cid)
            string(v["label"],40)
            require(type(v.get("dm_only",False)) is bool,"主持专用标记应为布尔值")
            require(v.get("scope","either") in ("scene","carried","held","either"),"扩展动作适用位置无效")
            require(v.get("cost","interact") in ("interact","action","bonus","free"),"扩展动作消耗无效")
            require(isinstance(v.get("ops"),list),"指令缺少操作列表")
        for k,value in e.get("on",{}).items():
            require(isinstance(value,list) and all(o.get("op") in OPS or o.get("op") in HOOKS for o in value),"未知事件操作 "+k)
    layout.state_geometry(s)
    for key in s["players"]:
        p=s["things"][key]
        require(p["kind"]=="player" and not p.get("removed"),"不能删除席位")
    for room,f in s["fights"].items():
        require(not f["active"] or f["active"] in f["order"],"先攻表失效")
        for k in f["order"]:
            e=s["things"][k]
            require(e.get("room")==room and (not e.get("removed") or e.get("dead")),"请先结束交锋再跨区调度")
    require(len(json.dumps(s,ensure_ascii=False))<8_000_000,"桌面状态过大，请归档")

HOOKS={"exit_party","harm","once","if","discover","spawn_near","alert","action","milestone","ending","reveal_all","dc","gift"}
STAT_KEYS=set("hp base maximum ac speed init hit damage dc con talents spells slots slot_max wrath wrath_max hd hd_left second arrows level prone weapon".split())

class Director:
    def trigger(self,when,e,p):
        ops=e.get("on",{}).get(when,[])
        if ops:
            self.apply_ops(ops,p,e)
        return bool(ops)

    def apply_ops(self,ops,p=None,source=None,depth=0):
        """In-place on a private copy. The store commits the entire list or none of it."""
        require(isinstance(ops,list) and len(ops)<=80 and depth<=8,"操作过多或嵌套过深")
        require(getattr(self,"op_budget",0)+len(ops)<=400,"级联操作过多")
        self.op_budget=getattr(self,"op_budget",0)+len(ops)
        def run(children):
            self.apply_ops(children,p,source,depth+1)
        def ref(v):
            if v=="$actor":
                require(p,"需要行动者")
                return p["id"]
            if v=="$room":
                return (p or source)["room"]
            if v=="$self":
                return source["id"]
            return v
        for o in ops:
            require(isinstance(o,dict),"操作格式错误")
            k=o["op"]
            require(k in OPS or k in HOOKS,"不支持此主持操作")
            key=ref(o.get("id"))
            e=self.things.get(key)
            to=ref(o.get("to"))
            room=ref(o.get("room"))
            if k in ("edit","remove","give","attach","detach","stat","effect","memory","relocate","reveal","reveal_all","link","route","alert"):
                require(e and not e.get("removed"),"对象不存在")
            if k in ("tactic","damage","bind","unbind","perceive","annotate","status","recall"):
                require(e and not e.get("removed"),"指定对象不存在")
            if k in ("design","visual","fit","toggle_armor"):
                appearance.changes(self,k,o,e,key,to)
            elif k=="page":
                require(key=="gm" or key in self.players,"找不到笔记或人物卡")
                section=string(o["key"],80)
                require("\n" not in section,"标题不可换行")
                notes=self.s.setdefault("pages",{}).setdefault(key,{})
                if o["text"]=="":
                    notes.pop(section,None)
                else:
                    notes[section]=string(o["text"],12000)
                require(len(notes)<=200,"笔记章节太多")
            elif k=="journal":
                require(to in self.players or to in self.rooms,"请指定玩家或在场房间")
                self.log(o["text"],to,"dm")
            elif k=="zone":
                self.add_zone(key,room,o["at"],o["kind"],o["radius"],o.get("duration",0),o.get("name",""),
                              o.get("color",""),ref(o.get("focus")))
            elif k=="unzone":
                self.clear_zone(key)
            elif k=="extinguish":
                require(e and not e.get("removed") and e.get("fire") and e.get("room"),"没有正在燃烧的物件")
                stage=integer(o["residual"],0,1)
                e.update(burn=self.s["clock"] if stage else None,fire=stage,skin="soot")
                msg="外缘的火灭了，里面仍然冒着火苗。" if stage else "明火熄灭，黑水沿着木纹淌下来。"
                self.log(msg,e["room"],"world",target=e["id"],fx="water")
                if p:
                    self.trigger("douse",e,p)
            elif k=="dice_policy":
                require(type(o["physical"]) is bool,"实体骰选项需要布尔值")
                self.s["physical"]=o["physical"]
                self.log("桌主允许在个人检定时报实体骰点数。" if o["physical"] else "桌主已切换为仅使用团桌投骰。","team","info")
            elif k in ("bind","unbind"):
                cid=ident(o["key"])
                actions=e.setdefault("commands",{})
                if k=="bind":
                    actions[cid]=deepcopy(o["command"])
                else:
                    require(cid in actions,"未绑定这个动作")
                    del actions[cid]
            elif k=="tactic":
                require(e["kind"]=="foe" and o["strategy"] in ("threat","finish","hold"),"指定敌人及有效策略")
                target=o.get("focus")
                require(not target or target in self.players,"未找到优先目标")
                e.update(strategy=o["strategy"],focus=target)
            elif k=="weather":
                r=self.rooms[room]
                if "light" in o:
                    require(o["light"] in ("bright","dim"),"照明等级应为 bright 或 dim")
                for prop in ["fog","light","energy","tint"]:
                    if prop in o:
                        r[prop]=o[prop]
            elif k=="grant":
                d=deepcopy(o["entity"])
                i=ident(d["id"])
                require(i not in self.things and d.get("kind","item")=="item","新道具编号已占用或种类无效")
                d.update(kind="item")
                self._carry(d,self.player(to))
                self.things[i]=d
            elif k=="spend":
                cost=o["cost"]
                require(cost in ("action","bonus","interact","react","free"),"动作类型无效")
                self.spend(self.player(key),cost)
            elif k=="damage":
                require(sum(field in o for field in ("expr","amount","roll_key"))==1,
                        "伤害需要 expr、amount、roll_key 其中一项")
                strike=None
                if "roll_key" in o:
                    # The original event already records the roll for its own
                    # audience. Never repeat a private die in a public log.
                    request=getattr(self,"_ruling",None) or {}
                    prior=request.get("dm_rolls",{}).get(string(o["roll_key"],64))
                    require(prior,"本次请求中没有这个骰面")
                    amount=max(0,prior["dice"]["total"])
                elif "amount" in o:
                    amount=integer(o["amount"],0,9999)
                else:
                    strike=self.dice.roll(o["expr"])
                    amount=max(0,strike["total"])
                if e["kind"]=="player":
                    self.damage_player(e,amount,strike)
                else:
                    require(e.get("room") and (e["kind"]=="foe" or e.get("durability")),"目标不能受伤")
                    self.wound(e,amount,o.get("type","untyped"),strike)
                    self.check_end(e["room"])
            elif k=="perceive":
                reach=integer(o.get("range",30),0,300)
                if o.get("remember"):
                    for witness in self.witnesses(e,reach,o.get("sight",True),o.get("hearing",False)):
                        if witness["id"] not in self.players:
                            self.remember(witness["id"],o["text"])
                audience=[]
                for observer in self.party(e["room"]):
                    if observer["hp"]<=0 or distance(e,observer["at"])>reach:
                        continue
                    seen=o.get("sight",True) and self.visible(observer,e) and self.clear(observer,e)
                    if seen or o.get("hearing",False) and not observer["effects"].get("deaf"):
                        audience.append(observer["id"])
                if audience:
                    self.log(o["text"],audience,"dm")
            elif k=="status":
                who=self.player(key)
                attrs=o["set"]
                require(set(attrs)<={"face","model","name","role","hue","cantrips","areas","desc"},"无效外观字段")
                if "face" in attrs:
                    integer(attrs["face"],0,3)
                if "role" in attrs:
                    string(attrs["role"],22)
                if "name" in attrs:
                    string(attrs["name"],12)
                who.update(deepcopy(attrs))
            elif k=="recall":
                viewer=self.player(to)
                forget={key}
                for clue in e.get("clues",[]):
                    forget.add(clue["key"])
                    forget.update(op["id"] for op in clue.get("ops",[]) if op.get("op")=="discover")
                viewer["known"]=[v for v in viewer["known"] if v not in forget]
                viewer["observed"].pop(key,None)
                viewer["tried"]={i:v for i,v in viewer["tried"].items() if not i.startswith(key+"/")}
            elif k=="annotate":
                viewer=self.player(to)
                require(self.visible(viewer,e),"该玩家目前看不到目标")
                detail=string(o["text"],1800)
                viewer["observed"].setdefault(key,{})["detail"]=detail
                self.log(string(o["label"],48)+" · "+detail,to,"inspect",target=key)
            elif k in ("ping","camera"):
                viewer=self.player(to) if k=="camera" else None
                if viewer:
                    room=viewer["room"]
                require(room in self.rooms,"目标地点不存在")
                focus=point(o.get("at",viewer and viewer["at"]))
                require(in_room(self.rooms[room],focus),"标记超出场景")
                if k=="ping":
                    self.log(o.get("text","主持人标记了一个位置。"),to or room,"pin",at=focus)
                else:
                    lens={"at":focus}
                    for param,lo,hi in (("pitch",18,83),("yaw",-360,360),("zoom",.65,3)):
                        if param in o:
                            number(o[param],lo,hi)
                            lens[param]=o[param]
                    if "grid" in o:
                        lens["grid"]=bool(o["grid"])
                    self.log("主持人指向了场景中的一处位置。",to,"camera",camera=lens)
            elif k=="once":
                flag=ident(o["key"])
                if not self.s["flags"].get(flag):
                    self.s["flags"][flag]=True
                    run(o["ops"])
            elif k=="if":
                hit=self.s["flags"].get(o["key"],False)==o.get("value",True)
                run(o["then"] if hit else o.get("else",[]))
            elif k=="dc":
                require(p and source,"仅限场景检定")
                if self.observe(p,source,o):
                    run(o["then"])
            elif k=="milestone":
                lv=integer(o["level"],2,20)
                for q in self.party():
                    if lv<=q["level"] or q["dead"]:
                        continue
                    gain=(q["hd"]//2+1+q["con"])*(lv-q["level"])
                    q.update(level=lv,hp=q["hp"]+gain if q["hp"] else 0,base=q["base"]+gain,
                             maximum=q["maximum"]+gain,hd_left=q["hd_left"]+lv-q["level"])
                    if q["slot_max"]:
                        q["slot_max"]+=1
                        q["slots"]+=1
                    self.log(f"{q['name']}达到里程碑 · {lv} 级。","team","party")
            elif k=="harm":
                damage=self.dice.roll(o["expr"])
                self.damage_player(self.player(key),max(0,damage["total"]),damage)
            elif k=="exit_party":
                if all(x["room"]==p["room"] or x["dead"] for x in self.party()):
                    run([dict(op="milestone",level=o["level"]),dict(op="ending",text=o["text"])])
                else:
                    self.log(p["name"]+"已到出口，等待其余同伴。","team","party")
            elif k=="ending":
                self.log(o["text"],"team","dm")
                self.s["ended"]=True
                self.s["fights"].clear()
                self.s["pending"].clear()
                self.s["vote"]={}
            elif k=="room":
                r=deepcopy(o["area"])
                require(r["id"] not in self.rooms,"地点已有同名编号")
                r.setdefault("floor","场景")
                r.setdefault("theme","manor")
                r.setdefault("decor",[])
                self.rooms[ident(r["id"])]=r
            elif k=="set_room" or k=="patch_scene":
                r=self.rooms[room if k=="patch_scene" else key]
                updates=dict(decor=o["decor"]) if k=="patch_scene" else o["set"]
                require("id" not in updates,"不能变更地点编号")
                r.update(deepcopy(updates))
            elif k in ("spawn","spawn_near","gift"):
                d=deepcopy(o["entity"])
                i=ident(d["id"])
                require(i not in self.things and d.get("kind")!="player","编号已存在或种类错误")
                d.setdefault("kind","prop")
                d.setdefault("model","relic")
                if k=="gift":
                    self._carry(d,p)
                else:
                    d["room"]=ref(d.get("room","$room"))
                    if k=="spawn_near":
                        anchor=self.things[ref(o["anchor"])] if o.get("anchor") else p
                        require(anchor and anchor.get("room")==d["room"],"缺少同处一地的参照物")
                        d["at"]=self.free_at(d["room"],anchor["at"],adjacent=True)
                self.things[i]=d
            elif k=="edit":
                update=o["set"]
                reserved={"id","at","owner","room","inside","removed","parent","pair"}
                require(e["kind"]!="player" and not reserved.intersection(update) and update.get("kind")!="player","请使用专用操作修改归属、坐标或角色")
                require(not self.active_fight(e) or "kind" not in update,"交锋中不能更换身份")
                e.update(deepcopy(update))
                if e.get("pair") and "open" in update:
                    self.things[e["pair"]]["open"]=e["open"]
            elif k=="remove":
                require(e["kind"]!="player" and (not self.active_fight(e) or e["kind"]!="foe"),"不能删除玩家或参战敌人")
                if e.get("pair"):
                    self.things[e["pair"]].pop("pair",None)
                self._release(e)
                e["removed"]=True
            elif k=="link":
                other=self.things[o["other"]]
                require(not e.get("pair") and not other.get("pair") and e is not other,"出口已连接")
                e.update(pair=other["id"])
                other.update(pair=key,open=bool(e.get("open")))
            elif k=="give":
                require(e["kind"]=="item" or e.get("portable"),"该物件不可携带")
                self._carry(e,self.player(to))
            elif k in ("attach","detach"):
                require(e["kind"] in ("item","prop"),"只允许附着物品")
                if k=="attach":
                    parent=self.things[to]
                    self._put(e,parent["room"],parent["at"])
                    e.update(parent=to,socket=ident(o["socket"]))
                else:
                    self._put(e,room,point(o["at"]))
            elif k in ("route","relocate"):
                require(e.get("room"),"不在场景中")
                dest=point(o["at"])
                old=e["room"]
                if k=="route":
                    if e["kind"]=="player":
                        self.eligible(e)
                        self.move(e,self.path(e,dest),False)
                        continue
                    route=walk(self.rooms[old],self.block(old,key),e["at"],[dest])
                    self.log(e["name"]+"移动。",old,"move",actor=key,path=route)
                else:
                    require(not self.active_fight(e) and room not in self.s["fights"] and key not in self.s["pending"],"调度前需结束交锋和待决事项")
                    require(tuple(dest) not in self.block(room,key) and in_room(self.rooms[room],dest),"目的地被占据")
                    e["room"]=room
                    if key in self.players and room not in e["visited"]:
                        e["visited"].append(room)
                e["at"]=dest
                self.sync_children(e)
            elif k=="stat":
                attrs=o["set"]
                require(e["kind"] in ("player","foe","npc"),"请用 edit 设置道具属性")
                require(set(attrs)<=STAT_KEYS and not e.get("dead"),"不可调整该属性")
                if "hp" in attrs:
                    require(attrs["hp"]>0,"使用专门的伤害效果处理倒地")
                e.update(deepcopy(attrs))
                if "hp" in attrs and e["kind"]=="player":
                    self.restore(e,0)
            elif k=="effect":
                name=ident(o["key"])
                if name=="damage":
                    self.damage_player(self.player(key),integer(o["value"],1,999))
                elif name=="heal":
                    self.restore(self.player(key),integer(o["value"],1,999))
                else:
                    effects=e.setdefault("effects",{})
                    if o["value"] is None:
                        effects.pop(name,None)
                    else:
                        effects[name]=o["value"]
            elif k=="flag":
                self.s["flags"][ident(o["key"])]=o["value"]
            elif k=="memory":
                self.remember(key,o["text"])
            elif k in ("reveal","discover","reveal_all"):
                if k=="reveal_all":
                    e["hidden"]=False
                else:
                    q=self.player(to) if k=="reveal" else p
                    require(q and e,"无法揭示此物")
                    if key not in q["known"]:
                        q["known"].append(key)
            elif k=="note":
                self.log(o["text"],to or "gm","dm")
            elif k=="clock":
                require(not self.s["fights"],"交战期间按轮计时")
                self.advance(integer(o["seconds"],1,86400))
            elif k=="roll":
                d=self.dice.roll(o["expr"],o.get("mode",0))
                self.log(o.get("label","投骰")+" · "+notation(d),to or "gm","roll",dice=d)
            elif k in ("fight","peace"):
                if k=="fight":
                    self.begin(room)
                else:
                    self.finish(room,"交锋暂停。")
            elif k=="alert":
                require(e["kind"]=="prop" and "hp" in e,"无法唤醒")
                e.update(kind="foe",hidden=False)
                self.begin(e["room"])
            elif k=="suggest":
                from .intents import prompt_proposal,scene_stamp
                q=self.player(to)
                cmd,label=prompt_proposal(self,q,o["command"])
                self.ticket(q,"suggest",label,{"yes":"按此行动","cancel":"取消"},command=cmd,stamp=scene_stamp(self,q,cmd))
                self.log("行动建议 · "+label,to,"dm")
            elif k in ("offer","check"):
                q=self.player(to)
                require(not q["dead"],"角色已经死亡")
                label=string(o["label"],300)
                if k=="check":
                    mode=integer(o.get("mode",0),-1,1)
                    parse_roll(o["expr"],mode)
                    dc=integer(o["dc"],1,80)
                    choices={"roll":"投骰","cancel":"放弃"}
                    if o.get("required"):
                        choices.pop("cancel")
                    self.ticket(q,k,label,choices,expr=o["expr"],dc=dc,mode=mode,plan=deepcopy(o),room=q["room"])
                else:
                    self.ticket(q,k,label,{"yes":"确认","cancel":"取消"},plan=deepcopy(o),room=q["room"])
                self.log(label,to,"dm")
            elif k=="play":
                require(not depth and p is None,"不可在玩家事件中代理行动")
                self.act(ref(o["actor"]),o["command"])
            elif k=="action":
                self.ask(p,o["text"],source)

    def sync_children(self,e):
        for d in self.things.values():
            if d.get("parent")==e["id"]:
                d.update(room=e["room"],at=e["at"][:])
                self.sync_children(d)
