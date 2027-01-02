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

# These are optional DM shortcuts. No verb is an invitation to run a module script.
VERBS={
    "move":"at, room? or map_at, level?", "approach":"target (suggested path to a neighbouring cell)",
    "open":"target (change leaf only)", "close":"target", "enter":"target, at? (paired threshold)",
    "take":"target", "drop":"target, at?", "give":"target, to, count? (from actor's bag)", "equip":"target", "unequip":"",
    "roll":"expr, mode?, to? (default actor)", "answer":"ticket?, choice, reported?:[d20,...]",
    "cancel":"ticket?", "pin":"at", "stand":"", "end":"clear active marker only",
    "attack":"target, expr?, mode? (attack roll only)", "shoot":"target, expr?, mode? (attack roll only)",
    "flame":"target, expr?, mode? (Dex save roll only)", "inspect":"target (read DM notes, no reveal)",
    "look":"target", "gaze":"target", "custom":"target, key (return authored suggestion only)",
    "use":"target (toggle owned fitted armor)", "shield":"toggle shield marker", "light":"toggle light marker",
    "ignite":"target (set flame marker)", "douse":"target (remove flame marker)",
}
# These fields participate in references or private projections. They have
# dedicated operations so swapping two pawns can never swap the actual seats.
STRUCTURAL={"id","room","at","inside","owner","removed","parent","socket","pair","display",
            "visited","crossings","known","observed","tried","gear_slots","known_sources","source_profile","shield_marker"}


ANIMATIONS=("attack","slash","miss","shoot","flame","bolt","spark","missile","water","heal")
OPS={
    "formation":"key, ids:[explicit free-standing piece ids]. Reposition only those pieces at meta.formations[key] marks, preserving state",
    "edit":"id, set:{...} any piece incl. PC. Structural fields use relocate/give/store/attach/link/remove",
    "loadout":"id:player, slots?:{head/neck/body/back/hands/waist/feet/charm/ring1/ring2/main/off:item_id or null to clear}, sources?:{ac/hit/init/dc/spell_attack/属性名/技能名/力量豁免:{known label or @item_id:signed number}}. Patch changed slots only. Set actual totals separately via stat in same batch",
    "stat":"id, set:{hp,slots,dead,prone,turn,...} same as edit. No inferred changes",
    "resource":"id, key (free text), value:number|string|null OR delta:number. Custom counters on card",
    "effect":"id, key, value (null removes). Conditions are labels",
    "clock":"seconds (signed delta) OR set (seconds). No timers fired",
    "flag":"key, value", "ended":"value:bool (display only)",
    "relocate":"id, room?, at:[x,z] OR level?, map_at:[x,z]. No path check, stacking allowed",
    "route":"id, at?, room?, map_at?, path?:local cells OR map_path?:global cells for animation, animate?:also show to seats displaying entire line",
    "give":"id, to:player|npc|foe, count?:positive quantity from owner (default $actor). Partial stacks split automatically. Omit count for a whole object without an ownership check", "store":"id, to:container or other piece",
    "grant":"to:owner, entity:{id,name,model,...}", "attach":"id, to:piece, socket", "detach":"id, room, at",
    "spawn":"entity:{id,name,model?,room,at,...}", "remove":"id", "restore":"id, room?, at?",
    "room":"area:{id,name,size,theme?,floor?,map_level?,origin?:[x,z],...}", "set_room":"id, set:{...}",
    "link":"id, other (two doors)", "unlink":"id", "patch_scene":"room, decor:[...]",
    "weather":"room, fog?, light?, tint?, energy?", "extinguish":"id, residual?:0/1",
    "fx":"actor, target, fx:"+"|".join(ANIMATIONS)+", to?:seats (visual only, requires displayed pieces)",
    "zone":"id,room,at,kind:fog/light/mark,radius:feet,duration?:seconds,name?,color?,focus?:player,to?:seats|gm",
    "unzone":"id", "design":"key, tracks:[{parts, period?, phase?, poses?:[{at?,rotate?,scale?}]}]",
    "visual":"id, key:layer, design:key or null", "fit":"id, to:player, ac, seconds?, design? (explicit armor change)",
    "toggle_armor":"id, to:player, seconds?", "bind":"id, key, command:{label,...} (draft only)", "unbind":"id, key",
    "track":"order?:[id,...], active?:id|null, round?:int, init?:{id:value}, to?:seats. Empty order clears",
    "fight":"alias of track, optionally room; no initiative rolls or enemy actions", "peace":"clear tracker, room?",
    "spend":"id, cost (turn field), amount? (movement)", "damage":"id, amount OR roll_key OR expr, by?, to? (net amount, no follow-up)",
    "heal":"id, amount OR roll_key OR expr, to? (no inferred conditions)",
    "roll":"expr, mode?, label?, to? (gm by default), key? stable per request",
    "hit":"expr, ac, mode?, label?, to? (comparison only)",
    "check":"to:player, label, expr, mode?, dc?:private reference. Confirm records dice only",
    "offer":"to:player, label (prompt only)", "dismiss":"to:player, ticket? (clear prompt)", "clear_vote":"clear a legacy group rest prompt", "dice_policy":"physical:bool",
    "journal":"text, to:seat|[seats]|self|scene|team|room|gm (DM speech)",
    "share":"to:seats (deliver exact original player declaration on this request only)",
    "page":"id:gm|player, key:section title, text (empty deletes section)",
    "memory":"id, text (NPC notes only on explicit request)", "reveal":"id, to:player",
    "display":"id:room|piece|zone, to:seats, visible:true|false|null (inherit). Room controls floor projection",
    "annotate":"id, text, label?, to:player, variant?, focus?, close_parts? (personal detail)", "recall":"id, to:player",
    "ping":"room, at, text?, to?", "camera":"to:player, at?, zoom?, yaw?, pitch?, grid?",
    "status":"alias of edit", "note":"text, to? (default gm)", "play":"actor, command:{verb,...} (local DM shortcut)"
}

def catalog():
    from .scenery import PARTS
    return dict(protocol=2,parts=PARTS,models=MODELS,verbs=VERBS,abilities=ABILITIES,operations=OPS,
                geometry="5 ft grid [x,z] NW → east,south. at is local, map_at=origin+at. measure returns geometry only.",
                roles=[r["role"] for r in ROLES])
