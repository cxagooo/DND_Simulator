"""Ownership, equipped objects and consumable interactions."""
from server.primitives import RuleError, require, distance, notation

class Inventory:
    def consume(self,e):
        if e.get("count",1)>1:
            e["count"]-=1
        else:
            self._release(e)
            e["removed"]=True

    def use(self,p,e,c):
        mode=e.get("use")
        room=p["room"]
        if mode=="potion":
            t=self.get(p,c["to"]) if c.get("to") else p
            require(t["kind"]=="player" and distance(t,p["at"])<=5 and not t["dead"],"需在存活的同伴身旁")
            require(t["hp"]<t["maximum"],"生命已满")
            self.spend(p,"action")
            d=self.dice.roll(e.get("heal","2d4+2"))
            self.log(p["name"]+"使用"+e["name"]+" · "+notation(d),room,"roll",dice=d)
            self.restore(t,d["total"])
            self.consume(e)
        elif mode=="armor":
            from .appearance import toggle
            return toggle(self,p,e)
        elif mode=="wear":
            require(e.get("owner")==p["id"],"请先把衣物收进行囊")
            self.spend(p,"interact")
            if p.get("worn")==e["id"]:
                p.pop("worn",None)
                p["effects"].pop("cloak",None)
                self.log(p["name"]+"收起了"+e["name"]+"。",room,"story")
            else:
                p["worn"]=e["id"]
                p["effects"]["cloak"]=e.get("hue","211e26")
                self.log(p["name"]+"披上"+e["name"]+"。",room,"story")
        elif mode=="food":
            self.spend(p,"interact")
            self.log(p["name"]+"吃掉了"+e["name"]+"。",room,"story")
            self.consume(e)
        elif mode=="torch":
            self.spend(p,"action")
            self.consume(e)
            p["effects"]["light"]=self.s["clock"]+3600
            self.log(p["name"]+"点燃一支火把。",room,"world")
        elif mode=="refill":
            water=next((v for v in self.bag(p["id"]) if v.get("tag")=="water"),None)
            require(water and water.get("empty"),"需要一只空水袋")
            self.spend(p,"interact")
            water.update(empty=False,name="水袋 · 满")
            self.log(p["name"]+"重新灌满水袋。",room,"world")
        elif mode=="lamp":
            self.spend(p,"interact")
            e["lit"]=not e.get("lit")
            self.log(p["name"]+("点亮了" if e["lit"] else "熄灭了")+e["name"]+"。",room,"world")
        elif mode=="hook":
            self.spend(p,e.get("cost","interact"))
            self.trigger("use",e,p)
        else:
            raise RuleError("请告诉主持人你打算如何使用它")
        self.spend_time(p)

    def handle_item(self,p,e,c):
        verb=c["verb"]
        pid=p["id"]
        if verb=="look":
            self.log(e.get("detail",e.get("desc",e["name"])),pid,"inspect",target=e["id"],actor=pid)
            return
        if verb=="use":
            self.use(p,e,c)
            return
        if verb=="equip":
            require(e.get("use")!="armor","请用穿戴动作")
            require(p["equip"]!=e["id"],"已拿在手上")
            require(not p["equip"],"请先收起或放下手上的东西")
            self.spend(p,"interact")
            p["equip"]=e["id"]
            msg="拿出"+e["name"]
        elif verb=="unequip":
            require(p["equip"]==e["id"],"手中没有此物")
            self.spend(p,"interact")
            p["equip"]=""
            msg="收起"+e["name"]
        elif verb=="give":
            q=self.get(p,c["to"])
            require(q["kind"]=="player" and q!=p and q["hp"] and distance(q,p["at"])<=5,"请选择身边清醒的队友")
            self.spend(p,"interact")
            self._carry(e,q)
            msg="把"+e["name"]+"交给"+q["name"]
        else:
            require(verb=="drop","不能这样操作")
            if p["equip"]!=e["id"]:
                self.spend(p,"interact")
            self._put(e,p["room"],p["at"])
            msg="放下了"+e["name"]
        self.log(p["name"]+msg+"。",p["room"],"world",actor=pid,target=e["id"])
        self.spend_time(p,2)
        self.trigger(verb,e,p)
