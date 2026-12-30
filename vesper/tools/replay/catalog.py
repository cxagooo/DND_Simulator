from server.catalog import ABILITIES,MODELS

NEAR_ACTIONS={"approach","inspect","open","close","take","use","enter","custom","douse"}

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
