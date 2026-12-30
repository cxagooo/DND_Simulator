"""Small turn machine. DM decisions and reaction windows never recurse into rerolls."""
from server.primitives import RuleError, require, dist, distance, neighbors, notation, walk
from .catalog import ABILITIES
from server import layout

class Combat:
    def active_fight(self,e):
        return self.s["fights"].get(e.get("room"))

    def eligible(self,p):
        require(not p["dead"] and p["hp"]>0, "当前无法行动")
        require(not self.s["ended"], "本团已结束")
        require(p["id"] not in self.s["pending"],"请先处理掷骰或确认")
        f=self.active_fight(p)
        if f:
            require(p["id"]==f["active"],"请等到你的回合")

    def spend(self,p,cost):
        if self.active_fight(p) and cost!="free":
            require(p["turn"].get(cost),"本回合对应的动作已用完")
            p["turn"][cost]=False

    def begin(self,room):
        actors=[p for p in self.party(room) if not p["dead"]]
        monsters=self.foes(room)
        require(actors and monsters,"缺少交战双方")
        self.s["vote"]={}
        if room not in self.s["fights"]:
            self.s["fights"][room]=dict(active="",round=1,order=[],init={},queue=[],tick=self.s["clock"]+6)
            self.log("进入战斗。请各自掷先攻。",room,"battle",phase="begin")
        f=self.s["fights"][room]
        for c in monsters:
            if c["id"] not in f["init"]:
                value=self.dice.roll("1d20")["total"]+c.get("init",0)
                f["init"][c["id"]]=value
                c["react"]=True
                if f["order"]:
                    f["order"].append(c["id"])
                self.log(f"{c['name']} · 先攻 {value}",room,"battle")
        for p in actors:
            if p["id"] not in f["init"] and not f["order"]:
                prior=self.s["pending"].pop(p["id"],None)
                if prior:
                    self.withdraw(prior)
                    self.log("战斗打断了之前未结算的请求。",p["id"],"info")
                self.ticket(p,"initiative",f"先攻检定  ·  1d20{p['init']:+d}",{"roll":"投先攻"})
                p["turn"]=dict(react=True)
            elif f["order"] and p["id"] not in f["order"]:
                d=self.dice.roll(f"1d20{p['init']:+d}")
                f["init"][p["id"]]=d["total"]
                f["order"].append(p["id"])
                p["turn"]=dict(react=True)
                self.log(f"{p['name']} 加入本轮末尾 · 先攻 {notation(d)}",room,"battle",dice=d)
        return f

    def initiative(self,p,t):
        room=p["room"]
        f=self.active_fight(p)
        d=self.dice.personal(t,f"1d20{p['init']:+d}")
        f["init"][p["id"]]=d["total"]
        self.log(f"{p['name']} · 先攻 {notation(d)}",room,"roll",actor=p["id"],dice=d)
        self.ready(room)

    def ready(self,room):
        f=self.s["fights"].get(room)
        if f and not f["order"] and all(c["dead"] or c["id"] in f["init"] for c in self.party(room)):
            f["order"]=sorted(f["init"],key=lambda k:(-f["init"][k], k not in self.players, k))
            self.next_turn(room)

    def finish(self,room,reason="战斗结束。"):
        f=self.s["fights"].pop(room,None)
        if not f:
            return
        for p in self.party(room):
            p["turn"]={}
            t=self.s["pending"].get(p["id"],{})
            if t.get("kind") in ("initiative","wrath","review","suggest"):
                self.withdraw(t)
                self.s["pending"].pop(p["id"])
            if not p["hp"] and not p["dead"] and not p["stable"] and p["id"] not in self.s["pending"]:
                self.death_ticket(p)
        self.log(reason,room,"battle",phase="end")

    def check_end(self,room):
        if self.players and all(p["dead"] for p in self.party()):
            self.s["ended"]=True
            self.s["vote"]={}
            for t in self.s["pending"].values():
                self.withdraw(t)
            self.s["pending"].clear()
            self.s["fights"].clear()
            self.log("全队阵亡。本次冒险已落幕。","team","battle",phase="end")
            return True
        if room not in self.s["fights"]:
            return True
        if not self.foes(room):
            self.finish(room,"敌人倒下，战斗结束。可在安全处休息并使用生命骰。")
            return True
        if all(p["dead"] or p["stable"] for p in self.party(room)):
            self.finish(room,"交锋暂歇。")
            return True
        return False

    def next_turn(self,room):
        if self.check_end(room):
            return
        f=self.s["fights"][room]
        self._flow+=1
        require(self._flow<100,"回合推进达到上限，需要主持人处理")
        order=f["order"]
        i=(order.index(f["active"])+1) if f["active"] in order else 0
        for _ in range(len(order)+1):
            if i==len(order):
                i=0
                f["round"]+=1
                self.advance(max(0,f["tick"]-self.s["clock"]))
                f["tick"]=self.s["clock"]+6
            a=self.things[order[i]]
            if not a.get("dead") and not a.get("stable") and a.get("room")==room:
                break
            i+=1
        else:
            raise RuleError("先攻队列没有可用成员，请主持人检查")
        f["active"]=a["id"]
        if a["kind"]=="player":
            a["turn"]=dict(action=True,bonus=True,react=True,interact=True,move=a["speed"])
            for foe in self.foes(room):
                if foe.get("marked")==a["id"]:
                    foe["expiring"]=True
            if not a["hp"]:
                self.death_ticket(a)
            else:
                self.log(f"第 {f['round']} 轮 · 轮到{a['name']}。",room,"turn",actor=a["id"])
            return
        a["react"]=True
        strategy=a.get("strategy","threat")
        if strategy=="hold":
            self.log(a["name"]+"没有发起攻击。",room,"battle")
            return self.next_turn(room)
        living=[p for p in self.party(room) if (p["hp"]>0 or strategy=="finish") and not p["dead"]]
        if not living:
            self.log(a["name"]+"停了下来，没有追击倒地者。",room,"battle",actor=a["id"])
            self.next_turn(room)
            return
        target=min(living,key=lambda t:(t["id"]!=a.get("focus"),strategy=="finish" and t["hp"]>0,dist(a["at"],t["at"])))
        if dist(target["at"],a["at"])>5:
            blocked=self.block(room,a["id"]) if not a.get("phase") else set()
            try:
                path=walk(self.rooms[room],blocked,a["at"],list(neighbors(target["at"])))[:a.get("speed",30)//5]
            except RuleError:
                path=[]
            if a.get("phase"):
                occupied=self.block(room,a["id"])
                while path and tuple(path[-1]) in occupied:
                    path.pop()
            if path:
                a["at"]=path[-1]
                self.sync_children(a)
                self.log(a["name"]+"逼近。",room,"move",actor=a["id"],path=path)
        f["queue"]=[target["id"]]*a.get("swings",1)
        self.enemy_strikes(room)

    def enemy_strikes(self,room):
        if self.check_end(room):
            return
        f=self.s["fights"][room]
        attacker=self.things[f["active"]]
        while f["queue"] and attacker["hp"]>0:
            p=self.player(f["queue"].pop(0))
            if p["dead"] or (p["hp"]<=0 and attacker.get("strategy")!="finish") or p["room"]!=room or dist(p["at"],attacker["at"])>5:
                continue
            if self.incoming(p,attacker):
                return
        self.next_turn(room)

    def finish_player(self,p):
        for e in self.foes(p["room"]):
            if e.get("marked")==p["id"] and e.get("expiring"):
                e.pop("marked",None)
                e.pop("expiring",None)
        self.next_turn(p["room"])

    def incoming(self,p,a,opportunity=False):
        mode=int(p["prone"])-int(bool(p["hp"]) and p["turn"].get("dodge",False) and self.clear(p,a))
        d=self.dice.roll(f"1d20{a.get('hit',4):+d}",mode)
        room=p["room"]
        msg=f"{a['name']} {'借机' if opportunity else ''}攻击{p['name']} · {notation(d)} 对 AC {p['ac']}"
        if d["kept"]==1 or (d["total"]<p["ac"] and d["kept"]!=20):
            self.log(msg+"，落空。",room,"battle",actor=a["id"],target=p["id"],dice=d,fx="miss")
            return False
        self.log(msg+"，命中。",room,"battle",actor=a["id"],target=p["id"],dice=d,fx="slash")
        harm=self.dice.roll(a.get("damage","1d6+2"),crit=d["kept"]==20 or not p["hp"])
        self.damage_player(p,harm["total"],harm,defer=True,attacker=a["id"])
        if p["dead"] or self.s["ended"]:
            return False
        resume="walk" if opportunity else "enemy"
        if a.get("drain"):
            self.ticket(p,"drain",f"生命汲取 · 体质豁免 1d20{p['con']:+d}，难度 10。失败上限减少 {harm['total']}。",
                        {"roll":"投体质"},enemy=a["id"],amount=harm["total"],resume=resume)
            return True
        if self.focus_damage(p,harm["total"],a,resume) or self.reaction(p,a,resume):
            return True
        return False

    def reaction(self,p,a,resume):
        if p["hp"]>0 and p["wrath"]>0 and p["turn"].get("react") and a["hp"]>0 and self.clear(p,a):
            self.ticket(p,"wrath",f"遭到{a['name']}的攻击 · 是否消耗一次风暴之怒反击？",
                        {"lightning":"闪电","thunder":"雷鸣","pass":"保留"},enemy=a["id"],resume=resume)
            return True
        return False

    def damage_player(self,p,value,dice=None,defer=False,attacker=None):
        if p["dead"] or value<=0:
            return
        before=p["hp"]
        p["hp"]=max(0,before-value)
        self.log(f"{p['name']}受到 {value} 点伤害 · 生命 {p['hp']}/{p['maximum']}",p["room"],
                 "damage",actor=p["id"],amount=value,by=attacker,**({"dice":dice} if dice else {}))
        if p["hp"] and not defer:
            self.focus_damage(p,value)
        if not p["hp"]:
            self.lose_focus(p)
            p.update(prone=True,stable=False)
            self.s["vote"]={}
            prior=self.s["pending"].get(p["id"])
            if prior and prior["kind"] in ("review","offer","suggest","check","concentration"):
                self.withdraw(self.s["pending"].pop(p["id"]))
                self.log("倒地中断了先前的宣告。",p["id"],"info")
            if value-before>=p["maximum"]:
                self.die(p,"伤害溢出达到生命上限")
            elif before==0:
                p["saves"][1]+=2 if dice and dice.get("crit") else 1
                if p["saves"][1]>=3:
                    self.die(p,"死亡豁免失败三次")
            else:
                self.log(p["name"]+"倒地昏迷，尚未稳定。",p["room"],"battle")
            if not defer and not self.active_fight(p) and not p["dead"] and p["id"] not in self.s["pending"]:
                self.death_ticket(p)
            elif not defer and self.active_fight(p):
                f=self.active_fight(p)
                if f["active"]==p["id"] and p["id"] not in self.s["pending"]:
                    self.finish_player(p)
                elif not f["order"]:
                    self.ready(p["room"])

    def restore(self,p,amount):
        require(not p["dead"],"无法治疗死者")
        before=p["hp"]
        p.update(hp=min(p["maximum"],p["hp"]+max(amount,0)),saves=[0,0],stable=False)
        p.pop("wake",None)
        if self.s["pending"].get(p["id"],{}).get("kind")=="death":
            self.s["pending"].pop(p["id"])
        self.log(f"{p['name']}恢复至 {p['hp']}/{p['maximum']} 生命。",p["room"],"heal",actor=p["id"],amount=p["hp"]-before,fx="heal")

    def die(self,p,why):
        p.update(dead=True,hp=0,stable=False,prone=True,died_at=self.s["clock"])
        self.withdraw(self.s["pending"].pop(p["id"],{}))
        self.log(f"{p['name']}死亡 · {why}。","team","battle")
        self.check_end(p["room"])

    def death_ticket(self,p):
        self.ticket(p,"death",f"死亡豁免 · 成功 {p['saves'][0]}  失败 {p['saves'][1]} · 10 及以上成功",
                    {"roll":"投死亡豁免"})

    def stabilize(self,p):
        p.update(stable=True,saves=[0,0],wake=self.s["clock"]+3600*self.dice.draw(4))
        if self.s["pending"].get(p["id"],{}).get("kind")=="death":
            self.s["pending"].pop(p["id"])
        self.log(f"{p['name']}的伤势已稳定。",p["room"],"heal")

    def combat_answer(self,p,t,choice):
        kind=t["kind"]
        room=p["room"]
        if kind=="initiative":
            return self.initiative(p,t)
        if kind=="death":
            d=self.dice.personal(t,"1d20")
            n=d["kept"]
            self.log(f"{p['name']} · 死亡豁免 {notation(d)}",room,"roll",dice=d,actor=p["id"])
            if n==20:
                self.restore(p,1)
                return
            p["saves"][0 if n>=10 else 1]+=2 if n==1 else 1
            if p["saves"][1]>=3:
                self.die(p,"死亡豁免失败三次")
            elif p["saves"][0]>=3:
                self.stabilize(p)
            else:
                self.log(f"死亡豁免 · {p['saves'][0]} 成功，{p['saves'][1]} 失败。",room,"battle")
            if self.active_fight(p):
                self.finish_player(p)
            elif not p["dead"] and not p["stable"]:
                self.advance(6)
                self.death_ticket(p)
            return
        a=self.things.get(t["enemy"])
        if kind=="concentration":
            self.focus_result(p,t,t["dc"])
            if t["resume"]=="idle":
                return
            if self.active_fight(p) and a and self.reaction(p,a,t["resume"]):
                return
        elif kind=="drain":
            d=self.dice.personal(t,f"1d20{p['con']:+d}")
            if d["total"]<10:
                p["maximum"]=max(0,p["maximum"]-t["amount"])
                p["hp"]=min(p["maximum"],p["hp"])
            self.log(f"体质豁免 {notation(d)} · 生命上限 {p['maximum']}",room,"roll",dice=d,actor=p["id"])
            if not p["maximum"]:
                self.die(p,"生命上限归零")
            elif self.focus_damage(p,t["amount"],a,t["resume"]):
                return
            elif self.active_fight(p) and self.reaction(p,a,t["resume"]):
                return
        elif choice!="pass":
            self.spend(p,"react")
            p["wrath"]-=1
            save=self.dice.roll(f"1d20{a.get('dex',0):+d}")
            harm=self.dice.roll("2d8")
            amount=harm["total"]//(2 if save["total"]>=p["dc"] else 1)
            self.log("风暴之怒 · 敏捷豁免 "+notation(save),room,"battle",dice=save,actor=p["id"],target=a["id"],fx="bolt")
            self.wound(a,amount,choice,harm,p["id"])
        if self.check_end(room):
            return
        if t["resume"]=="enemy":
            self.enemy_strikes(room)
        elif not p["hp"]:
            self.finish_player(p)

    def wound(self,e,amount,element,dice,attacker=None,*,observers=()):
        amount=max(0,amount)
        if element in e.get("resist",[]):
            amount//=2
        if element in e.get("immune",[]):
            amount=0
        field="hp" if e["kind"]=="foe" else "durability"
        e[field]=max(0,e[field]-amount)
        audience=e["room"]
        if observers:
            audience=[p["id"] for p in self.party() if p["room"]==e["room"] or p["id"] in observers]
        self.log(f"{e['name']}受到 {amount} 点伤害。",audience,"damage",target=e["id"],amount=amount,
                 by=attacker,**({"dice":dice} if dice else {}))
        if e[field]<=0:
            if field=="hp":
                self.log(e["name"]+"倒下了。",audience,"battle",target=e["id"],fx="fall")
                e.update(dead=True,removed=True)
                self.trigger("defeat",e,None)
            else:
                self.log(e["name"]+"破损了。",audience,"world")
                e.update(ruined=True,locked=False)
                if e.get("pair"):
                    self.things[e["pair"]]["locked"]=False
                e.pop("durability",None)
                self.trigger("break",e,None)

    def opportunity(self,p,step,confirmed):
        if not self.active_fight(p) or p["turn"].get("disengage"):
            return True
        for a in self.foes(p["room"]):
            if a.get("strategy")!="hold" and a.get("react") and self.clear(a,p) and dist(a["at"],p["at"])<=5 and (step is None or dist(a["at"],step)>5):
                require(confirmed,"离开近战范围可能遭到借机攻击，请确认或先撤离")
                a["react"]=False
                if self.incoming(p,a,True):
                    return False
                if not p["hp"]:
                    if self.active_fight(p):
                        self.finish_player(p)
                    return False
        return True

    def use_ability(self,p,c,*,adjudicated=False):
        k=c["verb"]
        weapon=self.armament(p)
        crossbow=k=="shoot" and weapon.get("ranged")
        require(crossbow or k in p["spells"] or k in ("attack","aid","dodge","dash","stand","disengage"),"你尚未掌握该能力")
        name,rng,_,_=ABILITIES[k]
        if crossbow:
            name,rng=self.things[p["equip"]]["name"],weapon["range"]
        if k=="attack" and p["equip"]:
            require(weapon and not weapon.get("ranged"),"请先收起右手物件，或请主持人裁定临时武器")
            name=self.things[p["equip"]]["name"]
        room=p["room"]
        f=self.active_fight(p)
        if k=="stand":
            require(p["prone"],"你已经站着")
            if f:
                cost=p["speed"]//2
                require(p["turn"]["move"]>=cost,"剩余移动不足")
                p["turn"]["move"]-=cost
            p["prone"]=False
            self.log(p["name"]+"站了起来。",room,"move",actor=p["id"])
            return
        if k in ("dash","dodge","disengage"):
            require(f,"仅在战斗中使用")
            self.spend(p,"action")
            p["turn"][k]=True
            if k=="dash":
                p["turn"]["move"]+=p["speed"]
            self.log(p["name"]+" · "+name,room,"battle",actor=p["id"])
            return
        if k=="second":
            e=p
        elif adjudicated and not self.visible(p,self.things.get(c["target"])):
            require(layout.in_projection(self,p,c["target"]),"该目标不在此席当前画面中")
            e=self.things[c["target"]]
        else:
            e=self.get(p,c["target"])
        if not adjudicated:
            require(distance(e,p["at"])<=rng and self.clear(p,e,through_mist=k in ("attack","shoot","aid","second")),"距离过远或视线被遮挡")
        remote=e["room"]!=room
        if k in ("heal","second","aid"):
            require(e["kind"]=="player" and not e["dead"],"请选择存活的队友")
            require(e["hp"]<e["maximum"],"生命已满")
            self.spend(p,"action" if k=="aid" else "bonus")
            if k=="aid":
                require(not e["hp"] and not e["stable"],"目标不需要急救")
                d=self.dice.roll(f"1d20{p['dc']-10:+d}")
                self.log("急救检定 "+notation(d),room,"roll",dice=d)
                if d["total"]>=10:
                    self.stabilize(e)
                return
            if k=="second":
                require(p["second"],"本次回气已用")
                p["second"]=0
            else:
                self.cast_slot(p)
            d=self.dice.roll("1d10+1" if k=="second" else "1d4+3")
            self.log(f"{name} · {notation(d)}",room,"roll",dice=d)
            self.restore(e,d["total"])
            self.spend_time(p)
            return
        require(c.get("confirm") is True,"请确认攻击目标")
        require(e["kind"] in ("foe","npc") or "durability" in e or e.get("on",{}).get("attack"),"不能直接攻击它，可向主持人提出做法")
        if k in ("bolt","flame","spark","missile"):
            require(not p["equip"] or not p.get("shield"),"右手持有物品，请先放手或收好")
        if k=="shoot":
            require(not p.get("shield") or crossbow and not weapon.get("two_handed",True),"双手武器需要先卸下盾牌")
            if crossbow:
                ammo=self.ammunition(p,weapon)
                require(ammo,"弩矢已用完")
            else:
                require(not p["equip"] and p["arrows"]>0,"请腾出双手并检查箭矢")
        if k in ("bolt","missile"):
            require(p["slots"]>0,"法术位已用完")
        if e["kind"]!="foe" and "durability" not in e:
            if self.trigger("attack",e,p):
                if e.get("removed"):
                    self.spend(p,"action")
                    if k in ("bolt","missile"):
                        self.cast_slot(p)
                    if crossbow:
                        self.consume(ammo)
                    elif k=="shoot":
                        p["arrows"]-=1
                    self.spend_time(p)
                return
            require(e.get("hp"),"该人物的反应请交给主持人")
            e["kind"]="foe"
            if not remote:
                self.begin(room)
                return
        # A room-local initiative queue cannot represent a shot through a
        # doorway. The DM can request initiative separately before the shot.
        if e["kind"]=="foe" and not remote and not f:
            self.begin(room)
            return
        require(e["kind"]=="foe" or k in ("attack","shoot","spark"),"这种法术需要生物目标")
        self.spend(p,"action")
        if k in ("bolt","missile"):
            self.cast_slot(p)
        if crossbow:
            self.consume(ammo)
        elif k=="shoot":
            p["arrows"]-=1
        self.spend_time(p)
        hit=True
        crit=False
        marked=e.get("marked")
        if k=="flame":
            d=self.dice.roll(f"1d20{e.get('dex',0):+d}")
            hit=d["total"]<p["dc"]
            msg=f"敏捷豁免 {notation(d)} 对 DC {p['dc']} · "+("失败" if hit else "避开")
        elif k=="missile":
            d=None
            msg="三枚飞弹"
        else:
            ranged=k!="attack"
            penalty=p["prone"] or (ranged and any(dist(a["at"],p["at"])<=5 for a in self.foes(room)))
            mode=int(bool(marked))-int(penalty)
            modifier=weapon.get("hit",p["hit"]) if k in ("attack","shoot") else p["dc"]-8
            d=self.dice.roll(f"1d20{modifier:+d}",mode)
            crit=d["kept"]==20
            hit=crit or (d["kept"]!=1 and d["total"]>=e.get("ac",12))
            msg=notation(d)+(" · 重击" if crit else " · 命中" if hit else " · 落空")
            e.pop("marked",None)
            e.pop("expiring",None)
        observers=[who["id"] for who in self.party(room)
                   if who is p or layout.in_projection(self,who,e["id"])] if remote else []
        self.log(f"{p['name']}对{e['name']}施展{name}。{msg}",observers or room,"battle",
                 actor=p["id"],target=e["id"],fx=k if hit else "miss",**({"dice":d} if d else {}))
        if hit:
            form,element={"attack":(p["damage"],"weapon"),"flame":("1d8","radiant"),"bolt":("4d6","radiant"),
                          "spark":("1d10","fire"),"missile":("3d4+3","force"),"shoot":("1d8+3","weapon")}[k]
            if weapon and k in ("attack","shoot"):
                form=weapon["damage"]
                element=weapon.get("element","weapon")
            elif k=="attack" and not p.get("shield") and not p["equip"]:
                form=p.get("versatile",form)
            harm=self.dice.roll(form,crit=crit)
            if k=="bolt":
                e["marked"]=p["id"]
            self.wound(e,harm["total"],element,harm,p["id"],observers=observers)
            self.check_end(e["room"])

    def cast_slot(self,p):
        require(p["slots"]>0,"法术位已用完")
        if self.active_fight(p):
            require(not p["turn"].get("cast"),"本回合已施展有环阶的法术")
            p["turn"]["cast"]=True
        p["slots"]-=1
