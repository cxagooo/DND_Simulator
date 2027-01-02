extends Control
## Build one private declaration. The DM alone can change the two inventories.
const T=preload("res://ui/theme.gd")
const Icon=preload("res://ui/glyph.gd")
const Gear=preload("res://ui/equipment.gd")
var host
var first=""
var items={}
var people={}
var quantities={}
var target=""
var rows={}
var buttons={}
var item_list
var person_list
var count_label
var summary
var reset_button
var confirm_button
var message=""

func amount(e):
    return maxi(0,int(e.get("count",1)))

func named(e):
    return "%s〔%s〕"%[e.name,e.id]

func setup(player,id):
    host=player
    first=id
    mouse_filter=Control.MOUSE_FILTER_IGNORE
    for e in host.state.bag:
        if e.id==id and amount(e)>0:
            quantities[id]=1
    refresh()

func refresh():
    var state=host.state
    var fresh={}
    var next_people={}
    var groups=[[],[],[]]
    for e in state.bag:
        groups[0 if e.id==first else (1 if amount(e)>1 else 2)].append(e)
    for group in groups:
        for e in group:
            fresh[e.id]=e
    var npcs=[]
    var distances={}
    for e in state.here:
        if e.kind in ["npc","foe"]:
            npcs.append(e)
        elif e.kind=="player" and e.has("feet"):
            distances[e.id]=e.feet
    for e in state.party:
        if e.id!=state.me.id:
            next_people[e.id]=e.merged({"feet":distances[e.id]}) if distances.has(e.id) else e
    npcs.sort_custom(func(a,b):return a.get("feet",0)<b.get("feet",0))
    for e in npcs:
        next_people[e.id]=e
    var stale=false
    if items:
        for id in quantities.keys():
            if (not fresh.has(id) or fresh[id].name!=items[id].name or amount(fresh[id])!=amount(items[id])
                    or fresh[id].get("equipped_slot")!=items[id].get("equipped_slot")):
                quantities.erase(id)
                stale=true
        if target and (not next_people.has(target) or next_people[target].name!=people[target].name):
            target=""
            stale=true
    if stale:
        host.toast("现场有变化，已撤下失效的选择，请重新核对。")
    if not confirm_button or items!=fresh or next_people!=people:
        items=fresh
        people=next_people
        redraw()
    update_summary()

func choose(id):
    target=id
    update_summary()

func change(value,id):
    var n=clampi(int(value),0,amount(items[id]))
    if n:
        quantities[id]=n
    else:
        quantities.erase(id)
    update_summary()

func toggle(id):
    var stock=amount(items[id])
    change(0 if quantities.get(id,0)==stock else stock,id)

func reset():
    target=""
    quantities.clear()
    update_summary()

func confirm():
    if not message or host.state.me.transfer_pending or host.dialogs.kind!="transfer":
        return
    if host.net.sending or host.net.unconfirmed:
        host.toast("正在核对上一次提交。")
        return
    confirm_button.disabled=true
    host.dialogs.close()
    host.dock.submit(message)

func update_summary():
    var lines=[]
    var display=[]
    for id in items:
        var e=items[id]
        var row=rows[id]
        var n=quantities.get(id,0)
        var stock=amount(e)
        row.box.add_theme_stylebox_override("panel",T.box("1f3935" if n else T.PANEL,T.TEAL if n else T.EDGE,6))
        if row.spin:
            row.spin.set_value_no_signal(n)
        row.all.text="已用完" if not stock else ("取消" if n==stock else ("选取" if stock==1 else "全部"))
        var slot=host.state.me.slot_names.get(e.get("equipped_slot",""),"")
        row.note.text=(slot+" · " if slot else "")+"持有 %d"%stock+("  →  剩 %d"%(stock-n) if n else "")
        row.note.add_theme_color_override("font_color",Color(T.TEAL if n else T.MUTED))
        if n:
            lines.append("%s ×%d"%[named(e),n])
            display.append("%s ×%d"%[e.name,n])
    for id in people:
        T.paint_button(buttons[id],"teal" if target==id else "flat")
        buttons[id].get_node("Selected").visible=target==id
    count_label.text="已选 %d 种"%lines.size()
    message=""
    if host.state.me.transfer_pending:
        summary.text="上一批转移正在审核。"
    elif not lines:
        summary.text="请选择要转移的物品和数量。"
    elif not target:
        summary.text="请选择接收人。"
    else:
        var body="【物品转移】%s想把以下物品交给%s，请审核。\n%s"%[host.state.me.name,named(people[target]),"、".join(lines)]
        if body.length()>1500:
            summary.text="消息超过 1500 字，请减少物品种类。"
        else:
            message=body
            summary.text="交给 "+people[target].name+"　·　"+"、".join(display)
    reset_button.disabled=not quantities and not target
    confirm_button.disabled=not message

func redraw():
    var left=item_list.scroll_vertical if is_instance_valid(item_list) else 0
    var right=person_list.scroll_vertical if is_instance_valid(person_list) else 0
    T.clear(self)
    rows.clear()
    buttons.clear()
    T.label(self,"物品与数量",0,0,240,30,18,T.GOLD,true)
    count_label=T.label(self,"",410,0,102,30,15,T.TEAL,false,HORIZONTAL_ALIGNMENT_RIGHT)
    T.rect(self,538,0,1,447,T.EDGE)
    T.label(self,"交给谁",561,0,190,30,18,T.GOLD,true)
    T.label(self,"选择一人",776,0,102,30,15,T.TEAL,false,HORIZONTAL_ALIGNMENT_RIGHT)
    item_list=T.scroll(self,0,41,524,405)
    var list=T.group(item_list)
    list.custom_minimum_size=Vector2(504,items.size()*70)
    var i=0
    for id in items:
        var e=items[id]
        var stock=amount(e)
        var row=T.panel(list,0,i*70,504,63)
        row.tooltip_text=named(e)+"  "+e.get("detail",e.desc)
        Icon.add(row,Gear.MODELS.get(e.model,"star"),15,18,26,T.GOLD)
        T.label(row,e.name,55,4,235,28,16,T.WHITE)
        var note=T.label(row,"",55,31,235,26,14,T.MUTED)
        var spin=null
        if stock>1:
            spin=SpinBox.new()
            spin.max_value=stock
            spin.value=quantities.get(id,0)
            spin.update_on_text_changed=true
            spin.get_line_edit().add_theme_font_size_override("font_size",18)
            spin.get_line_edit().alignment=HORIZONTAL_ALIGNMENT_CENTER
            spin.value_changed.connect(change.bind(id))
            T.put(spin,row,301,11,105,42)
        var all=T.button(row,"",419,11,72,42,toggle.bind(id))
        all.disabled=not stock
        rows[id]={"box":row,"note":note,"spin":spin,"all":all}
        i+=1
    person_list=T.scroll(self,560,41,336,405)
    var members=T.group(person_list)
    members.custom_minimum_size=Vector2(316,maxi(1,people.size())*70)
    if not people:
        T.label(members,"暂时没有可选的接收人。",4,0,305,50,15,T.MUTED)
    i=0
    for id in people:
        var e=people[id]
        var b=T.button(members,"",0,i*70,316,63,choose.bind(id))
        buttons[id]=b
        b.tooltip_text=named(e)
        var who="队友"
        if e.has("kind"):
            who="敌方" if e.kind=="foe" else "在场角色"
            Icon.add(b,"sword" if e.kind=="foe" else "party",19,19,25,T.GOLD)
        else:
            Icon.portrait(b,e.face,11,9,44,true,e.get("portrait",""))
        var where="%d 尺"%e.feet if e.has("feet") else e.get("location","同场")
        T.label(b,e.name,70,4,201,28,16,T.WHITE)
        T.label(b,who+" · "+where,70,31,201,26,14,T.MUTED)
        T.centre(b,"●",272,9,30,44,19,T.TEAL).name="Selected"
        i+=1
    item_list.set_deferred("scroll_vertical",left)
    person_list.set_deferred("scroll_vertical",right)
    T.rect(self,0,461,size.x,1,T.EDGE)
    T.label(self,"确认后发给主持审核",0,471,522,26,14,T.MUTED)
    var review=T.scroll(self,0,500,627,53)
    summary=T.flow(review,"",0,0,601,16,T.TEAL,3)
    summary.custom_minimum_size.x=601
    reset_button=T.button(self,"重置",645,486,94,48,reset,"bare",16)
    confirm_button=T.button(self,"确认转移",750,486,146,48,confirm,"gold",17)
