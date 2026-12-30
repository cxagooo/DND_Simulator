"""Fully explored, disposable boards. Never applied to a saved game."""
from server import layout
from server.game import Game
from server.store import DEFAULT
from server.world import load_module


def boards():
    game=Game(load_module(DEFAULT))
    game.add_player()
    seat=game.player("p1")
    seat.update(visited=list(game.rooms),known=list(game.things))
    for e in game.things.values():
        if e.get("pair"):
            e["open"]=True
    levels={}
    for room,level in layout.geometry(game)[0].items():
        levels.setdefault(level,[]).append(room)
    for level,rooms in levels.items():
        seat.update(room=rooms[0],at=game.free_at(rooms[0],[3,3]))
        view=game.view("p1")
        assert set(rooms)=={r["id"] for r in view["floorplan"]["rooms"]}
        yield level,view
