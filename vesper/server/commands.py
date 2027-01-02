"""Small conveniences for the host. Each command has one declared purpose."""
from .catalog import VERBS
from .primitives import require, RuleError, point, integer, string
from . import layout


class Shortcuts:
    def act(self,pid,cmd,*,directed=False):
        # Only an explicit DM command can select its own actor. A player's
        # declaration always keeps the seat provided by the caller.
        if directed:
            pid=cmd.get("actor",pid)
        k=cmd.get("verb")
        if k=="sequence":
            steps=cmd["steps"]
            require(isinstance(steps,list) and 0<len(steps)<=100 and all(
                s.get("verb") in VERBS for s in steps),"请提供单层指令列表")
            for child in steps:
                self.act(pid,child,directed=directed)
            return
        require(k in VERBS,"没有这个快捷工具，请直接指定棋盘变更")
        if directed:
            require(isinstance(pid,str) and pid,"主持快捷操作请在 cmd 或每个步骤中写 actor 编号")
            require(k not in ("answer","cancel"),"玩家检定由本人确认。主持可用 dismiss 撤销待办")
        if directed and pid not in self.players:
            p=self.piece(pid)
            require(p["kind"] in ("npc","foe") and k in (
                "move","attack","shoot","flame","open","close","ignite","douse","roll","end","stand",
                "inspect","look","gaze"),"请用 vesper_adjudicate 指定该棋子的动作和结果")
        else:
            p=self.player(pid)
        key=cmd.get("target")
        e=self.piece(key) if key else None
        if k=="move":
            dest={field:cmd[field] for field in ("room","at","map_at","level","map_path","path","to") if field in cmd}
            if pid in self.players and ("at" in cmd or "map_at" in cmd) and not (cmd.get("map_path") or cmd.get("path")):
                # Try an animation on the player's existing projection. If a
                # guide cannot be drawn, still place the piece where the DM said.
                try:
                    guide=self.preview(pid,dest)
                    dest["animate"]=cmd.get("animate",True)
                    if guide["path"]:
                        dest["path"]=guide["path"]
                    elif guide["map_path"]:
                        dest["map_path"]=guide["map_path"]
                except RuleError:
                    pass
            self.apply_ops([dict(op="relocate",id=pid,**dest)],p)
        elif k=="approach":
            guide=self.preview(pid,cmd)
            if not guide["map_path"]:
                require(guide["cost"]==0,"没有连续参考线，请直接指定落点")
                return
            dest=guide["map_path"][-1]
            self.apply_ops([dict(op="route",id=pid,room=e["room"],map_at=dest,map_path=guide["map_path"],animate=cmd.get("animate",True))],p)
        elif k=="enter":
            twin=self.piece(e.get("pair"))
            at=point(cmd.get("at",twin["at"]))
            trail=layout.geometry(self)[2].get(key) if e.get("room")==p["room"] else None
            op=dict(op="relocate",room=twin["room"],at=at,id=pid)
            if trail and at==twin["at"]:
                op["map_path"]=trail
                op["animate"]=cmd.get("animate",True)
            self.apply_ops([op],p)
            self.remember_route(p,e)
        elif k in ("open","close","ignite","douse"):
            attrs={"open":k=="open"} if k in ("open","close") else {"fire":int(k=="ignite")}
            self.apply_ops([dict(op="edit",id=key,set=attrs)],p)
        elif k in ("take","give","equip"):
            op=dict(op="give",id=key,to=cmd["to"] if k=="give" else pid)
            if k=="give" and "count" in cmd:
                op["count"]=cmd["count"]
            self.apply_ops([op],p)
            if k=="equip":
                p["equip"]=key
        elif k=="unequip":
            p["equip"]=""
        elif k=="drop":
            self.apply_ops([dict(op="relocate",id=key,room=p["room"],at=cmd.get("at",p["at"]))],p)
        elif k=="use":
            self.apply_ops([dict(op="toggle_armor",id=key,to=pid,seconds=cmd.get("seconds",0))],p)
        elif k in ("inspect","look","gaze","custom"):
            info=e.get("commands",{}).get(cmd.get("key"),{}) if k=="custom" else {
                field:e.get(field) for field in ("desc","detail","clues","on") if field in e}
            self.answer["reference"]=info
        elif k=="stand":
            p["prone"]=False
        elif k=="end":
            for track in self.s["fights"].values():
                if track.get("active")==pid:
                    track["active"]=""
        elif k in ("answer","cancel"):
            self.record_choice(p,cmd)
        elif k=="pin":
            self.apply_ops([dict(op="ping",room=p["room"],at=cmd["at"],to=pid)],p)
        elif k=="shield":
            p.get("gear_slots",{}).pop("off",None)
            p["shield"]=not p.get("shield")
        elif k=="light":
            p["effects"]["light"]=not p["effects"].get("light")
        elif k in ("roll","attack","shoot","flame"):
            data=dict(op="roll",mode=integer(cmd.get("mode",0),-1,1))
            if k=="roll":
                data.update(expr=string(cmd["expr"],20),to=cmd.get("to",pid if pid in self.players else "gm"))
            elif k=="flame":
                data.update(expr=cmd.get("expr",f"1d20{e.get('dex',0):+d}"),to=cmd.get("to","gm"),
                            label=e["name"]+" · 敏捷豁免")
            else:
                data.update(op="hit",ac=cmd.get("ac",e.get("ac",0)),to=cmd.get("to","gm"),
                            expr=cmd.get("expr",f"1d20{p.get('hit',0):+d}"),label=p["name"]+" · 命中比较")
            self.calculation(data,None,p)
        else:
            raise RuleError("请用棋盘操作明确指定结果")
