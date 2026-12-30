"""Explicit delivery addresses. A seat receiving text does not imply character knowledge."""
import re

from .primitives import require

SCOPE=r"(?:self|scene|team|p[1-9][0-9]*(?:,p[1-9][0-9]*)*)"


def seats(g,to,q=None,actor=None):
    """Expand names at delivery. 'scene' denotes the roster when the player spoke."""
    actor=(q or {}).get("actor") or actor
    if to=="self":
        to=[actor]
    elif to=="scene":
        to=(q or {}).get("scene_seats") or (q or {}).get("audience") or [actor]
    elif to=="team":
        to=g.players
    elif isinstance(to,str):
        if to in g.rooms:
            to=[p["id"] for p in g.party(to)]
        else:
            require(re.fullmatch(SCOPE,to),"请指定席位、self、scene、team 或房间")
            to=to.split(",")
    require(isinstance(to,list) and all(k in g.players for k in to),"收信席位无效")
    return list(dict.fromkeys(to))


def share(g,q,to):
    """Append a delivery event without rewriting an older journal page or leaking later text."""
    require(q and q.get("event"),"转发原话需要当前宣告")
    sent=q.setdefault("sent_to",q.get("audience",[q["actor"]])[:])
    recipients=[k for k in seats(g,to,q) if k not in sent]
    if recipients:
        g.log(q["text"],recipients,"player",actor=q["actor"],
              name=q.get("actor_name",g.player(q["actor"])["name"]),forward_of=q["event"])
        sent.extend(recipients)
