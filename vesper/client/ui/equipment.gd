extends Control
## A local proposal, submitted as one ordinary declaration. Never modify host.state.
const T=preload("res://ui/theme.gd")
const Icon=preload("res://ui/glyph.gd")
const GLYPHS={"head":"helm","neck":"neck","body":"armor","back":"cloak","hands":"hand","waist":"belt",
    "feet":"boot","charm":"star","ring1":"ring","ring2":"ring","main":"sword","off":"shield"}
const MODELS={"sword":"sword","crossbow":"bow","hammer":"hammer","shield":"shield","armor":"armor",
    "helm":"helm","pack":"bag","book":"book","scroll":"book","lantern":"flame","bottle":"water","brazier":"flame"}
var host
var names={}
var items={}
var base={}
var draft={}
var slot="main"
var group="战斗"
var first_item=""
var item_list
var trait_list
var confirm_button

func setup(player,id):
    host=player
    mouse_filter=Control.MOUSE_FILTER_IGNORE
    names=host.state.me.slot_names
    first_item=id
    refresh()

func changes():
    return names.keys().filter(func(k): return draft.get(k)!=base.get(k))

func refresh():
    var current=host.state.me.loadout
    var fresh={}
    for item in host.state.bag+host.state.me.gear_options:
        fresh[item.id]=item
    var next=current.duplicate()
    for k in changes():
        var id=draft.get(k)
        var stale=current.get(k)!=base.get(k) or (id and current.find_key(id)!=base.find_key(id))
        for key in [id,base.get(k)]:
            if key and (not fresh.has(key) or fresh[key].name!=items[key].name):
                stale=true
        if stale:
            host.toast("穿戴或物品已变化，请重新选择。")
            next=current.duplicate()
            break
        if id:
            next[k]=id
        else:
            next.erase(k)
    base=current
    draft=next
    items=fresh
    if items.has(first_item):
        slot=items[first_item].get("equipped_slot",items[first_item].gear_slot)
        if not slot:
            slot="main"
    redraw()

func item_name(id):
    return items[id].name if items.has(id) else "空"

func glyph(item):
    return "ring" if item.gear_slot.begins_with("ring") else MODELS.get(item.model,"star")

func select_slot(key):
    first_item=""
    slot=key
    redraw(true)

func choose(id):
    first_item=""
    var old=draft.find_key(id)
    if old:
        draft.erase(old)
    if id:
        draft[slot]=id
    else:
        draft.erase(slot)
    redraw()

func reset():
    draft=base.duplicate()
    redraw(true)

func show_group(key):
    group=key
    redraw(false,true)

func describe(id):
    return item_name(id)+"〔"+id+"〕" if id else "空"

func confirm():
    if not changes() or host.state.me.gear_pending:
        return
    if host.net.sending or host.net.unconfirmed:
        host.toast("正在核对上一次提交。")
        return
    var lines=["【装备调整】"+host.state.me.name+"想一起调整以下装备，请审核。"]
    for k in changes():
        lines.append("%s（%s） %s → %s"%[names[k],k,describe(base.get(k)),describe(draft.get(k))])
    var text="\n".join(lines)
    if text.length()>1500:
        lines.resize(1)
        for k in changes():
            lines.append("%s %s → %s"%[names[k],base.get(k,"空"),draft.get(k,"空")])
        text="\n".join(lines)
    confirm_button.disabled=true
    host.dialogs.close()
    host.dock.submit(text)

func redraw(new_slot=false,new_group=false):
    var left=item_list.scroll_vertical if is_instance_valid(item_list) and not new_slot else 0
    var right=trait_list.scroll_vertical if is_instance_valid(trait_list) and not new_group else 0
    T.clear(self)
    var m=host.state.me
    T.rect(self,370,0,1,540,T.LINE)
    T.rect(self,716,0,1,540,T.LINE)
    wearer(m)
    picker()
    traits(m)
    item_list.set_deferred("scroll_vertical",left)
    trait_list.set_deferred("scroll_vertical",right)
    T.rect(self,0,552,size.x,1,T.EDGE)
    var summary=[]
    for k in changes():
        summary.append("%s　%s → %s"%[names[k],item_name(base.get(k)),item_name(draft.get(k))])
    var count=summary.size()
    if m.gear_pending:
        summary.push_front("上一批装备调整正在审核。")
    elif not count:
        summary=["选择部位和物件，确认后一起交给主持审核。"]
    var scroll=T.scroll(self,0,570,789,54)
    var label=T.flow(scroll,"　　 ".join(summary),0,0,766,16,T.TEAL if count else T.MUTED)
    label.custom_minimum_size=label.size
    T.button(self,"重置",804,568,90,46,reset,"bare",16).disabled=not count
    confirm_button=T.button(self,"确认修改"+(" · %d"%count if count else ""),906,568,165,46,confirm,"gold",17)
    confirm_button.disabled=not count or m.gear_pending

func wearer(m):
    Icon.portrait(self,m.face,127,3,102,true,m.get("portrait",""))
    for stat in [["生命","%d / %d"%[m.hp,m.maximum]],["护甲等级",str(int(m.ac))]]:
        var x=0 if stat[0]=="生命" else 232
        T.centre(self,stat[0],x,22,122,23,14,T.MUTED)
        T.centre(self,stat[1],x,45,122,34,22,T.STRAW,true)
    T.centre(self,m.name,0,105,356,35,23,T.WHITE,true)
    T.centre(self,"%d 级 · %s"%[m.level,m.role],0,140,356,24,14,T.MUTED)
    var i=0
    for k in names:
        var item=items.get(draft.get(k))
        var changed=draft.get(k)!=base.get(k)
        var color=T.TEAL if changed else (T.GOLD if item or slot==k else T.QUIET)
        var b=T.button(self,"",i%2*181,179+int(i/2)*61,174,55,select_slot.bind(k),"tab" if k==slot else "flat")
        b.add_theme_stylebox_override("normal",T.box("34352d" if slot==k else "142327",T.GOLD if slot==k else (T.TEAL if changed else T.EDGE),5,2 if slot==k else 1))
        Icon.add(b,glyph(item) if item else GLYPHS[k],11,15,25,color)
        T.label(b,names[k]+(" · 待改" if changed else ""),45,3,126,21,13,color)
        T.label(b,item.name if item else "未装备",45,23,124,28,15,T.AQUA if changed else (T.WHITE if item else T.QUIET))
        if item:
            b.tooltip_text=item.name+"\n"+item.get("detail",item.desc)
        i+=1

func priority(item):
    if item.id==first_item:
        return 0
    if item.id==draft.get(slot):
        return 1
    return 2 if item.id==base.get(slot) or item.gear_slot==slot or slot=="ring2" and item.gear_slot=="ring1" else 3

func picker():
    T.label(self,"选择"+names[slot],390,0,200,37,20,T.GOLD,true)
    T.button(self,"卸下",621,0,78,37,choose.bind(""),"bare",15).disabled=not draft.has(slot)
    T.label(self,"当前 · "+item_name(base.get(slot)),390,42,306,26,15,T.MUTED)
    item_list=T.scroll(self,390,83,312,456)
    var list=T.group(item_list)
    var y=0
    var other=false
    for rank in range(4):
        for item in items.values():
            if priority(item)!=rank or item.id=="@shield" and slot!="off":
                continue
            if rank==3 and not other:
                T.label(list,"其他随身物品",3,y,104,36,14,T.MUTED)
                T.rect(list,113,y+18,179,1,T.EDGE)
                other=true
                y+=40
            var selected=draft.get(slot)==item.id
            var prev=draft.find_key(item.id)
            var badge=""
            if selected:
                badge="已装备" if base.get(slot)==item.id else "已选"
            elif prev:
                badge="从"+names[prev]+"移入"
            elif base.get(slot)==item.id:
                badge="原装备"
            var desc=item.get("detail",item.desc)
            var b=T.button(list,"",0,y,296,57,choose.bind(item.id),"teal" if selected else "flat",16,item.name+" · "+item.id+"\n"+desc)
            Icon.add(b,glyph(item),12,15,24,T.GOLD)
            var count=" ×%d"%item.count if item.get("count",1)>1 else ""
            T.label(b,item.name+count,49,10,236 if not badge else 150,31,16,T.WHITE)
            T.label(b,badge,186,10,100,31,13,T.TEAL,false,HORIZONTAL_ALIGNMENT_RIGHT)
            if desc:
                var info=T.flow(b,desc.left(75),49,43,233,14,T.MUTED,3)
                b.size.y=info.size.y+54
            y+=b.size.y+7
    if not y:
        T.label(list,"行囊空空。",3,0,275,35,16,T.MUTED)
    list.custom_minimum_size=Vector2(297,maxi(y,36))

func traits(m):
    T.label(self,"属性加值",736,0,170,37,20,T.GOLD,true)
    T.label(self,"当前生效",953,0,115,37,14,T.TEAL,false,HORIZONTAL_ALIGNMENT_RIGHT)
    var tabs=[]
    for row in m.bonuses:
        if row.group not in tabs:
            tabs.append(row.group)
    for i in tabs.size():
        var k=tabs[i]
        var w=336./tabs.size()
        T.button(self,k,736+i*w,46,w-5,37,show_group.bind(k),"teal" if group==k else "bare",15)
    trait_list=T.scroll(self,736,95,336,408)
    var list=T.group(trait_list)
    var y=0
    for row in m.bonuses:
        if row.group!=group:
            continue
        T.label(list,row.label,0,y,183,30,16,T.LIGHT)
        T.label(list,row.value,176,y,138,30,18,T.WHITE,true,HORIZONTAL_ALIGNMENT_RIGHT)
        y+=32
        var parts=[]
        for key in row.parts:
            parts.append("%s %+d"%[key,row.parts[key]])
        if parts:
            var info=T.flow(list,"    ".join(parts),1,y,313,14,T.AQUA,4)
            y+=info.size.y+3
        y+=7
        T.rect(list,1,y,314,1,T.LINE)
        y+=10
    list.custom_minimum_size=Vector2(315,y)
    var note="调整值为（属性值 − 10）÷ 2，向下取整" if group=="属性" else "仅列出角色已知的来源"
    T.label(self,note,736,513,326,26,14,T.MUTED)
