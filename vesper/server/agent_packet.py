"""DM input projection. Only the persistent DM has a previous packet to build on."""
from copy import deepcopy

from .store import dumps
from .world import fields


# Keep geometry, perception, equipment and mechanical state. Names and ids are
# always available for targeting, even if the model no longer has an old turn.
PIECE = ("id name kind room at map_at grid_ft size wall offset opaque block open lit fire ruined "
         "prone dead effects obscured parent socket count held worn armor_ac aid_ally "
         "hp maximum level role shield wound leads detail variant")
LIVE = ("id name role level room at map_at map_level hp maximum base ac slots slot_max "
        "resources effects saves stable dead prone turn speed arrows second equip worn armor "
        "weapon shield loadout hd hd_left wrath wrath_max companion companion_state removed")


def live_card(card):
    return fields(card, LIVE)


def combatants(state):
    """Private combat state outside the player cards, including hidden enemies."""
    return {key:live_card(state["things"][key]) for fight in state["fights"].values()
            for key in fight["order"] if key not in state["players"] and key in state["things"]}


def seat_encounters(game):
    """Compact, actual client projections for checking visibility after a DM action."""
    seats={}
    for pid in game.players:
        v=game.view(pid)
        seats[pid]=dict(room=v["room"]["id"],round=v["round"],active=v["active"],
                        order=[e["id"] for e in v["order"]],
                        visible_cast=[e["id"] for e in v["here"] if e.get("kind") in ("foe","npc")])
    return seats


def piece(obj):
    result = fields(obj, PIECE)
    if "feet" in obj and obj["feet"] != result.get("grid_ft"):
        result["feet"] = obj["feet"]
    if result.get("map_at") == result.get("at") and "room" not in result:
        result.pop("map_at", None)
    if obj.get("hand"):
        result["hand"] = fields(obj["hand"], "id name")
    return result


def seat_view(view):
    room = fields(view["room"], "id name size void light fog energy terrain origin map_level")
    if "terrain" in room:
        # Terrain can describe actual slopes. Only remove the renderer palette.
        terrain = room["terrain"]
        if isinstance(terrain, dict) and isinstance(terrain.get("land"), dict):
            room["terrain"] = dict(terrain, land={k:v for k,v in terrain["land"].items()
                                                 if k not in ("colors","road_colors")})
    me = {k:v for k,v in view["me"].items() if k not in ("notes","face","portrait","abilities","slot_names","bonuses","gear_options","gear_pending","transfer_pending","quickbar")}
    me["known_sources"] = {row["key"]:row["parts"] for row in view["me"].get("bonuses",[]) if row["parts"]}
    result = fields(view, "ticket round order active vote connected open_links zones")
    result.update(room=room, me=me, here=[piece(o) for o in view["here"]],
                  nearby=[piece(o) for o in view["nearby"]],
                  party=[fields(p, "id name hp maximum dead stable near location") for p in view["party"]])
    return result


def excerpt(notes):
    """Only shorten the text on the wire. Always compare complete sections."""
    return dict(sections=list(notes), last_entries={k:v[:450] for k,v in list(notes.items())[-4:]},
                hint="节选，完整章节用 vesper_read source=notes 加 query 或 offset 查。")


class ContextWindow:
    """Per worker, never persisted. Promote only a successfully consumed input.

    Deltas compare the *input* snapshots, never a world reread after the reply.
    That way changes made by humans, tools and the DM also reach the next turn.
    """
    def __init__(self):
        self.reset()

    def reset(self):
        self.previous = {}
        self.pending = {}

    def accept(self):
        self.previous.update(self.pending)
        self.pending = {}

    def _start(self, channel, rev):
        self.channel = channel
        self.rev = rev
        self.pending = {}
        self.changes = {}

    def _section(self, target, name, values, *, seat=None, notes=False):
        key = (self.channel, name, seat)
        self.pending[key] = (self.rev, deepcopy(values))
        old = self.previous.get(key)
        label = name if seat is None else name + "." + seat
        if old is None or old[0] > self.rev:
            target[name] = excerpt(values) if notes and len(dumps(values)) > 2400 else values
            return
        base, prior = old
        changed = {k:v for k,v in values.items() if k not in prior or prior[k] != v}
        patch = dict(base_rev=base)
        if notes and len(dumps(changed)) > 2400:
            patch["excerpt"] = excerpt(changed)
        elif changed:
            patch["set"] = changed
        removed = [k for k in prior if k not in values]
        if removed:
            patch["removed"] = removed
        self.changes[label] = patch

    def _finish(self, packet, recent, notes):
        self._section(packet, "dm_notes", notes, notes=True)
        if self.changes:
            packet["changes"] = self.changes
        # A queued declaration can have a lower event number than a newer DM
        # reply. Track ids instead of dropping everything before a high-water mark.
        key = (self.channel, "recent")
        seen = self.previous.get(key, ())
        self.pending[key] = {e["n"] for e in recent}
        anchor = {e["n"] for e in recent[-2:]}
        if "speaker" in packet:
            last = next((e for e in reversed(recent) if e["speaker"] == "DM" and not e.get("shared_by")
                         and packet["speaker"] in e["delivered_to"]), None)
            if last:
                anchor.add(last["n"])
        packet["recent"] = [e for e in recent if e["n"] not in seen or e["n"] in anchor]
        return packet

    def player(self, packet, memory):
        self._start("player", packet["rev"])
        who = packet["speaker"]
        view = packet["seat_view"]
        public = seat_view(view)
        self._section(public, "bag", {o["id"]:fields(o,"name count held worn open lit empty tag use armor_ac aid_ally")
                                     for o in view["bag"]}, seat=who)
        self._section(public["me"], "notes", view["me"].get("notes", {}), seat=who, notes=True)
        board = dict(packet["board"])
        self._section(board, "roster", board.pop("roster", {}))
        # Only current visible NPCs, in the host-only part. Full memory via world.
        npcs = {o["id"] for o in public["here"] + public["nearby"] if o.get("kind") in ("npc","foe")}
        self._section(board, "memory", {k:dict(count=len(v), latest=v[-1][:300])
                                        for k,v in memory.items() if k in npcs and v}, seat=who)
        result = fields(packet, "rev clock speaker request dm_commands shared shared_earlier")
        result.update(board=board, seat_view=public)
        return self._finish(result, packet["recent"], packet["dm_notes"])

    def private(self, packet):
        data = packet["resources"]
        self._start("private", data["rev"])
        current = fields(data, "rev title clock trackers combatants prompts rooms seat_views zones ended")
        current["players"] = {k:live_card(v) for k,v in data["players"].items()}
        for pid,card in data["players"].items():
            self._section(current["players"][pid], "bag", {o["id"]:o for o in card["bag"]}, seat=pid)
        self._section(current, "roster", data.get("roster", {}))
        for key in ("cast","memory","flags"):
            self._section(current,key,data.get(key,{}))
        return self._finish(dict(channel="human_dm_private", human_dm=packet["human_dm"],
                                 resources=current), packet["recent"], packet["dm_notes"])
