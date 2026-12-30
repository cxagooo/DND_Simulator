"""Validate one ordinary rule request for offline historical DMs."""
import re

from server import layout
from server.primitives import ident, in_room, integer, point, require, string


def rule_command(g,q,raw):
    """Rebuild an ordinary tool call. A model cannot supply actors, ops or new rules."""
    from .catalog import ABILITIES, RULES, NEAR_ACTIONS
    require(q["channel"]=="declare" and isinstance(raw,dict),"这条发言不能执行动作")
    verb=raw.get("verb")
    require(verb in RULES,"不支持此动作")
    p=g.player(q["actor"])
    cmd=dict(verb=verb)
    for k in ("target","to"):
        if raw.get(k):
            key=ident(raw[k])
            if not g.visible(p,g.things.get(key)):
                require(k=="target" and (verb in NEAR_ACTIONS or verb in ABILITIES) and
                        layout.in_projection(g,p,key),"该目标不在此席当前画面中")
            cmd[k]=key
    if verb=="custom":
        cmd["key"]=ident(raw["key"])
    if verb in ("move","pin","cloud"):
        cmd["at"]=point(raw["at"])
        if verb=="move" and raw.get("room"):
            cmd["room"]=ident(raw["room"])
            g.across(p,cmd)
        require(in_room(g.rooms[cmd.get("room",p["room"])],cmd["at"]),"坐标越界")
    if verb=="rest":
        cmd["kind"]=raw["kind"]
    if verb=="roll":
        cmd.update(expr=string(raw["expr"],20),mode=integer(raw.get("mode",0),-1,1))
        if raw.get("private") is True:
            cmd["private"]=True
    if verb in ("vote","answer","cancel"):
        key="vote" if verb=="vote" else "ticket"
        ticket=g.view(p["id"])[key]
        require(ticket and q[key]==ticket["id"],"待办已变化")
        cmd["ticket"]=ticket["id"]
        if verb=="vote":
            require(type(raw.get("yes")) is bool,"请说明投票意愿")
            cmd["yes"]=raw["yes"]
        elif verb=="answer":
            cmd["choice"]=raw["choice"]
            if "reported" in raw:
                faces=raw["reported"]
                require(isinstance(faces,list) and faces and len(faces)==ticket.get("report_count"),"本次不能报点")
                points=[integer(x,1,20) for x in faces]
                spoken=[int(x) for x in re.findall(r"(?<![0-9dD])([0-9]{1,2})(?![0-9])",q["text"])]
                require(spoken[-len(points):]==points,"玩家没有报出这些骰面")
                cmd["reported"]=points
    # The DM interprets consent in context, including replies to a warning.
    if verb in ("attack","shoot","flame","bolt","spark","missile","ignite","custom","cloud"):
        cmd["confirm"]=True
    if verb in ("move","approach","enter") and raw.get("confirm") is True:
        cmd["confirm"]=True
    return cmd
