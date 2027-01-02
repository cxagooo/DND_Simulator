extends RefCounted
## Ordinary shortcuts share one template, whether edited or sent with Ctrl.
const T=preload("res://ui/theme.gd")

static func name_at(view,id):
    var items=view.here+view.bag+view.get("floorplan",{}).get("others",[])
    for item in items:
        if item.id==id:
            var name=(item.room_name+"的" if item.has("room_name") else "")+item.name
            if item.has("at") and items.any(func(other):return other.id!=id and other.name==item.name):
                name+="（第 %d 列第 %d 行）"%[item.at[0]+1,item.at[1]+1]
            return name
    for member in view.get("party",[]):
        if member.id==id:
            return member.name
    return ""

static func words(view,cmd):
    var me=view.me
    var actor=me.name
    var k=cmd.verb
    var id=cmd.get("target","")
    var what=name_at(view,id) if id else ""
    if id and not what:
        return ""
    var who=name_at(view,cmd.to) if cmd.has("to") else ""
    var here=""
    if cmd.has("at"):
        here="第 %d 列第 %d 行"%[cmd.at[0]+1,cmd.at[1]+1]
        if cmd.get("room",view.room.id)!=view.room.id:
            var known=view.get("floorplan",{}).get("rooms",[]).filter(func(r): return r.id==cmd.room)
            if not known:
                return ""
            here=known[0].name+"的"+here
    var entry=me.get("quickbar",{}).get("entries",{}).get(k,{})
    if entry.has("words"):
        var value=here if entry.mode=="point" else what
        if entry.mode!="direct" and not value:
            return ""
        return actor+entry.words.replace("{target}",value)
    match k:
        "attack":
            var weapon=name_at(view,me.equip) if me.equip else me.weapon
            weapon=weapon.replace(" · 双手","")
            return "%s用%s近战攻击%s。"%[actor,weapon,what]
        "shoot":
            return "%s用%s射击%s。"%[actor,me.abilities.shoot[0],what]
        "bolt","flame","spark","missile","heal":
            return "%s对%s施放%s。"%[actor,what,T.ACTION[k]]
        "aid": return actor+"尝试急救"+what+"。"
        "move": return actor+"走到"+here+"。"
        "cloud": return actor+"以"+here+"为中心施放云雾术。"
        "pin": return actor+"向队友指出"+here+"的位置。"
        "roll": return actor+"投掷 1d20。"
        "report": return actor+("的两颗实体骰点数为 " if view.ticket.get("report_count",0)==2 else "的实体骰点数为 ")
        "answer":
            if not view.ticket or not view.ticket.choices.has(cmd.choice):
                return ""
            var choice=view.ticket.choices[cmd.choice]
            if cmd.choice=="roll":
                var name={"initiative":"先攻","death":"死亡豁免","drain":"体质豁免","concentration":"专注豁免"}.get(view.ticket.kind,view.ticket.label)
                return actor+"为"+name+"投骰。"
            return actor+"选择"+choice+"。"
        "vote": return actor+("同意" if cmd.yes else "不同意")+"休息。"
        "rest": return actor+"提议全队"+("短休" if cmd.kind=="short" else "长休")+"。"
        "custom":
            for item in view.here+view.bag+view.get("floorplan",{}).get("others",[]):
                if item.id==id and item.extra.has(cmd.key):
                    return actor+"尝试"+item.extra[cmd.key]+"（"+what+"）。"
            return ""
        "light": return actor+("熄灭光亮术。" if me.effects.has("light") else "施放光亮术。")
        "shield": return actor+("卸下盾牌。" if me.get("shield",false) else "举起盾牌。")
        "equip": return actor+"从行囊里拿出"+what+"，拿在手中。"
        "unequip": return actor+"把"+name_at(view,me.equip)+"收回行囊。"
        "give": return actor+"把"+what+"交给"+who+"。"
        "use":
            for item in view.bag:
                if item.id==id and item.has("armor_ac"):
                    return actor+("脱下" if item.get("worn",false) else "穿上")+what+"。"
            if who:
                return actor+"给"+who+"使用"+what+"。"
        "douse": return actor+"向"+what+"泼水灭火。"
        "gaze": return actor+"站在原地观察"+what+"。"
        "inspect": return actor+"走近并仔细查看"+what+"。"
        "enter": return actor+"穿过"+what+"。"
        "end": return actor+"结束回合。"
        "second": return actor+"使用回气。"
        "wait": return actor+"等待苏醒。"
    return actor+T.ACTION.get(k,k)+what+"。"
