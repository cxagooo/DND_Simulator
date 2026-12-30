"""Vocabulary shared by the table, CLI and Codex adapter."""

# GDScript factories use these asset ids. Remaining module content is data.
MODELS = """mirror portrait window bed desk chair chest cabinet candle door arch fireplace
stairs cask crate bell rope book bottle apple sword key lantern rug table tomb crib tree
house well fence pillar rock shrub statue barrel brazier banner boat
shade guard armor helm wolf scout mage knight villager relic coin scroll pack shield hammer broom violin piano basin doll harp cobweb spoon crossbow rack bones ghoul tendril ooze assembly""".split()
PEOPLE=["knight","scout","mage","guard"]
ROLES=[
    dict(name="岚舟",shield=True,cantrips=["light"],areas=["cloud"],role="风暴牧师",model="knight",hp=10,ac=18,speed=30,init=1,hit=4,damage="1d8+2",dc=13,con=2,
         talents={"察觉":5,"运动":4,"游说":2,"调查":-1,"洞悉":5,"体操":1},spells=["flame","bolt","heal"],slots=2,wrath=3,weapon="战锤",versatile="1d10+2",hd=8),
    dict(name="琥珀",role="荒原游侠",model="scout",hp=12,ac=15,speed=35,init=3,hit=5,damage="1d6+3",dc=12,con=2,
         talents={"察觉":4,"运动":3,"隐匿":5,"调查":2},spells=["shoot"],slots=0,wrath=0,weapon="短剑",hd=10),
    dict(name="霜翎",cantrips=["light"],role="星象法师",model="mage",hp=8,ac=13,speed=30,init=2,hit=3,damage="1d6+1",dc=13,con=2,
         talents={"察觉":2,"奥秘":5,"游说":1,"调查":5},spells=["spark","missile"],slots=2,wrath=0,weapon="法杖",hd=6),
    dict(name="铜砧",shield=True,role="盾卫",model="guard",hp=13,ac=18,speed=25,init=0,hit=5,damage="1d8+3",dc=11,con=3,
         talents={"察觉":3,"运动":5,"威吓":3,"调查":1},spells=["second"],slots=0,wrath=0,weapon="长剑",hd=10)
]
ABILITIES={
    "attack":("近战",5,"动作","攻击检定，使用装备的近战武器"),
    "flame":("圣火术",60,"动作","敏捷豁免，失败受 1d8 光耀伤害"),
    "bolt":("曳光弹",120,"动作 · 一环","远程法术攻击，4d6 光耀，赋予下一击优势"),
    "heal":("治愈真言",60,"附赠 · 一环","自己或一位队友恢复 1d4+3 生命"),
    "shoot":("长弓",120,"动作","远程攻击，消耗一支箭，1d8+3 穿刺"),
    "spark":("火焰箭",120,"动作","远程法术攻击，1d10 火焰"),
    "missile":("魔法飞弹",120,"动作 · 一环","三枚飞弹集中一人，造成 3d4+3 力场伤害"),
    "second":("回气",0,"附赠","恢复 1d10+1 生命，短休补充"),
    "dodge":("闪避",0,"动作","下回合前，能看见的攻击者具有劣势"),
    "dash":("疾走",0,"动作","本回合额外获得等于速度的移动力"),
    "disengage":("撤离",0,"动作","本回合离开近战范围不会引发借机攻击"),
    "stand":("起身",0,"半速","由倒地恢复站立"),
    "aid":("急救",5,"动作","医药检定 DC 10，尝试稳定倒地同伴"),
}
VERBS={
    "consult":"intent:{verb,...}, label?:string","move":"at:[x,z]", "approach":"target","look":"target","inspect":"target","gaze":"target (observe without approaching, 30 ft)",
    "open":"target","close":"target","enter":"target","take":"target",
    "drop":"target","give":"target, to:player","use":"target, to?:target",
    "equip":"target","unequip":"","ignite":"target, confirm:true","douse":"target",
    "roll":"expr, mode?:-1/0/1, private?:bool","answer":"ticket, choice, reported?:[d20,...] only when the ticket allows this",
    "chat":"channel:dm/team/say, text, target?:id","pin":"at:[x,z]",
    "end":"","rest":"kind:short/long","vote":"yes:bool, ticket","cancel":"ticket",
    "light":"","shield":"","wait":"", "custom":"target, key","cloud":"at:[x,z], confirm:true","dismiss":""
}
for k,v in ABILITIES.items():
    VERBS[k]="target, confirm:true" if v[1] else ""
OPS={
    "design":"key, tracks:[{parts, period?:seconds, phase?:0..1, poses?:[{at?,rotate?,scale?}]}] register a reusable visual",
    "visual":"id:entity, key:layer, design:key or null to remove",
    "fit":"id:item/prop, to:player, ac:base without shield, seconds:time cost, design?:costume key. Convert nearby object into wearable armor and don it",
    "toggle_armor":"id:item, to:player, seconds:time cost. Put on or remove owned armor",
    "page":"id:gm|player, key:section title, text (empty deletes this section). Private DM notes or player sheet",
    "journal":"text, to:player|room. Append a DM correction or narrative to the named audience",
    "dice_policy":"physical:bool (allow players to report faces on their own d20 tickets)",
    "extinguish":"id, residual:0/1 (stop or reduce an active fire at current game time)",
    "zone":"id,room,at,kind:fog/light/mark,radius:feet,duration?:seconds,name?,color?,focus?:player",
    "unzone":"id",
    "spawn":"entity:{id,name,model,room,at,...}", "remove":"id", "edit":"id, set:{...}",
    "room":"area:{id,name,size,theme,floor?,map_level?,origin?:[x,z],...}", "set_room":"id, set:{...}",
    "link":"id,other (two existing doors)", "relocate":"id, room, at",
    "give":"id, to:player","attach":"id, to:entity, socket", "detach":"id, room, at",
    "stat":"id, set:{hp,...}", "reveal":"id, to:player", "memory":"id, text",
    "note":"text, to:player|team|room-id|gm", "check":"to:player, label, expr, dc, mode?, success?, failure?, pass_ops?, fail_ops?",
    "roll":"expr, to:player|team|room-id|gm, mode?, label?", "clock":"seconds",
    "fight":"room","peace":"room","effect":"id, key, value", "offer":"to:player, label, ops, cost?:action/bonus/interact/free",
    "flag":"key, value","patch_scene":"room, decor:[...]", "route":"id, at",
    "play":"actor, command:{verb,...}",
    "suggest":"to:player, command:{verb,...} (only the player can approve this action)",
    "ping":"room, at, text?, to?", "camera":"to:player, at?, zoom?, yaw?, pitch?, grid?",
    "spend":"id:player, cost:action|bonus|interact|react|free (in combat)",
    "damage":"id:foe|player|prop, expr OR amount OR roll_key (DM roll from this declaration), type? before resistance", "grant":"to:player, entity:item",
    "recall":"id, to:player", "tactic":"id:foe, strategy:threat/finish/hold, focus?:player",
    "perceive":"id:object, text, range?, sight?, hearing?, remember?:bool", "status":"id:player, set:{...}",
    "weather":"room, fog?, light?, tint?, energy?", "annotate":"id, label, text, to:player",
    "bind":"id, key, command:{label,ops,scope?:scene/carried/held/either,...}", "unbind":"id, key"
}
# Legacy commands are only for reconstructing older host-side game events.
RULES={k:v for k,v in VERBS.items() if k not in ("consult","chat")}

def catalog():
    from .scenery import PARTS
    from .intents import ACTIONS
    return dict(protocol=1,parts=PARTS,models=MODELS,verbs={**RULES,"move":RULES["move"]+", room?:id from floorplan.rooms"},abilities=ABILITIES,operations=OPS,suggest=ACTIONS,
                geometry="5 ft grid, [x,z] from NW; +x east, +z south. at is room-local, top-left cell. Add floorplan.rooms[].origin for map space. Use only visible open links.",
                roles=[r["role"] for r in ROLES])
