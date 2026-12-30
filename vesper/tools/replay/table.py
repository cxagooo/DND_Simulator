"""Compatibility harness for scripted offline journeys on temporary databases."""
from server.store import Table as LiveTable
from server.director import validate_world
from server.primitives import RuleError,require
from .game import Game
import secrets

class Table(LiveTable):
    def _game(self,db):
        return Game(super()._game(db).s,self.dice)

    def act(self,token,uid,cmd,rev=None):
        """Local rules API for old host scripts. Never exposed by the player server."""
        with self.db(True) as db:
            pid=self.authenticate(db,token)
            g=self._game(db)
            result=self._known(db,pid,uid,cmd)
            if not result:
                if cmd.get("verb") not in ("chat","pin","roll","answer","cancel","vote"):
                    require(rev is None or g.s["rev"]==rev,"桌面已发生变化，请核对后重试")
                g.act(pid,cmd)
                if self.narrate and cmd["verb"]=="consult":
                    # The approval may come from a different process via MCP.
                    g.s["inbox"][-1]["narrate"]=True
                elif self.narrate and cmd["verb"] not in ("chat","pin","look","cancel"):
                    g.narrate_result(g.player(pid))
                result=self._commit(db,g,pid,uid,cmd)
            return dict(receipt=result,view=g.view(pid))

    def resolve(self,qid,cmd,rev=None,uid=None,*,allow_speech=False):
        """Local DM tool. The client has no access to this interface."""
        uid=uid or secrets.token_hex(10)
        action=dict(resolve=qid,command=cmd)
        with self.db(True) as db:
            prior=self._known(db,"gm",uid,action)
            if prior:
                return prior
            g=self._game(db)
            self._check_revision(g,rev,allow_speech)
            if cmd.get("verb")=="sequence":
                g=self._steps(g,qid,cmd["steps"])
            else:
                g.ruling(qid,cmd)
            result=self._commit(db,g,"gm",uid,action)
            return dict(result,events=g.events)

    def _steps(self,g,qid,steps):
        """Save the completed prefix, stopping before the next real player decision."""
        from copy import deepcopy
        from .commands import rule_command
        require(isinstance(steps,list) and 1<=len(steps)<=12,"连续行动步数无效")
        original=next((q for q in g.s["inbox"] if q["id"]==qid),None)
        require(original and original["state"]=="open" and original["channel"]=="declare","行动已经处理")
        pid=original["actor"]
        facts=[]
        audience=original["audience"][:]
        executed=[]
        for raw in steps:
            trial=Game(deepcopy(g.s),self.dice)
            q=next(q for q in trial.s["inbox"] if q["id"]==qid)
            private=q.pop("dm_facts",[])
            q["channel"]="declare"
            q.pop("facts",None)
            q["room"]=trial.player(pid)["room"]
            try:
                cmd=rule_command(trial,q,raw)
                trial.ruling(qid,cmd)
                validate_world(trial.s)
            except (RuleError,KeyError,TypeError,IndexError,ValueError):
                if not executed:
                    raise
                prior=next(r for r in g.s["inbox"] if r["id"]==qid)
                prior["facts"].append("局面改变，后续一步无法执行，已停下。")
                break
            trial.events=g.events+trial.events
            g=trial
            executed.append(cmd)
            facts+=q["facts"]
            if private:
                q["dm_facts"]=private+q.get("dm_facts",[])
            audience=[i for i in audience if i in q["audience"]]
            q.update(facts=facts[:],audience=audience or [pid],command={"verb":"sequence","steps":executed[:]})
            p=g.player(pid)
            if (g.s["pending"] or g.active_fight(p) or p["hp"]<=0 or g.s["ended"] or
                    cmd["verb"] not in ("move","approach","equip","unequip","take","drop","shield") or
                    any("dice" in ev for ev in g.events)):
                break
        return g
