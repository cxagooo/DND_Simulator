extends Control
const T=preload("res://ui/theme.gd")
const Icon=preload("res://ui/glyph.gd")
const R=preload("res://world/figures.gd")
var host
var bar
var party
var party_scroll
var party_seat=""
var turn
var badges
var header
var tools
var compass
var north
var hand
var intent
var ticket
var shortcuts=[]
var expanded=false
var right=0.
var icons={}
var compact=false

func setup(h):
    host=h
    mouse_filter=Control.MOUSE_FILTER_IGNORE
    header=T.group(self)
    party=T.group(self)
    turn=T.group(self)
    bar=T.group(self)
    badges=T.group(self)
    tools=T.group(self)
    intent=T.group(self)
    ticket=T.group(self)
    hand=T.group(self)

func redraw():
    if not host.state:
        return
    right=host.edge()
    compact=right<1150
    draw_header()
    draw_party()
    draw_camera()
    draw_bar()
    draw_turn()
    draw_ticket()
    draw_intent()

func draw_header():
    T.clear(header)
    var v=host.state
    var title_width=clampf((v.room.name.length()+v.room.floor.length())*18+128,271.,372.)
    var block=T.panel(header,18,17,title_width,87,"101b20ec","65533d",8,8)
    block.mouse_filter=Control.MOUSE_FILTER_IGNORE
    Icon.add(block,"crest",15,16,51,T.GOLD)
    T.label(block,v.title,83,7,title_width-93,40,25,T.STRAW,true)
    var code=T.label(block,v.room.floor+"   /   "+v.room.name,83,45,title_width-89,30,16,T.LIGHT,true)
    T.rect(block,70,18,1,50,T.EDGE)
    var time=T.panel(header,title_width+31,24,127,35,"0b1419cf","73604678",17)
    time.mouse_filter=Control.MOUSE_FILTER_IGNORE
    Icon.add(time,"time",12,8,18,T.GOLD)
    T.label(time,v.time,40,1,81,32,15,T.STRAW)
    var light=v.me.get("bright",v.room.get("light","dim")=="bright" or v.me.effects.has("light"))
    Icon.add(header,"sun" if light else "moon",title_width+43,72,17,T.TEAL if light else T.BRONZE)
    var note="雾中" if v.me.get("obscured",false) else ("明亮" if light else "微光")
    T.label(header,note,title_width+71,62,80,35,14,T.BLUE if note=="雾中" else T.MUTED)
    if v.me.get("focus",""):
        T.label(header,"专注    ·    "+v.me.focus,title_width+39,92,184,28,14,T.BLUE)

func draw_party():
    var v=host.state
    var previous=party_scroll.scroll_vertical if is_instance_valid(party_scroll) and party_seat==v.me.id else 0
    T.clear(party)
    party_scroll=null
    party_seat=v.me.id
    var list=party
    var y0=124
    if v.party.size()>4:
        party_scroll=T.scroll(party,10,124,251,325)
        list=T.group(party_scroll)
        list.custom_minimum_size=Vector2(231,v.party.size()*81)
        party_scroll.set_deferred("scroll_vertical",previous)
        y0=0
    for i in range(v.party.size()):
        var p=v.party[i]
        var me=p.id==v.me.id
        var y=y0+i*81
        var active=p.id==v.active
        var width=219 if me else 195
        var card=T.panel(list,19 if y0 else 9,y,width,72,"112025f7" if me else "101a1eeb",T.GOLD if active else ("41635d" if me else T.EDGE),7,5)
        var btn=T.button(card,"",0,0,width,72,host.party_click.bind(p.id),"bare",15,"人物卡" if me else ("选中队友" if p.near else "队友在"+p.location))
        Icon.portrait(card,p.face,5,6,60,me,p.get("portrait",""))
        T.label(card,p.name+("  ·  你" if me and p.name.length()<4 else ""),74,5,width-86,27,16,T.WHITE if me else T.LIGHT)
        if me:
            Icon.add(card,"shield",161,10,17,T.GOLD)
            T.label(card,str(int(v.me.ac)),181,6,32,26,15,T.GOLD)
        var life=clampf(p.hp/maxf(1.,p.maximum),0.,1.)
        var c=T.TEAL if life>.49 else (T.GOLD if life>.24 else T.RED)
        T.rect(card,74,37,width-89,5,"37413f")
        T.rect(card,74,37,(width-89)*life,5,c)
        var text=p.role if p.near else p.location
        if p.dead:
            text="已阵亡"
        elif p.stable:
            text="稳定"
        T.label(card,text,74,44,width-128,25,13,T.MUTED)
        T.label(card,"%d / %d"%[p.hp,p.maximum],width-81,44,68,25,13,T.LIGHT,false,HORIZONTAL_ALIGNMENT_RIGHT)
    if host.visitor or host.tokens.size()>1:
        T.button(party,"切换角色   ·   F2" if host.visitor else "轮换席位   ·   F2",20,128+81*mini(v.party.size(),4),179,33,host.switch_dialog,"ghost",14)
    elif v.party.size()==1:
        var b=T.button(party,"     同伴入桌",20,207,131,34,host.people_dialog,"ghost",14)
        Icon.add(b,"party",14,7,19,T.GOLD)

func draw_camera():
    T.clear(tools)
    var x=right-86
    compass=Icon.add(tools,"rose",x,29,66,T.GOLD,.61)
    compass.highlighted=true
    north=T.centre(tools,"北",x,23,24,21,12,T.STRAW,true)
    var actions=[["home","复位镜头   H",host.home],["grid","五尺网格   G",host.toggle_grid],["map","平面图   M",host.show_map],["pin","标记位置   P",host.toggle_pin]]
    for i in actions.size():
        var row=actions[i]
        var on=(row[0]=="grid" and host.table.grid) or (row[0]=="pin" and host.pinning)
        Icon.tool(tools,row[0],x-53-i*48,29,41,row[2],row[1],"tab" if on else "ghost",T.TEAL if on else T.GOLD)
    T.button(tools,"操作指南   ?",x-153,79,137,28,host.show_help,"bare",13)
    update_compass()

func update_compass():
    if is_instance_valid(compass):
        var a=host.table.yaw+"NWSE".find(host.table.house.land.get("up","N"))*PI/2
        if absf(compass.angle-a)>.0009:
            compass.angle=a
            compass.queue_redraw()
        north.position=compass.position+Vector2(21,22)+Vector2(sin(a),-cos(a))*38

func draw_bar():
    T.clear(bar)
    T.clear(hand)
    var v=host.state
    var p=v.me
    icons={}
    var quick=p.get("quickbar",{})
    if quick:
        shortcuts=quick[host.quick_page].duplicate()
    else:
        shortcuts=["attack"]+Array(p.spells).filter(func(key): return key in T.ACTION)
        if "light" in p.get("cantrips",[]):
            shortcuts.append("light")
        if p.prone:
            shortcuts.append("stand")
    shortcuts.append("more")
    var keys=shortcuts+["bag","equipment","rest","roll"]
    if v.round:
        keys.append("end")
    var gap=7
    var width=clampf((right-(230 if p.equip else 95))/float(keys.size()),62.,83.)
    var total=width*keys.size()+43
    var x=(right-total-(150 if p.equip else 0))*.5
    var y=host.size.y-119
    var panel=T.panel(bar,x,y,total,101,"101a1efe","927449",10,10)
    T.rect(panel,10,5,total-20,1,"69553a")
    var stats=T.panel(bar,x+31,y-36,total-62,39,"111d22f5","655639",6)
    var stats_x=18
    if quick:
        for key in ["explore","combat"]:
            var b=T.button(stats,"探索" if key=="explore" else "战斗",stats_x-11,4,69,30,host.set_page.bind(key),
                "teal" if host.quick_page==key else "bare",15,"切换快捷栏   X")
            icons[key]=b
            stats_x+=73
    var turns=not not v.round
    for stat in resources(p,turns):
        if stats_x+stat[3]>total-63:
            break
        var val=stat[0]
        if stat[1]:
            Icon.add(stats,stat[1],stats_x,11,16,stat[2])
        else:
            T.rect(stats,stats_x+5,16,6,6,stat[2])
        T.label(stats,val,stats_x+23,0,stat[3]-20,38,14,stat[2])
        stats_x+=stat[3]
    var statsw=total-62
    var right_text="回合中" if turns else "自由探索"
    if v.ended:
        right_text="冒险落幕"
    elif p.dead:
        right_text="阵亡"
    if stats_x<statsw-85:
        T.label(stats,right_text,statsw-109,0,93,37,14,T.QUIET,true,HORIZONTAL_ALIGNMENT_RIGHT)
    var base=16.
    for i in keys.size():
        var k=keys[i]
        var spell=k in p.abilities
        var idx=str(i+1) if i<shortcuts.size() else {"bag":"B","equipment":"I","rest":"R","roll":"D","end":"空格"}.get(k,"")
        var entry=host.quick_entry(k)
        var tip=T.ACTION.get(k,"")
        if entry:
            tip=entry.label+" · "+entry.hint
        elif spell:
            var info=p.abilities[k]
            tip=info[2]+("  ·  %d 尺"%info[1] if info[1] else "")+"\n"+info[3]
        if k=="bag":
            base+=10
        var pale=T.LIGHT
        var gold=k in ["roll","end"]
        var active=host.target_mode==k or (k=="light" and p.effects.has("light"))
        var color={"attack":"edc78a","flame":"ffcb79","spark":"ec8c63","bolt":"92cded","heal":"7bdebd","light":"ffe29d","shoot":"b2e19f","missile":"c2acf5","roll":T.DARK,"end":T.DARK}.get(k,T.GOLD)
        if entry.get("group")=="技能":
            color=T.TEAL
        elif entry.get("group")=="法术" and k.begins_with("q-"):
            color={"q-冷冻射线":T.BLUE,"q-疗伤术":T.TEAL,"q-祝福术":T.GOLD}.get(k,"c2adfa")
        var b=T.button(panel,"",base,12,width-gap,78,host.action.bind(k),"gold" if gold else ("tab" if active else "flat"),14,tip)
        icons[k]=b
        var label=entry.get("label","更多" if k=="more" else T.ACTION.get(k,k))
        if not entry and k=="shoot":
            label=p.abilities[k][0]
        Icon.add(b,entry.get("icon",T.ICONS.get(k,"star")),(b.size.x-29)*.5,15,29,color,1.37)
        T.label(b,idx,5,1,26,17,10,"736247" if gold else T.QUIET)
        if entry.has("badge"):
            T.label(b,entry.badge,b.size.x-32,0,28,17,11,T.TEAL,false,HORIZONTAL_ALIGNMENT_RIGHT)
        var sz=clampi(int((b.size.x-3)/maxi(1,label.length())),11,15)
        T.centre(b,label,1,45,b.size.x-2,29,sz,T.DARK if gold else pale)
        base+=width
    if p.equip:
        var e=host.entity(p.equip)
        var name=e.get("name","物件")
        var tag=T.panel(hand,x+total+13,y+7,140,83,"101d21f9","766145")
        T.label(tag,"右手  ·  "+name,9,4,122,29,13,T.STRAW)
        T.button(tag,"收好",8,40,59,32,host.action.bind("unequip",p.equip),"flat",13)
        T.button(tag,"放下",72,40,59,32,host.action.bind("drop",p.equip),"flat",13)

func resources(p,combat):
    var out=[]
    if combat:
        if p.turn.has("move"):
            out.append(["%d 尺"%int(p.turn.move),"boot",T.LIGHT,82])
        else:
            out.append(["速度 %d 尺"%p.speed,"boot",T.LIGHT,124])
        for row in [["action","动作"],["bonus","附赠"],["react","反应"],["interact","交互"]]:
            if not p.turn.has(row[0]):
                continue
            var ok=p.turn[row[0]]
            out.append([row[1],"",T.TEAL if ok else "6a7772",67])
    else:
        out.append(["速度  %d 尺"%p.speed,"boot",T.LIGHT,108])
    if p.slot_max:
        var label="一环" if p.has("attributes") else "法术位"
        out.append(["%s  %d/%d"%[label,p.slots,p.slot_max],"star",T.BLUE,114 if p.has("attributes") else 133])
    for key in ["二环法术位","术法点"]:
        if key in p.get("resources",{}) and not combat:
            out.append(["%s %d"%[key.trim_suffix("法术位"),p.resources[key]],"",T.BLUE,88])
    if p.wrath_max:
        out.append(["风暴之怒  %d/%d"%[p.wrath,p.wrath_max],"bolt",T.GOLD,158])
    if "shoot" in p.spells and p.get("ammo_label","箭矢"):
        out.append(["%s  %d"%[p.get("ammo_label","箭矢"),p.arrows],"bow",T.GOLD,98])
    if not combat:
        out.append(["生命骰  %dd%d"%[p.hd_left,p.hd],"dice",T.MUTED,148])
    return out

func draw_turn():
    T.clear(turn)
    var v=host.state
    if not v.round and not v.order and not v.ended:
        return
    var w=minf(right-809.,448.)
    var p=T.panel(turn,(right-w)*.5+49,18,w,77,"121d23fa","917146",7,7)
    var me=v.active==v.me.id
    if v.ended:
        T.centre(p,"冒险落幕  ·  第 %d 日"%int(v.clock/86400.+1),0,3,w,39,20,T.GOLD,true)
        T.centre(p,"本团记录已保存，可以在团志中复盘",0,39,w,29,14,T.MUTED)
        return
    var actor=""
    for entry in v.order:
        if entry.active:
            actor=entry.name
    var caption="回合顺序" if not actor else ("你的回合" if me else actor+"的回合")
    T.centre(p,"第 %d 轮    ·    "%v.round+caption,8,1,w-16,35,18,T.TEAL if me else T.GOLD,true)
    var count=mini(5,v.order.size())
    var width=minf(136.,(w-26.)/maxi(1,count))
    if not count:
        T.centre(p,"等待主持更新",0,36,w,33,14,T.MUTED)
    var start=0
    for i in v.order.size():
        if v.order[i].active and i>=count:
            start=i-count+1
    for i in count:
        var a=v.order[start+i]
        var name=a.name if a.value==null else str(int(a.value))+"  "+a.name
        T.button(p,name,(w-width*count)/2+i*width,37,width-3,32,host.choose_target.bind(a.id),"tab" if a.active else "bare",14,name)

func draw_ticket():
    T.clear(ticket)
    var v=host.state
    var d=v.ticket
    var vote=not d and v.vote and v.me.id in v.vote.voters
    if (not d and not vote) or d.get("kind","")=="review":
        return
    var opts={"yes":"同意","no":"拒绝"} if vote else d.choices.duplicate()
    var instant_check=d.get("kind","")=="check" and d.get("roll_now",false)
    if instant_check:
        opts["roll"]="确认投骰"
    if d.get("report_count",0):
        opts["report"]="报实体骰"
    var prompt=("是否同意全队"+("短休一小时？" if v.vote.kind=="short" else "长休八小时？")) if vote else d.label
    if vote and v.me.id in v.vote.yes:
        prompt="等待同伴确认休息    ·    %d / %d 已同意"%[v.vote.yes.size(),v.vote.voters.size()]
        opts={"no":"撤回同意"}
    if not vote and d.kind=="check":
        prompt+="  ·  %s%s"%[d.expr," 优势" if d.mode==1 else (" 劣势" if d.mode==-1 else "")]
        if d.has("dc"):
            prompt+="  对 DC %d"%d.dc
    var width=minf(564.,right-479.)
    var bg=T.panel(ticket,(right-width)*.5+43,0,width,116,"132125fe",T.GOLD,7,11)
    var icon="dice" if "roll" in opts else "star"
    Icon.add(bg,icon,18,16,31,T.GOLD)
    var label=T.flow(bg,prompt,61,17,width-86,17,T.WHITE,3)
    var h=maxf(58,label.size.y+27)
    bg.size.y=h+58
    bg.position.y=host.size.y-171-bg.size.y
    var w=minf(153.,(width-32)/opts.size())
    var i=0
    for choice in opts:
        var act=host.action.bind("report") if choice=="report" else host.respond.bind(choice,vote)
        var tip=""
        if instant_check and choice=="roll":
            act=host.confirm_check.bind(d.id)
            tip="立即投骰，直接把检定结果交给 DM"
        T.button(bg,opts[choice],(width-w*opts.size())*.5+w*i,h,w-6,41,act,"flat" if choice in ["cancel","pass","no","report"] else "gold",16,tip)
        i+=1

func draw_intent():
    T.clear(intent)
    if host.target_mode or host.pinning:
        var label=host.state.me.abilities.shoot[0] if host.target_mode=="shoot" else T.ACTION.get(host.target_mode,"")
        label=host.quick_entry(host.target_mode).get("label",label)
        var text=("选择目标   ·   "+label) if host.target_mode else "选择要指出的位置"
        if host.quick_entry(host.target_mode).get("bag"):
            text=label+"   ·   选目标或打开行囊"
        if host.needs_point():
            text="选择地图位置   ·   "+label
        if host.target_mode=="cloud":
            text="选择雾的中心   ·   半径 20 尺"
        var p=T.panel(intent,(right-358)*.5,110,358,45,"172823ee","447b6b",6)
        T.centre(p,text,9,0,287,43,16,T.TEAL)
        Icon.tool(p,"close",312,4,36,host.cancel_intent,"取消   Esc","bare")
