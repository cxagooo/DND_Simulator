"""Build isolated player projections for art/interaction tests."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server.store import DEFAULT, ROOT
from tools.replay.game import Game
from server.game import Game as Board
from server.world import load_module
from server.primitives import Dice
from server.catalog import MODELS
from tools.open_levels import boards

out=ROOT/".local"/"qa"
out.mkdir(parents=True,exist_ok=True)
for level,view in boards():
    (out/("level_"+level+".json")).write_text(json.dumps(view,ensure_ascii=False))
def save(g,key):
    (out/(key+".json")).write_text(json.dumps(g.view("p1"),ensure_ascii=False))
road=Board(load_module(ROOT/"modules"/"black_road.json"))
road.add_player()
save(road,"gear")
road.add_player(role=1)
save(road,"transfer")
road.add_player(role=2)
for pid in road.players:
    (out/("quick_"+pid+".json")).write_text(json.dumps(road.view(pid),ensure_ascii=False))

road.apply_ops([dict(op="give",id="p1_g3",to="p2")])
save(road,"quick_without_spears")

def example(g,words,cmd,reply):
    # Reproduce pre-board scenes for historical screenshots.
    g.declare("p1",words)
    q=g.s["inbox"][-1]
    g.ruling(q["id"],cmd)
    g.reply(q["id"],reply)

for start in ("main","bedroom","gallery","cellar","foyer","reprise"):
    for seats in [1,4]:
        g=Game(load_module(DEFAULT,start))
        for i in range(seats):
            g.add_player(role=i)
        save(g,start+("4" if seats==4 else ""))
        if start=="foyer" and seats==1:
            g.act("p1",dict(verb="inspect",target="elder"))
            save(g,"elder_seen")
        if start=="bedroom" and seats==1:
            g.act("p1",dict(verb="equip",target="elder"))
            save(g,"held")
            g.act("p1",dict(verb="custom",target="elder",key="show",confirm=True))
            save(g,"shown")
            g.act("p1",dict(verb="unequip",target="elder"))
            g.dice=Dice(lambda sides:sides)
            g.act("p1",{"verb":"inspect","target":"mirror"})
            save(g,"glass")
            example(g,"我拉开木衣柜，看看里面放了什么。",dict(verb="open",target="wardrobe"),
                "柜门轻响，里头只剩一层灰和几缕蛛丝。")
            rolls=iter([8,18,10,7,6])
            g.dice=Dice(lambda _:next(rolls))
            g=Game(g.s,g.dice)
            example(g,"我把那扇关着的木门推开，先站在门外。",dict(verb="open",target="bedroom_nursery"),
                "门缝里露出一张婴儿床。一只苍白的手忽然伸向你的肩头。掷先攻。")
            save(g,"initiative")
            g.s["physical"]=True
            save(g,"physical")
            example(g,"我投先攻。",dict(verb="answer",ticket=g.s["pending"]["p1"]["id"],choice="roll"),
                "你掷出了 18，加上先攻调整值共 19。她的手还没碰到你，你先行动。")
            save(g,"draft_battle")
            g.act("p1",dict(verb="flame",target="shade",confirm=True))
            g.act("p1",dict(verb="end"))
            save(g,"battle")
        if start=="gallery" and seats==1:
            g.act("p1",dict(verb="ignite",target="family",confirm=True))
            save(g,"fire")
        if start=="main" and seats==4:
            g.act("p1",dict(verb="cloud",at=[6,4],confirm=True))
            save(g,"fog")
g=Game(load_module(DEFAULT))
g.add_player(role=0)
for area in g.rooms:
    p=g.player("p1")
    p.update(room=area,at=g.free_at(area,[3,3]),visited=[area])
    g.s["events"][-1]["text"]=g.rooms[area]["intro"]
    save(g,"room_"+area)

for sides in (4,6,8,10,12,20,100):
    g=Game(load_module(DEFAULT,"bedroom"))
    g.add_player()
    g.act("p1",dict(verb="roll",expr=("1d100" if sides==100 else ("1d20+3" if sides==20 else f"2d{sides}+2")),mode=int(sides==20)))
    save(g,"dice"+str(sides))

for obj in ("panel","upper_servants","shelf","frieze","ivory","cradle","locker","bureau","oven"):
    g=Game(load_module(DEFAULT),Dice(lambda sides:sides))
    g.add_player()
    e=g.things[obj]
    g.player("p1").update(room=e["room"],at=g.free_at(e["room"],e["at"],adjacent=True),visited=[e["room"]])
    g.s["events"][-1]["text"]=g.rooms[e["room"]]["intro"]
    if e["kind"]=="container":
        e["locked"]=False
        g.act("p1",{"verb":"open","target":obj})
    g.act("p1",{"verb":"inspect","target":obj})
    save(g,obj+"_seen")

g=Game(load_module(DEFAULT,"foyer"))
g.add_player()
g.apply_ops(json.loads((ROOT/"examples"/"clock.json").read_text()))
save(g,"clock")
g.dice=Dice(lambda sides:sides)
g.act("p1",dict(verb="inspect",target="clockwork"))
save(g,"clock_seen")
for index in range(0,len(MODELS),12):
    g=Game(load_module(DEFAULT,"foyer"))
    g.add_player()
    g.apply_ops([dict(op="room",area={"id":"catalog","name":"工坊","size":[17,14],"floor":"展台","intro":"陈列测试。","theme":"stone"}),
                 dict(op="relocate",id="p1",room="catalog",at=[8,12])])
    for i,model in enumerate(MODELS[index:index+12]):
        if model!="assembly":
            g.apply_ops([dict(op="spawn",entity=dict(id=f"display{i}",room="catalog",name=model,model=model,at=[2+i%4*4,2+i//4*4]))])
    save(g,"display"+str(index//12))

# Four consecutive snapshots for the same seat and board. No running session.
g=Game(load_module(DEFAULT,"foyer"))
g.add_player(role=0)
save(g,"threshold")
g.act("p1",dict(verb="open",target="foyer_hall"))
save(g,"openhall")
g.act("p1",dict(verb="move",room="hall",at=[4,5]))
save(g,"crossed")
g.act("p1",dict(verb="close",target="hall_foyer"))
save(g,"shut")
g.act("p1",dict(verb="open",target="hall_kitchen"))
save(g,"corridor")

# Current live projection for a group larger than the four local hot seats.
from server.game import Game as Board
board=Board(load_module(DEFAULT,"foyer"))
for n in range(10):
    board.add_player(role=n%4)
save(board,"large_party")
