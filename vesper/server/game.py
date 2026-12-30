"""Live tabletop. A declaration, a die, an edit and a delivery are independent facts."""
import secrets

from . import audience, measure
from .commands import Shortcuts
from .director import Director
from .primitives import require, string, integer, parse_roll, notation
from .world import World, fields
from .zones import Zones


class Game(World,Director,Shortcuts,Zones):
    _ruling=None

    def declare(self,pid,text):
        p=self.player(pid)
        text=string(text,1500)
        e=self.log(text,pid,"player",actor=pid,name=p["name"])
        q=dict(id=secrets.token_hex(7),actor=pid,actor_name=p["name"],text=text,room=p["room"],
               target="",channel="declare",state="open",time=self.s["clock"],event=e["n"],
               audience=[pid],scene_seats=[x["id"] for x in self.party(p["room"])],
               ticket=self.s["pending"].get(pid,{}).get("id"),vote=self.s["vote"].get("id"))
        self.s["inbox"].append(q)
        self.answer["request"]=q["id"]
        return q

    def prompt(self,o,to):
        k=o["op"]
        if k=="dice_policy":
            require(type(o["physical"]) is bool,"实体骰选项需要布尔值")
            self.s["physical"]=o["physical"]
            return
        pending=self.s["pending"]
        p=self.player(to)
        if k=="dismiss":
            require(not o.get("ticket") or pending.get(to,{}).get("id")==o["ticket"],"票号已变化")
            pending.pop(to,None)
            return
        label=string(o["label"],300)
        data=dict(room=p["room"],issued_rev=self.s["rev"]+1)
        if self._ruling:
            data["attempt"]=self._ruling["text"]
            data["requested_by"]=self._ruling["id"]
        if k=="check":
            mode=integer(o.get("mode",0),-1,1)
            parse_roll(o["expr"],mode)
            data.update(expr=o["expr"],mode=mode)
            if "dc" in o:
                data.update(dc=integer(o["dc"],-99999,99999),show_dc=bool(o.get("show_dc")))
            choices={"roll":"投骰","cancel":"放弃"}
        else:
            choices={"yes":"确认","cancel":"取消"}
        if o.get("replace"):
            pending.pop(to,None)
        self.ticket(p,k,label,choices,**data)

    def roll_check(self,pid,ticket):
        t=self.s["pending"].get(pid)
        require(t and t["kind"]=="check" and t["id"]==ticket and "roll" in t["choices"],
                "这次检定已结束或不属于当前席位")
        q=self.declare(pid,self.player(pid)["name"]+"为这次检定投骰。")
        self.ruling(q["id"],dict(verb="answer",ticket=ticket,choice="roll"),step="ticket-"+ticket)
        self.answer["dice"]=q["check"]["dice"]

    def record_choice(self,p,cmd):
        """Record the chosen ticket and the exact faces. Legacy plans are inert DM notes."""
        q=self._ruling
        pid=p["id"]
        t=self.s["pending"].get(pid)
        require(t and cmd.get("ticket",t["id"])==t["id"] and (not q or q.get("ticket")==t["id"]),"票号已变化")
        choice="cancel" if cmd["verb"]=="cancel" else cmd["choice"]
        record=dict(ticket=t["id"],choice=choice,**fields(t,"label attempt dc requested_by"))
        if choice=="roll":
            require(t.get("expr") and "roll" in t["choices"],"这张票没有骰式，主持可直接指定 roll")
            if "reported" in cmd:
                import re
                reported=cmd["reported"]
                require(isinstance(reported,list) and reported and len(reported)==self.report_count(t),"这次没有对应的实体骰")
                points=[integer(v,1,20) for v in reported]
                if q:
                    said=[int(x) for x in re.findall(r"(?<![0-9dD])([0-9]{1,2})(?![0-9])",q["text"])]
                    require(said[-len(points):]==points,"报点与玩家原文不符")
                t=dict(t,reported=points)
            die=self.dice.personal(t,t["expr"],t.get("mode",0))
            record["dice"]=die
            self.log(t["label"]+" · "+notation(die),pid,"roll",actor=pid,dice=die,internal=True)
        else:
            require(choice in t["choices"] or choice=="cancel","请确认选项")
        if q:
            q["check"]=record
            if t.get("plan"):
                q["legacy_prompt"]=t["plan"]
        self.s["pending"].pop(pid)

    def calculation(self,o,e,p):
        """A hit is arithmetic. Only an explicit damage/heal edit changes a counter."""
        k=o["op"]
        die=None
        if k in ("roll","hit"):
            if k=="hit":
                ac=integer(o["ac"],-99999,99999)
            die=self.dice.roll(o["expr"],o.get("mode",0))
            label=o.get("label","命中比较" if k=="hit" else "投骰")
            text=label+" · "+notation(die)
            attrs=dict(dice=die,internal=True)
            if k=="hit":
                attrs.update(ac=ac,margin=die["total"]-ac)
                text+=f" 对 AC {ac} · 差值 {attrs['margin']:+}"
            if p:
                attrs["actor"]=p["id"]
            self.log(text,self.address(o.get("to","gm"),p),"roll",**attrs)
            return
        require(sum(x in o for x in ("amount","expr","roll_key"))==1,"请指定 amount、expr 或 roll_key")
        field=o.get("field","hp" if "hp" in e else "durability")
        require(field in ("hp","durability") and e.get(field) is not None,"请先用 edit 设定 hp 或 durability")
        if "roll_key" in o:
            q=self._ruling or {}
            result=q.get("check") if o["roll_key"]=="$check" else q.get("dm_rolls",{}).get(o["roll_key"])
            require(result and result.get("dice"),"找不到此骰面")
            amount=max(0,result["dice"]["total"])
        elif "expr" in o:
            die=self.dice.roll(o["expr"])
            amount=max(0,die["total"])
        else:
            amount=integer(o["amount"],0,999999)
        before=e[field]
        e[field]=max(0,before-amount) if k=="damage" else before+amount
        attrs=dict(target=e["id"],amount=amount,internal=True)
        if o.get("by"):
            attrs["by"]=self.piece(o["by"])["id"]
        if k=="heal":
            attrs["actor"]=e["id"]
        if die:
            attrs["dice"]=die
        to=o.get("to",e["id"] if e["id"] in self.players else "gm")
        self.log(f"{e['name']} · {field} {before} → {e[field]}",self.address(to,p),k,**attrs)

    def preview(self,pid,cmd):
        return measure.preview(self,self.player(pid),cmd)

    def request(self,qid):
        q=next((q for q in self.s["inbox"] if q["id"]==qid),None)
        require(q and q["state"]=="open","请求已处理或不存在")
        return q

    def ruling(self,qid,cmd,*,ops=None,step=None):
        """Save one explicitly selected step. The request remains writable until reply."""
        q=self.request(qid)
        p=self.player(q["actor"])
        start=len(self.events)
        self._ruling=q
        try:
            if cmd is not None:
                self.act(p["id"],cmd)
            else:
                require(ops,"请提供棋盘改动")
                self.apply_ops(ops,p)
        finally:
            self._ruling=None
        for ev in self.events[start:]:
            if ev["kind"] in ("dm","player","animation"):
                continue
            if p["id"] in ev["to"]:
                q.setdefault("facts",[]).append(ev["text"])
            else:
                q.setdefault("dm_facts",[]).append(fields(ev,"kind text target amount dice margin ac"))
        q.setdefault("facts",[])
        q.update(channel="outcome",command=cmd or {"verb":"ruling"})
        q.setdefault("steps",[]).append(dict(key=step,**(dict(cmd=cmd) if cmd is not None else dict(ops=ops))))
        q.pop("retry_rev",None)
        self.answer["request"]=qid

    def reply(self,qid,text,ops=None,audience=None,approve=False):
        q=self.request(qid)
        p=self.player(q["actor"])
        self._ruling=q
        try:
            if q["channel"]=="review" and self.s["pending"].get(p["id"],{}).get("qid")==qid:
                self.s["pending"].pop(p["id"])
            if approve:
                require(q.get("intent"),"没有待确认的指令")
                self.act(p["id"],q["intent"])
            self.apply_ops(ops or [],p,self.things.get(q.get("target")))
            if text:
                target=self.address(audience or q["actor"],p)
                self.log(string(text,3600),target,"dm")
                q["delivered_to"]=target
        finally:
            self._ruling=None
        q.update(state="answered",reply=text)
        for key in ("handoff","handoff_reason","handoff_rev","retry_rev"):
            q.pop(key,None)

    def acts(self,p,e):
        """These are drafting suggestions. Never consult ability, range or turn state."""
        if e.get("owner"):
            return ["look","give","drop","use","unequip" if p["equip"]==e["id"] else "equip"]
        actions=["approach","inspect","gaze"]
        if e["kind"] in ("door","container"):
            actions.insert(0,"close" if e.get("open") else "open")
            if e["kind"]=="door":
                actions.append("enter")
        if e["kind"]=="item" or e.get("portable"):
            actions.insert(0,"take")
        if e.get("fire"):
            actions.insert(0,"douse")
        if e.get("fuel"):
            actions.append("ignite")
        if e.get("use"):
            actions.append("use")
        if e["kind"]=="player":
            actions.append("aid")
        actions.append("attack")
        return actions

    def permitted(self,p,spec,source=None):
        # The old command's script, conditions and costs are private source material.
        return all(k in p.get("known",[]) for k in spec.get("know",[]))
