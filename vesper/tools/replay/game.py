"""Player verbs, pending decisions and party interaction."""
import secrets
from copy import deepcopy
from server.world import World, fields
from .inventory import Inventory
from .director import Director
from .combat import Combat
from .zones import Zones,covers
from server.primitives import (RuleError, require, string, ident, point, integer, dist, distance, in_room,
                         neighbors, notation, walk, footprint)
from .catalog import ABILITIES, RULES, NEAR_ACTIONS, VERBS
from server.threshold import doorway
from server import layout

class Game(World,Combat,Director,Inventory,Zones):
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

    def lit(self,p):
        return bool(self.rooms[p["room"]].get("light","dim")=="bright" or p["effects"].get("light") or
                    any(covers(z,p["at"]) for z in self.zones(p["room"],"light")) or
                    any((e.get("lit") or e.get("fire") or e.get("effects",{}).get("light"))
                        and self.visible(p,e) and distance(e,p["at"])<=15 and self.clear(p,e)
                        for e in self.here(p["room"])))

    def public_entity(self,p,e):
        obj=super().public_entity(p,e)
        if e.get("owner") and "detail" in e:
            obj["detail"]=e["detail"]
        return obj

    def sheet_gear(self,p,private):
        pid=p["id"]
        weapon=self.armament(p)
        if weapon.get("ranged"):
            private["arrows"]=sum(e.get("count",1) for e in self.bag(pid) if e.get("tag")==weapon["ammo"])
            private["abilities"]["shoot"]=[self.things[p["equip"]]["name"],weapon["range"],"动作",f"射击 · {weapon['damage']}。每次射击消耗一支弩矢。"]
            private["spells"]=list(dict.fromkeys(p["spells"]+["shoot"]))
        elif weapon:
            private.update(hit=weapon.get("hit",p["hit"]),damage=weapon["damage"],weapon=self.things[p["equip"]]["name"])
        elif not p.get("shield") and not p["equip"] and p.get("versatile"):
            private.update(damage=p["versatile"],weapon=p["weapon"]+" · 双手")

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

    def spend_time(self,p,seconds=6):
        if p["room"] not in self.s["fights"]:
            # No wall-clock billing for reading, latency, or simultaneous combats.
            self.advance(seconds)


    def move(self,p,path,confirmed):
        if not path:
            return True
        f=self.active_fight(p)
        costs=self.path_costs(p,path)
        if f:
            require(sum(costs)<=p["turn"]["move"],"剩余移动力不足")
        progress=[]
        for step,cost in zip(path,costs):
            if not self.opportunity(p,step,confirmed):
                if progress:
                    self.log(p["name"]+"停步。",p["room"],"move",actor=p["id"],path=progress)
                return False
            p["at"]=step
            self.sync_children(p)
            if f:
                p["turn"]["move"]-=cost
            progress.append(step)
            for obj in self.here(p["room"]):
                if obj.get("on",{}).get("near") and distance(obj,step)<=obj.get("radius",5):
                    self.trigger("near",obj,p)
                    if not f and self.active_fight(p) or self.s["pending"].get(p["id"]) or not p["hp"]:
                        self.log(f"{p['name']}停在{obj['name']}旁。",p["room"],"move",actor=p["id"],path=progress)
                        return False
        self.log(f"{p['name']}移动 {len(path)*5} 尺。",p["room"],"move",actor=p["id"],path=progress)
        if not f:
            self.spend_time(p,max(1,(sum(costs)*6+p["speed"]-1)//p["speed"]))
        return True

    def reach(self,p,e,confirmed):
        if distance(e,p["at"])<=5:
            return True
        require(not self.active_fight(p),"战斗中请先靠近到 5 尺内")
        return self.move(p,self.path(p,near=e),confirmed)

    def observe(self,p,e,rule):
        """One secret roll per observer and observation condition. Never a public roll event."""
        skill=rule.get("skill","察觉")
        mode=0 if self.lit(p) or not rule.get("visual",True) else -1
        token=f"{e['id']}/{rule.get('key',skill)}/{mode}"
        if token in p["tried"]:
            return p["tried"][token]
        bonus=p["talents"].get(skill,0)
        d=self.dice.roll(f"1d20{bonus:+d}",mode)
        ok=d["total"]>=rule["dc"]
        p["tried"][token]=ok
        self.log(f"暗骰 {p['id']} {token} · {notation(d)} 对 {rule['dc']}","gm","secret",dice=d)
        return ok

    def inspect(self,p,e,remote=False):
        require(self.clear(p,e),"雾气或障碍挡住了视线，无法细看。")
        self.spend(p,"action")
        msg=e.get("detail",e.get("desc",e["name"]+"，没有看出更多细节。"))
        if e["kind"]=="container" and not e.get("open"):
            msg=e.get("exterior",e.get("desc",e["name"]))
        if remote:
            msg=e.get("desc") or e["name"]
        if e.get("fire"):
            msg+="\n"+("火势已向四周蔓延，能看见两处火头。" if e["fire"]==2 else "还有一处明火在燃烧。")
        elif e.get("ruined") or e.get("skin")=="soot":
            msg+="\n焦黑的表面看不到明火。"
        obs=p["observed"].setdefault(e["id"],{})
        for fact in e.get("clues",[]):
            if remote and (not fact.get("visual",True) or distance(e,p["at"])>fact.get("range",5)):
                continue
            if fact["key"] in p["known"] or self.observe(p,e,fact):
                if fact["key"] not in p["known"]:
                    p["known"].append(fact["key"])
                    self.apply_ops(fact.get("ops",[]),p,e)
                msg+="\n"+fact["text"]
                if fact.get("variant"):
                    obs["variant"]=fact["variant"]
                if fact.get("close_parts"):
                    obs["close_parts"]=deepcopy(fact["close_parts"])
                if fact.get("focus"):
                    obs["focus"]=fact["focus"]
        if not remote or "detail" not in obs or obs.get("remote"):
            obs.update(detail=msg,remote=remote)
        self.log(f"{e['name']} · {msg}",p["id"],"inspect",target=e["id"],actor=p["id"])
        self.spend_time(p)
        self.trigger("gaze" if remote else "inspect",e,p)

    def toggle(self,p,e,opened):
        require(e["kind"] in ("door","container"),"这里没有可开合的部件")
        require(bool(e.get("open"))!=opened,"开合状态已改变")
        if opened and e.get("locked"):
            has_key=any(v["id"]==e.get("key") for v in self.bag(p["id"]))
            require(has_key,"锁着。可以找钥匙，或请主持人裁定其他办法。")
            e["locked"]=False
        self.spend(p,"interact")
        e["open"]=opened
        if e.get("pair"):
            other=self.things[e["pair"]]
            other.update(open=opened,locked=False)
            if self.party(other["room"]):
                self.log(other["name"]+("开了。" if opened else "合上了。"),other["room"],"world")
        self.log(f"{p['name']}"+("打开了" if opened else "关上了")+e["name"]+"。",p["room"],"world",
                 actor=p["id"],target=e["id"],fx="open" if opened else "close")
        self.spend_time(p)
        if e["kind"]=="door" and opened:
            witnesses={}
            for viewer in self.party(p["room"]):
                if not self.visible(viewer,e):
                    continue
                slice_=doorway(self,viewer,e)
                if slice_ and slice_["objects"]:
                    glimpses=[f"{x['feet']} 尺处的{x['name']}" for x in slice_["objects"][:3]]
                    line="门里能看见"+"、".join(glimpses)+"。"
                    witnesses.setdefault(line,[]).append(viewer["id"])
            for line,audience in witnesses.items():
                self.log(line,audience,"story")
        if e["kind"]=="container":
            found=[]
            if opened:
                for d in self.things.values():
                    if d.get("inside")==e["id"] and not d.get("removed"):
                        d.pop("inside")
                        d.update(at=e["at"][:],room=e["room"],parent=e["id"],socket="shelf",block=False)
                        if not d.get("hidden"):
                            found.append(d["name"])
                self.log("里面有"+"、".join(found)+"。" if found else "里面是空的。",p["room"],"story")
            else:
                for d in self.things.values():
                    if d.get("parent")==e["id"] and d.get("socket")=="shelf":
                        d.pop("parent")
                        d.pop("socket")
                        d.pop("at")
                        d.pop("room")
                        d["inside"]=e["id"]
        self.trigger("open" if opened else "close",e,p)

    def landing(self,dest):
        """Prefer walking straight through the opening before trying free sides."""
        if dest.get("wall") in layout.NORMAL:
            dx,dz=layout.NORMAL[dest["wall"]]
            inside=layout.add(dest["at"],(-dx,-dz))
            if in_room(self.rooms[dest["room"]],inside) and tuple(inside) not in self.block(dest["room"]):
                return inside
        return self.free_at(dest["room"],dest["at"],adjacent=True)

    def enter(self,p,e,c):
        require(e["kind"]=="door" and e.get("open") and e.get("pair"),"需要先打开门")
        dest=self.things[e["pair"]]
        old=p["room"]
        room=dest["room"]
        require(not any(self.s["pending"].get(a["id"],{}).get("kind")=="initiative"
                        for a in self.party(room)),"先攻尚未排定，请稍候")
        levels,origins,paths=layout.geometry(self)
        path=paths.get(e["id"])
        spot=self.landing(dest) if path else self.free_at(room,dest["at"],adjacent=True)
        crossing=len(path)+1 if path else 1
        f=self.active_fight(p)
        if f:
            require(p["turn"]["move"]>=crossing*5 and not p["prone"],f"站立并留出 {crossing*5} 尺移动才能穿过")
            if not self.opportunity(p,None,c.get("confirm") is True):
                return
        if not f:
            self.spend_time(p,max(3,crossing))
        motion=dict(level=levels[old],map_path=path+[layout.add(origins[room],spot)]) if path else {}
        self.log(f"{p['name']}穿过{e['name']}。",old,"world",actor=p["id"],travel=True,passage=e["id"],**motion)
        p.update(room=room,at=spot,turn={})
        self.sync_children(p)
        self.remember_route(p,e)
        if f:
            # Leave an empty slot for this initiative result until the next advance.
            self.next_turn(old)
            if self.s["fights"].get(old) is f:
                f["order"].remove(p["id"])
                f["init"].pop(p["id"],None)
        self.log(f"{p['name']}进入{self.rooms[room]['name']}。",room,"world",actor=p["id"])
        self.log(self.rooms[room]["intro"],p["id"],"dm")
        self.trigger("enter",e,p)
        if self.foes(room) and p["id"] not in self.s["pending"] and not self.s["ended"]:
            self.begin(room)

    def across(self,p,cmd):
        """Find a visible destination. Never accept a caller-supplied portal list."""
        verb=cmd.get("verb","approach" if cmd.get("target") else "move")
        if verb=="move":
            rid=cmd.get("room",p["room"])
        elif verb in NEAR_ACTIONS and cmd.get("target"):
            obj=self.things.get(ident(cmd["target"]))
            rid=(obj or {}).get("room",p["room"])
        else:
            return []
        if rid==p["room"]:
            return []
        routes,_=layout.connected(self,p)
        require(isinstance(rid,str) and rid in routes,"目的地不在已连通的地图上")
        if verb=="move":
            require(in_room(self.rooms[rid],point(cmd["at"])),"坐标越界")
        else:
            remote=next((v for v in layout.projection(self,p)["others"] if v["id"]==obj["id"]),None)
            require(remote and (verb in remote["actions"] or
                    verb=="custom" and cmd.get("key") in remote["extra"]),"目前无法接触该目标")
        return routes[rid]

    def follow_doors(self,p,route,confirmed):
        for key in route:
            door=self.get(p,key)
            require(door.get("open") and door.get("pair"),"通道已经关闭")
            fighting=self.active_fight(p)
            if not self.reach(p,door,confirmed):
                return False
            old=p["room"]
            self.enter(p,door,dict(confirm=confirmed))
            if (p["room"]==old or fighting or self.active_fight(p) or not p["hp"] or
                    p["id"] in self.s["pending"] or self.s["ended"]):
                return False
        return True

    def declare(self,pid,text):
        """Ordinary declarations, including Ctrl shortcuts, are always just text."""
        p=self.player(pid)
        text=string(text,1500)
        e=self.log(text,p["room"],"player",actor=pid,name=p["name"])
        self.ask(p,text,channel="declare",event=e["n"])
        q=self.s["inbox"][-1]
        q.update(audience=e["to"][:],ticket=self.s["pending"].get(pid,{}).get("id"),
                 vote=self.s["vote"].get("id"))
        return q

    def roll_check(self,pid,ticket):
        """The DM already chose this exact check. Commit its answer before narration."""
        t=self.s["pending"].get(pid)
        require(t and t["kind"]=="check" and t["id"]==ticket and "roll" in t["choices"],
                "这次检定已结束或不属于当前席位")
        # A private check's label, DC and result must not enter public speech.
        q=self.declare(pid,self.player(pid)["name"]+"为这次检定投骰。")
        self.ruling(q["id"],dict(verb="answer",ticket=ticket,choice="roll"))
        self.answer["dice"]=q["check"]["dice"]

    def ruling(self,qid,cmd,*,ops=None):
        """A DM has chosen a rules tool. Persist its facts before asking for prose.

        The original request stays open, but becomes narrative-only. A retry or
        another worker cannot roll this action again, even across a restart.
        """
        q=next((v for v in self.s["inbox"] if v["id"]==qid and v["state"]=="open"),None)
        require(q and q["channel"]=="declare","这条宣告已处理或不需要再结算")
        p=self.player(q["actor"])
        require(p["room"]==q["room"],"已离开原来的地点")
        if ops is not None:
            require(cmd is None and isinstance(ops,list) and ops,"请提供主持操作")
            require(not q.get("handoff"),"此请求已移交")
        else:
            require(cmd["verb"] in RULES,"请使用单项规则工具")
        if cmd and cmd["verb"] in ("answer","cancel","vote"):
            ticket=q["vote" if cmd["verb"]=="vote" else "ticket"]
            require(ticket and cmd.get("ticket")==ticket,"宣告时没有这项待办")
        start=len(self.events)
        self._ruling=q
        try:
            if ops is None:
                # Only a host's direct choice of calculator attests to range
                # and sight. A player command cannot set this keyword.
                self.act(p["id"],cmd,adjudicated=True)
            else:
                prior=self.s["pending"].get(p["id"])
                self.apply_ops(ops,p)
                ticket=self.s["pending"].get(p["id"])
                if ticket and ticket is not prior and ticket["kind"]=="check":
                    ticket["attempt"]=q["text"]
        finally:
            self._ruling=None
        facts=self.events[start:]
        visible=[ev for ev in facts if p["id"] in ev["to"]]
        # Private or off-scene consequences must survive a crash between
        # commitment and narration, without joining the public facts list.
        unseen=[fields(ev,"text kind dice amount target") for ev in facts if p["id"] not in ev["to"]]
        if unseen:
            q["dm_facts"]=unseen
        for ev in facts:
            ev["internal"]=True
        # The private button label is not a result. Keep it in the audit trail,
        # not in the audience calculation for a shared action (e.g. showing art).
        if len(visible)>1:
            visible=[ev for ev in visible if not ev.get("shortcut")]
        # Only share facts with people who witnessed all of them.
        audience=[who for who in q["audience"] if all(who in ev["to"] for ev in visible)]
        lines=[ev["text"] for ev in visible]
        if q.get("prompt"):
            lines.append(q.pop("prompt"))
            audience=[p["id"]]
        # A local DM who picked up a transfer owns both resolve and reply.
        # The background worker must not race them for the narration.
        q.update(channel="outcome",audience=audience or [p["id"]],room=p["room"],command=cmd or {"verb":"ruling"},
                 facts=lines,handoff=bool(q.get("handoff")))
        for key in ("handoff_reason","handoff_rev","retry_rev"):
            q.pop(key,None)
        if q["handoff"]:
            q["handoff_reason"]="manual"
        self.answer["request"]=qid

    def send_chat(self,p,c):
        channel=c.get("channel","dm")
        text=string(c["text"],1500)
        require(channel in ("dm","say","team"),"频道不存在")
        if channel=="team":
            self.log(text,"team","team",actor=p["id"])
            return
        entity=None
        if c.get("target"):
            held=any(e["id"]==c["target"] for e in self.bag(p["id"]))
            entity=self.get(p,c["target"],held)
        if channel=="say":
            require(p["hp"] and not p["dead"],"现在无法开口")
            self.log(text,p["room"],"say",actor=p["id"])
            for w in self.witnesses(p,30,False,True):
                if w["id"] not in self.players:
                    self.remember(w["id"],f"{self.s['clock']} 秒，听到{p['name']}说「{text}」。这是一句发言，内容未经核实。")
        else:
            self.log(text,p["id"],"question",actor=p["id"])
        self.ask(p,text,entity,channel)

    def ask(self,p,text,e=None,channel="dm",event=None):
        # A module can request a follow-up while resolving a roll. One request
        # already owns the reply, so do not create a second DM turn.
        ruling=getattr(self,"_ruling",None)
        if ruling and ruling["actor"]==p["id"]:
            if channel!="result":
                ruling["prompt"]=text
            return
        require(sum(q["actor"]==p["id"] and q["state"]=="open" for q in self.s["inbox"])<24,
                "待处理的请求过多，请等主持人回应")
        q=dict(id=secrets.token_hex(7),actor=p["id"],text=text,room=p["room"],target=e["id"] if e else "",
               channel=channel,state="open",time=self.s["clock"],event=event or self.s["seq"])
        self.s["inbox"].append(q)
        self.answer["request"]=q["id"]

    def consult(self,p,c):
        """Stash the exact client intent. Only this envelope can be approved."""
        cmd=c["intent"]
        require(isinstance(cmd,dict) and cmd["verb"] in VERBS and cmd["verb"] not in
                ("consult","answer","cancel","vote","chat","pin","end","rest","look","roll"),"此指令不支持待裁定模式")
        target=None
        if cmd.get("target"):
            target=self.things.get(ident(cmd["target"]))
            require(self.visible(p,target),"当前无法接触目标")
        if cmd.get("at") is not None:
            require(in_room(self.rooms[p["room"]],point(cmd["at"])),"位置超出房间")
        label=string(c.get("label",cmd["verb"]),90)
        text="等待主持裁定 · "+label+(" · "+target["name"] if target else "")
        self.log(text,p["id"],"question",actor=p["id"])
        self.ask(p,text,target,"review")
        q=self.s["inbox"][-1]
        q.update(intent=deepcopy(cmd),position=p["at"][:],turn=deepcopy(p["turn"]))
        self.ticket(p,"review",text,{"cancel":"撤回宣告"},qid=q["id"])

    def withdraw(self,t):
        for q in self.s["inbox"]:
            if q["id"]==t.get("qid") and q["state"]=="open":
                q["state"]="withdrawn"

    def narrate_result(self,p):
        """Queue only player-visible facts from this transaction, once."""
        pid=p["id"]
        if self.s["ended"] or self.answer.get("request"):
            return
        waiting=[q for q in self.s["inbox"] if q["actor"]==pid and q["state"]=="open"]
        if len(waiting)>=24 or any(q["channel"]=="outcome" for q in waiting):
            return
        lines=[e["text"] for e in self.events if pid in e["to"] and e["kind"]!="team"]
        if lines:
            self.ask(p,"请按已结算的结果补充一句现场叙述。"+" ".join(lines)[-1000:],channel="outcome")

    def reply(self,qid,text,ops=None,audience=None,approve=False):
        q=next((q for q in self.s["inbox"] if q["id"]==qid),None)
        require(q and q["state"]=="open","请求已处理或不存在")
        p=self.player(q["actor"])
        if q["channel"]=="review":
            pending=self.s["pending"]
            require(pending.get(p["id"],{}).get("qid")==qid,"该行动已经中断")
            pending.pop(p["id"])
            if approve:
                require(q["room"]==p["room"] and q["position"]==p["at"] and q["turn"]==p["turn"],"宣告时机已经变化，请重新确认")
                self.act(p["id"],q["intent"])
        else:
            require(not approve,"此消息没有绑定行动")
        if "facts" in q:
            require(not ops,"结果已经结算，只能补充叙述")
        q["state"]="answered"
        for key in ("handoff","handoff_reason","handoff_rev","retry_rev"):
            q.pop(key,None)
        start=len(self.events)
        previous_ticket=self.s["pending"].get(p["id"])
        self.apply_ops(ops or [],p,self.things.get(q["target"]))
        if q["channel"]=="declare":
            ticket=self.s["pending"].get(p["id"])
            if ticket is not previous_ticket and ticket and ticket["kind"]=="check":
                ticket["attempt"]=q["text"]
            for ev in self.events[start:]:
                if ev["kind"]=="dm" and any(ev["text"]==op.get("label") for op in ops or []):
                    ev["internal"]=True
        if approve and q.get("narrate"):
            self.narrate_result(p)
        if text:
            to=audience or q.get("audience") or (q["room"] if q["channel"]=="say" else q["actor"])
            self.log(string(text,3600),to,"dm")
        q["reply"]=text

    def check_answer(self,p,t,choice):
        if choice=="cancel":
            self.log("你取消了未结算的宣告。",p["id"],"info")
            return
        require(t["room"]==p["room"],"位置已变，请取消后重新提出")
        if not t["plan"].get("required"):
            self.eligible(p)
        plan=t["plan"]
        source=None
        if plan.get("target"):
            held=plan.get("scope") in ("carried","held")
            source=self.get(p,plan["target"],held)
            if not held:
                require(distance(source,p["at"])<=plan.get("range",5),"已经离开目标")
            require(all(source.get(k)==v for k,v in plan.get("expect",{}).items()),"目标状态有变，请撤回原宣告")
        require(self.permitted(p,plan,source),"条件已改变，请撤回原宣告")
        self.spend(p,plan.get("cost","free"))
        self.apply_ops(plan.get("pay",[]),p,source)
        if t["kind"]=="offer":
            for step in plan["ops"]:
                if step["op"] in ("attach","detach") and step.get("id") in self.things:
                    require(self.things[step["id"]].get("owner") in (None,p["id"]),"物件已被别人拿走")
            self.apply_ops(plan["ops"],p,source)
            self.log("你确认了「"+t["label"]+"」。",p["id"],"info")
        else:
            roll=self.dice.personal(t,t["expr"],t["mode"])
            passed=roll["total"]>=t["dc"]
            ruling=getattr(self,"_ruling",None)
            if ruling and ruling["actor"]==p["id"]:
                ruling["check"]=dict(label=t["label"],dc=t["dc"],dice=roll,passed=passed)
                if t.get("attempt"):
                    ruling["check"]["attempt"]=t["attempt"]
            msg=t["label"]+" · "+notation(roll)+f" 对 DC {t['dc']} · "+("成功" if passed else "失败")
            self.log(msg,p["id"],"roll",dice=roll,actor=p["id"])
            desc=plan.get("success" if passed else "failure")
            if desc:
                self.log(desc,p["id"],"dm")
            self.apply_ops(plan.get("pass_ops" if passed else "fail_ops",[]),p,source)
            if plan.get("followup"):
                self.ask(p,msg,channel="result")
        self.spend_time(p,plan.get("seconds",6))

    def answer_ticket(self,p,c):
        pid=p["id"]
        t=self.s["pending"].get(pid)
        require(t and t["id"]==c.get("ticket"),"该请求已失效")
        choice="cancel" if c["verb"]=="cancel" else c["choice"]
        require(choice in t["choices"],"不能这样回应")
        if "reported" in c:
            n=self.report_count(t)
            faces=c["reported"]
            require(choice=="roll" and n and isinstance(faces,list) and len(faces)==n,"这次检定不能这样报点")
            t["reported"]=[integer(face,1,20) for face in faces]
        self.s["pending"].pop(pid)
        if t["kind"]=="review":
            self.withdraw(t)
            self.log("已经撤回宣告。",pid,"info")
        elif t["kind"]=="suggest":
            if choice=="yes":
                from .intents import prompt_proposal,scene_stamp
                cmd,label=prompt_proposal(self,p,t["command"])
                require(t["stamp"]==scene_stamp(self,p,cmd) and label==t["label"],"现场有变，请取消后重新选择")
                self.act(pid,cmd)
            else:
                self.log("你取消了这次行动。",pid,"info")
        elif t["kind"] in ("offer","check"):
            self.check_answer(p,t,choice)
            if (t["kind"]=="check" and t["plan"].get("required") and p["hp"] and
                self.foes(p["room"]) and not self.active_fight(p) and not self.s["ended"] and pid not in self.s["pending"]):
                self.begin(p["room"])
        else:
            self.combat_answer(p,t,choice)

    def rest(self,p,c):
        s=self.s
        if c["verb"]=="vote" and c.get("yes") is False:
            require(s["vote"] and s["vote"]["id"]==c.get("ticket") and p["id"] in s["vote"]["voters"],"表决已结束")
            s["vote"]={}
            self.log("休息提议已取消。","team","party")
            return
        require(not s["fights"] and not s["pending"] and not s["ended"],"请先处理战斗或待决事项")
        voters=[a["id"] for a in self.party() if not a["dead"] and a["hp"]>0]
        require(p["id"] in voters,"你暂时无法休息")
        if c["verb"]=="rest":
            require(not s["vote"],"已有表决")
            kind=c.get("kind","short")
            require(kind in ("short","long"),"休息类型错误")
            require(kind=="short" or all(s["clock"]-a["last_rest"]>=86400 for a in self.party() if not a["dead"]),
                    "距离上次长休不足 24 小时")
            require(not any(e.get("fire") for e in self.things.values()),"还有明火，先请主持人确认安全")
            s["vote"]=dict(kind=kind,id=secrets.token_hex(6),yes=[p["id"]],voters=voters)
            self.log(p["name"]+"提议全队"+("短休一小时，受伤者使用一颗生命骰。" if kind=="short" else "长休八小时。"),"team","party")
        else:
            v=s["vote"]
            require(v and v["id"]==c["ticket"],"表决已结束")
            require(c["yes"] is True,"无效投票")
            require(p["id"] not in v["yes"],"已同意")
            v["yes"].append(p["id"])
        v=s["vote"]
        if set(voters)!=set(v["yes"]):
            return
        long=v["kind"]=="long"
        s["vote"]={}
        self.advance(28800 if long else 3600)
        for pid in voters:
            q=self.player(pid)
            q["second"]=1
            if long:
                q.update(maximum=q["base"],slots=q["slot_max"],wrath=q["wrath_max"],
                         hd_left=min(q["level"],q["hd_left"]+max(1,q["level"]//2)),last_rest=s["clock"])
                self.restore(q,q["maximum"])
            elif q["hd_left"] and q["hp"]<q["maximum"]:
                roll=self.dice.roll(f"1d{q['hd']}{q['con']:+d}")
                q["hd_left"]-=1
                self.log("生命骰 · "+notation(roll),pid,"roll",dice=roll)
                self.restore(q,roll["total"])
        self.log("长休结束。" if long else "短休结束。","team","party")

    def preview(self,pid,cmd):
        p=self.player(pid)
        self.eligible(p)
        route=self.across(p,cmd)
        if route:
            _,origins,paths=layout.geometry(self)
            pos=p
            line=[]
            total=0
            for key in route:
                door=self.get(pos,key)
                steps=self.path(pos,near=door)
                line.extend(layout.add(origins[pos["room"]],cell) for cell in steps)
                line.extend(paths[key])
                dest=self.things[door["pair"]]
                spot=self.landing(dest)
                line.append(layout.add(origins[dest["room"]],spot))
                total+=sum(self.path_costs(pos,steps))+5*(len(paths[key])+1)
                pos=dict(p,room=dest["room"],at=spot)
            target=self.get(pos,cmd["target"]) if cmd.get("target") else None
            last=self.path(pos,cmd.get("at"),target)
            line.extend(layout.add(origins[pos["room"]],cell) for cell in last)
            total+=sum(self.path_costs(pos,last))
            fight=self.active_fight(p)
            return dict(path=[],map_path=line,cost=total,danger=bool(fight and not p["turn"].get("disengage")),
                        ok=not fight or total<=p["turn"]["move"])
        e=self.get(p,cmd["target"]) if cmd.get("target") else None
        if cmd.get("verb")=="gaze":
            return dict(path=[],cost=0,danger=False,ok=bool(e and "gaze" in self.acts(p,e) and self.clear(p,e)))
        path=self.path(p,cmd.get("at"),e)
        f=self.active_fight(p)
        cost=sum(self.path_costs(p,path))
        danger=False
        if f and not p["turn"].get("disengage"):
            for a in self.foes(p["room"]):
                if a.get("strategy")!="hold" and a.get("react") and any(dist(a["at"],b)<=5<dist(a["at"],d)
                                         and self.clear(a,{"at":b})
                                         for b,d in zip([p["at"]]+path,path)):
                    danger=True
        return dict(path=path,cost=cost,danger=danger,ok=not f or cost<=p["turn"]["move"])

    def fire(self,p,e,c):
        room=p["room"]
        if c["verb"]=="ignite":
            require(not e.get("fire") and e.get("fuel") and not e.get("ruined"),"不能点燃")
            require(c.get("confirm") is True,"火焰可能蔓延，确认点燃？")
            require(any(g.get("tag")=="tinder" for g in self.bag(p["id"])),"需要火绒盒")
            self.spend(p,"action")
            e.update(burn=self.s["clock"],fire=1)
            self.log(f"{p['name']}点燃了{e['name']}。",p["room"],"world",actor=p["id"],target=e["id"],fx="ignite")
        else:
            require(e.get("fire"),"这里没有明火")
            water=next((g for g in self.bag(p["id"]) if g.get("tag")=="water" and not g.get("empty")),None)
            require(water,"需要装着水的水袋")
            if e["fire"]==2:
                self.apply_ops([dict(op="check",to=p["id"],label="泼水 · 用完整袋水，同时扑灭两处明火。失败仍会留下火苗。",
                                     expr=f"1d20{p['init']:+d}",dc=10,target=e["id"],cost="action",
                                     expect={"fire":2,"burn":e["burn"]},items=[water["id"]],
                                     pay=[dict(op="edit",id=water["id"],set=dict(empty=True,name="水袋 · 空"))],
                                     pass_ops=[dict(op="extinguish",id=e["id"],residual=0)],
                                     fail_ops=[dict(op="extinguish",id=e["id"],residual=1)])],p)
                return
            self.spend(p,"action")
            water.update(empty=True,name="水袋 · 空")
            if e["fire"]<3:
                e.pop("burn")
                e.pop("fire")
                e["skin"]="soot"
                msg="火灭了，木板上留下一道焦痕。"
            else:
                e.update(burn=self.s["clock"]-60,fire=2)
                msg="只压住了部分火势，墙板还在烧。"
            self.log(p["name"]+"泼出一袋水。"+msg,p["room"],"world",actor=p["id"],target=e["id"],fx="water")
        self.spend_time(p)
        self.trigger(c["verb"],e,p)

    def act(self,pid,c,*,adjudicated=False):
        require(isinstance(c,dict) and c.get("verb") in VERBS,"未知动作")
        p=self.player(pid)
        verb=c["verb"]
        room=p["room"]
        confirmed=c.get("confirm") is True
        if verb=="chat":
            return self.send_chat(p,c)
        if verb=="roll":
            d=self.dice.roll(c["expr"],integer(c.get("mode",0),-1,1))
            self.answer["dice"]=d
            self.log(p["name"]+" · "+d["expr"]+"   "+notation(d),pid if c.get("private") else room,"roll",actor=pid,dice=d)
            return
        if verb=="pin":
            at=point(c["at"])
            require(in_room(self.rooms[room],at),"标记超出范围")
            self.log(p["name"]+f"标记了 ({at[0]+1}, {at[1]+1})。",room,"pin",actor=pid,at=at)
            return
        if verb in ("answer","cancel"):
            return self.answer_ticket(p,c)
        if verb=="vote" and c.get("yes") is False:
            return self.rest(p,c)
        if verb=="look":
            return self.handle_item(p,self.get(p,c["target"],True),c)
        if verb=="wait":
            require(p["stable"] and not self.s["ended"] and not self.s["fights"] and
                    all(q["stable"] or q["dead"] for q in self.party()),"请先与队友商量休息时机")
            self.advance(max(0,min(q["wake"] for q in self.party() if q["stable"])-self.s["clock"]))
            self.log("时间流逝，有人恢复了意识。","team","story")
            for area in {q["room"] for q in self.party() if q["hp"]}:
                if self.foes(area):
                    self.begin(area)
            return
        self.eligible(p)
        route=self.across(p,c)
        if route:
            if not self.follow_doors(p,route,confirmed):
                return
            room=p["room"]
        if verb=="consult":
            return self.consult(p,c)
        if verb in ("cloud","dismiss"):
            return self.cast_cloud(p,c)
        if verb in ("vote","rest"):
            return self.rest(p,c)
        if verb=="end":
            require(self.active_fight(p),"现在没有战斗")
            return self.finish_player(p)
        if verb=="move":
            self.move(p,self.path(p,at=c["at"]),confirmed)
            return
        if verb=="shield":
            require("shield" in p,"没有佩盾")
            self.spend(p,"action")
            p["shield"]=not p["shield"]
            p["ac"]+=2 if p["shield"] else -2
            self.log(p["name"]+("举起盾牌。" if p["shield"] else "卸下盾牌。"),room,"world",actor=pid)
            self.spend_time(p)
            return
        if verb=="light":
            require("light" in p.get("cantrips",[]),"你尚未掌握该能力")
            self.spend(p,"action")
            if p["effects"].pop("light",None):
                self.log(p["name"]+"解除了光亮术。",room,"world")
            else:
                p["effects"]["light"]=self.s["clock"]+3600
                self.log(p["name"]+"施展光亮术。",room,"world")
            self.spend_time(p)
            return
        if verb in ABILITIES:
            return self.use_ability(p,c,adjudicated=adjudicated)
        if verb in ("drop","give","equip","unequip") or (verb=="use" and any(x["id"]==c["target"] for x in self.bag(pid))):
            return self.handle_item(p,self.get(p,c.get("target",p["equip"]),True),c)
        carried=verb=="custom" and any(x["id"]==c["target"] for x in self.bag(pid))
        e=self.get(p,c["target"],carried)
        if verb=="approach":
            self.move(p,self.path(p,near=e),confirmed)
            return
        require(verb in self.acts(p,e) or verb=="custom","现在不能这样操作")
        if verb=="gaze":
            return self.inspect(p,e,remote=True)
        if not carried and not self.reach(p,e,confirmed):
            return
        if verb=="inspect":
            self.inspect(p,e)
        elif verb=="open" or verb=="close":
            self.toggle(p,e,verb=="open")
        elif verb=="enter":
            self.enter(p,e,c)
        elif verb=="take":
            require(not e.get("fire"),"请先熄火")
            self.spend(p,"interact")
            self._carry(e,p)
            self.log(f"{p['name']}收起{e['name']}。",room,"world",actor=pid,target=e["id"],fx="take")
            self.spend_time(p,e.get("seconds",4))
            self.trigger("take",e,p)
        elif verb in ("ignite","douse"):
            self.fire(p,e,c)
        elif verb=="use":
            self.use(p,e,c)
        elif verb=="custom":
            spec=e.get("commands",{}).get(ident(c["key"]))
            require(spec and self.permitted(p,spec,e),"找不到这项操作")
            require(not spec.get("confirm") or confirmed,"请确认这项行动")
            # A pending check is a proposal. Its price belongs to the later confirmation.
            steps=spec["ops"]
            if len(steps)==1 and steps[0]["op"] in ("check","offer") and steps[0].get("to")=="$actor":
                plan=deepcopy(steps[0])
                for k in ("cost","seconds","items","when","know"):
                    if k in spec:
                        plan.setdefault(k,spec[k])
                plan.setdefault("cost","interact")
                plan.setdefault("target",e["id"])
                if plan["target"]==e["id"]:
                    plan["scope"]=("held" if spec.get("scope")=="held" else "carried") if carried else "scene"
                plan.setdefault("expect",{"commands":e["commands"]})
                self.apply_ops([plan],p,e)
                return
            self.spend(p,spec.get("cost","interact"))
            self.log(p["name"]+" · "+spec["label"],pid if carried else room,"world",actor=pid,target=e["id"],shortcut=True)
            self.apply_ops(spec["ops"],p,e)
            self.spend_time(p,spec.get("seconds",6))

    def foes(self,room):
        return [e for e in self.here(room) if e["kind"]=="foe" and e["hp"]>0 and not e.get("hidden")]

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

    def ammunition(self,p,spec):
        return next((x for x in self.bag(p["id"]) if x.get("tag")==spec.get("ammo") and x.get("count",1)>0),None) if spec.get("ammo") else None
