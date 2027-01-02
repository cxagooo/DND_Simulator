extends Control
const T=preload("res://ui/theme.gd")
const Icon=preload("res://ui/glyph.gd")
const Drafts=preload("res://ui/drafts.gd")
const Rail=preload("res://ui/toolbar.gd")
const Journal=preload("res://ui/journal.gd")
const Modals=preload("res://ui/dialogs.gd")
const Die=preload("res://ui/die.gd")
const ATTACKS=["attack","flame","shoot","bolt","spark","missile"]
const SKILL_TARGETS=["heal","aid"]
var table
var net
var state={}
var main_layer
var rail
var dock
var context
var labels
var hint
var dialogs
var notice
var pending_roll
var hover_at=[]
var hover_room=""
var hover_id=""
var hover_pos:=Vector2.ZERO
var hover_delay=0.
var preview_cache={}
var selected=""
var target_mode=""
var quick_page="explore"
var pinning=false
var tokens=[]
var visitor=false
var seat=0
var press_pos=Vector2.ZERO
var drag=0
var tips={}
var hover_stack=[]

func setup(world,connection,local_tokens):
    table=world
    net=connection
    tokens=local_tokens
    mouse_filter=Control.MOUSE_FILTER_IGNORE
    main_layer=T.group(self)
    T.full(main_layer)
    labels=T.group(main_layer)
    T.full(labels)
    rail=Rail.new()
    T.put(rail,main_layer)
    T.full(rail)
    rail.setup(self)
    context=T.group(main_layer)
    dock=Journal.new()
    T.put(dock,self,0,16,Journal.WIDTH,size.y-32)
    dock.setup(self,net)
    dialogs=Modals.new(self)
    main_layer.hide()
    resized.connect(reflow)
    net.received.connect(update_view)
    net.failed.connect(error)
    net.finished.connect(dock.accepted)
    net.status_changed.connect(connection_changed)
    net.previewed.connect(receive_preview)
    net.history_loaded.connect(dialogs.append_journal)
    reflow()

func edge():
    return size.x-Journal.WIDTH-32

func reflow():
    if not table:
        return
    dock.position=Vector2(size.x-Journal.WIDTH-16,16)
    dock.size=Vector2(Journal.WIDTH,size.y-32)
    table.tray_width=size.x-edge()
    table.adjust()
    if state:
        rail.redraw()
        selected_panel()
    if dialogs.panel:
        dialogs.reflow()

func connection_changed(online,_provider):
    dock.update_status()
    if not online and state:
        toast("连接中断，正在重连并核对行动。",T.RED)

func login(addr,invite,nickname,role):
    if not tokens:
        tokens=[invite]
    if dialogs.kind=="join":
        tokens[seat]=invite
    net.connect_to(addr,invite,nickname,role)

func start(url,initial_name,initial_role):
    if tokens and tokens[0]:
        login(url,tokens[0],initial_name,initial_role)
        toast("连接团桌…")
    else:
        visitor=true
        dialogs.join(url,"",initial_name,initial_role)

func change_seat(index):
    if net.unconfirmed:
        toast("请等当前行动收到回执。")
        return
    dock.leave_seat()
    main_layer.hide()
    dialogs.close()
    if is_instance_valid(pending_roll):
        pending_roll.queue_free()
        pending_roll=null
    table.hide()
    selected=""
    target_mode=""
    pinning=false
    state={}
    dock.hide()
    seat=index
    toast("交接席位…")
    login(net.url,tokens[index],"",0)

func error(msg):
    if not state and dialogs.kind!="join":
        dialogs.join(net.url,net.token,net.seat_name,net.role)
    toast(msg,T.RED,3.4)

func update_view(next):
    var first=not state or next.me.id!=state.get("me",{}).get("id","")
    var previous_detail=entity(table.focus) if dialogs.kind=="detail" else {}
    var moved=first or next.room.id!=state.room.id
    var events=[]
    var prev=0 if first or not state.events else int(state.events.back().n)
    if not first:
        for e in next.events:
            if int(e.n)>prev:
                events.append(e)
    if first or bool(next.round)!=bool(state.round):
        quick_page="combat" if next.round else "explore"
    var changed=not first and state.me.get("quickbar")!=next.me.get("quickbar")
    if changed and state.me.get("quickbar",{}).get("entries",{}).has(target_mode) and not next.me.get("quickbar",{}).get("entries",{}).has(target_mode):
        target_mode=""
        hide_hint()
    state=next
    if changed and dialogs.kind=="abilities":
        dialogs.abilities()
    if first:
        dialogs.close()
        clear_toast()
        main_layer.show()
        dock.show()
        table.show()
    if moved:
        pinning=false
        selected=""
        target_mode=""
        hide_hint()
        if not first:
            dialogs.close()
    table.update_view(state)
    if dialogs.kind=="detail":
        var current=entity(table.focus)
        if not table.focus or not current or dialogs.through and dialogs.through!=current.get("outlook",{}):
            dialogs.close()
        elif not dialogs.through and current!=previous_detail:
            # A background design can arrive with no new chat entry or die roll.
            var angle=table.exhibit_angle
            var pitch=table.exhibit_pitch
            var zoom=table.exhibit_zoom
            var pan=table.exhibit_pan
            dialogs.detail(current)
            table.exhibit_angle=angle
            table.exhibit_pitch=pitch
            table.exhibit_zoom=zoom
            table.exhibit_pan=pan
            table.adjust()
    if selected and selected not in table.nodes:
        selected=""
    table.selected=selected
    table.highlights()
    dock.update_view(first)
    rail.redraw()
    selected_panel()
    rebuild_tags()
    preview_cache={}
    if dialogs.kind=="map":
        dialogs.map()
    if dialogs.kind=="routes" and not first:
        dialogs.refresh_routes()
    if dialogs.kind=="bag":
        dialogs.bag(bag_id_if_valid())
    if dialogs.kind=="transfer":
        dialogs.transfer_panel.refresh()
    if dialogs.kind=="equipment":
        dialogs.gear.refresh()
    if dialogs.kind=="sheet":
        dialogs.sheet()
    if dialogs.kind=="notes":
        dialogs.character_notes()
    handle_events(events)

func bag_id_if_valid():
    for e in state.bag:
        if e.id==dialogs.bag_index:
            return e.id
    return ""

func handle_events(events):
    var roll
    for ev in events:
        if ev.has("dice"):
            if not roll or ev.kind=="roll" or ev.get("actor","")==state.me.id:
                roll=ev
    if roll:
        dice_toast(roll)

func entity(id):
    if not state or not id:
        return {}
    if id in table.records:
        return table.records[id]
    for e in state.bag:
        if e.id==id:
            return e
    return {}

func draft(cmd):
    if not state:
        return
    cancel_intent()
    var words=Drafts.words(state,cmd)
    var append=Input.is_key_pressed(KEY_SHIFT)
    if not words:
        toast("场景已变化，请重新选择。")
    elif not append and cmd.verb!="report" and Input.is_key_pressed(KEY_CTRL):
        dock.submit(words)
    else:
        dock.prefill(words,append)

func confirm_check(ticket):
    cancel_intent()
    dock.submit("",false,ticket)

func respond(choice,vote):
    if vote:
        draft({"verb":"vote","yes":choice=="yes"})
    elif state.ticket:
        draft({"verb":"answer","choice":choice})

func selected_panel():
    T.clear(context)
    if not selected:
        return
    var e=entity(selected)
    if not e or e.has("held"):
        return
    var width=282
    var actions=[]
    if e.id==state.me.id:
        actions.append(["sheet","人物卡","teal"])
        actions.append(["bag","行囊","flat"])
    else:
        for k in e.actions:
            if k=="enter" and e.has("outlook"):
                actions.append(["doorway","往里看","teal"])
            if k=="inspect" and e.has("detail"):
                actions.append(["detail","再看一眼","teal"])
            var label=T.ACTION.get(k,k)
            if k=="inspect" and e.feet>5:
                label="走近细看" if not state.round else "近身细看"
            if k=="enter" and e.model=="stairs":
                label="走楼梯"
            if k=="take" and e.model=="portrait":
                label="拆下收好"
            actions.append([k,label,"teal" if k in ["enter","open","take","inspect","douse","gaze"] else ("red" if k in ["attack","ignite"] else "flat")])
        for k in e.extra:
            actions.append(["custom",e.extra[k],"flat",k])
    var loot=table.records.values().filter(func(d): return d.get("parent","")==selected)
    var h=351
    var bg=T.panel(context,18,0,width,h,"101c21fa","816644",8,9)
    var name=T.label(bg,e.name,17,11,width-67,39,20,T.STRAW,true)
    Icon.tool(bg,"close",width-44,11,34,deselect,"取消选择   Esc","bare")
    var s="相距 %d 尺"%e.feet
    if e.kind=="door" or e.kind=="container":
        s+="    ·    "+("敞开" if e.get("open",false) else "关闭")
    if e.get("wound",""):
        s+="    ·    "+e.wound
    if e.get("fire"):
        s+="    ·    起火"
    if e.get("obscured",false):
        s+="    ·    雾区"
    if e.kind=="player":
        s+="    ·    %d / %d 生命"%[e.hp,e.maximum]
    T.label(bg,s,18,50,width-39,25,14,T.TEAL)
    var y=81.
    if e.get("leads"):
        T.label(bg,"通往    "+e.leads,18,y,width-36,26,15,T.GOLD)
        y+=33.
    if e.desc:
        var description=T.flow(bg,e.desc.left(97),18,y,width-36,15,T.LIGHT,3)
        y+=description.size.y+12
    if loot:
        var list=T.scroll(bg,13,y,width-26,minf(111.,loot.size()*36))
        var inside=T.group(list)
        inside.custom_minimum_size=Vector2(width-35,loot.size()*36)
        for i in loot.size():
            var d=loot[i]
            T.button(inside,d.name,0,i*36,width-102,32,select.bind(d.id),"bare",14)
            if "take" in d.actions:
                T.button(inside,"拾取",width-96,i*36,59,32,action.bind("take",d.id),"tab",14)
            else:
                T.button(inside,"选择",width-96,i*36,59,32,select.bind(d.id),"tab",14)
        y+=list.size.y+14
    T.rect(bg,14,y,width-28,1,T.EDGE)
    y+=13
    var rows=ceili(actions.size()/2.)*47.
    var visible_rows=minf(rows,maxf(94.,size.y-y-309))
    var action_area=T.scroll(bg,9,y,width-13,visible_rows)
    var action_list=T.group(action_area)
    action_list.custom_minimum_size=Vector2(249,rows)
    for i in actions.size():
        var a=actions[i]
        var small=a[1].length()>5
        var btn=T.button(action_list,a[1].left(8),2+126*(i%2),47*int(i/2),121,40,action.bind(a[0],e.id,a[3] if a.size()>3 else ""),a[2],13 if small else 15)
        if a[0]=="custom":
            btn.tooltip_text=a[1]
    h=y+visible_rows+9
    bg.size.y=h
    bg.position.y=size.y-h-168
    if bg.position.y<136+state.party.size()*81:
        bg.position.x=247
        bg.position.y=maxf(114.,bg.position.y)

func select(id):
    if not entity(id):
        return
    selected=id
    table.selected=id
    table.highlights()
    selected_panel()
    rebuild_tags()

func quick_entry(k):
    return state.me.get("quickbar",{}).get("entries",{}).get(k,{})

func needs_point():
    return target_mode=="cloud" or quick_entry(target_mode).get("mode")=="point"

func set_page(page):
    if not state.me.has("quickbar") or page==quick_page:
        return
    quick_page=page
    cancel_intent()

func party_click(id):
    if target_mode:
        choose_target(id)
    elif id==state.me.id:
        dialogs.sheet()
    elif entity(id):
        select(id)
    else:
        toast("这位队友现在不在同一个房间。")

func deselect():
    selected=""
    table.selected=""
    table.highlights()
    selected_panel()
    rebuild_tags()

func cancel_intent():
    hide_hint()
    target_mode=""
    pinning=false
    if state:
        rail.draw_camera()
        rail.draw_intent()
        rail.draw_bar()

func action(k,id="",arg=""):
    if not state:
        return
    var focus_id=id if id else selected
    var entry=quick_entry(k)
    if entry.has("words") and entry.mode=="direct":
        draft({"verb":k})
        return
    if k in ATTACKS+SKILL_TARGETS or k=="cloud" or entry.get("mode") in ["point","target"]:
        if id:
            draft({"verb":k,"target":id})
        else:
            var again=target_mode==k
            cancel_intent()
            if not again:
                target_mode=k
                release_edit()
                deselect()
                rail.draw_intent()
                rail.draw_bar()
        return
    match k:
        "equipment": dialogs.equipment(id)
        "bag": dialogs.bag()
        "more": dialogs.abilities()
        "sheet": dialogs.sheet()
        "rest": dialogs.rest()
        "transfer": dialogs.transfer(focus_id)
        "give": dialogs.give(focus_id)
        "administer": dialogs.give(focus_id,true)
        "detail": dialogs.detail(entity(focus_id))
        "doorway": dialogs.doorway(entity(focus_id))
        "custom": draft({"verb":k,"target":focus_id,"key":arg})
        "roll":
            if state.ticket and state.ticket.choices.has("roll"):
                respond("roll",false)
            else:
                draft({"verb":k})
        "end","stand","dodge","dash","disengage","second","light","shield","wait","dismiss","report":
            draft({"verb":k})
        _:
            if focus_id:
                draft({"verb":k,"target":focus_id})
            else:
                toast("请先选中一个物件。")

func receive_preview(query,result):
    var at=query.at
    var room=query.get("room",state.room.id)
    preview_cache[str([room,at])]=result
    if at==hover_at and room==hover_room and not hover_id:
        display_path(result)

func display_path(result):
    if not hover_at:
        return
    table.preview(hover_at,result.get("path",[]),hover_room,result.get("map_path",[]))
    if result.has("error"):
        hint_at(result.error,T.RED)
    else:
        var label="直线 %s 尺"%str(result.get("straight_ft",result.cost))
        if result.cost!=null:
            label+="  ·  路线 %d 尺"%int(result.cost)
        hint_at(label,T.TEAL)

func hide_hint():
    hover_id=""
    hover_at=[]
    hover_room=""
    hover_stack=[]
    hover_delay=0.
    if is_instance_valid(hint):
        hint.queue_free()
        hint=null
    if table:
        table.hover=""
        table.highlights()
        table.preview([])

func hint_at(text,col=T.LIGHT):
    if is_instance_valid(hint):
        hint.queue_free()
    var w=T.font().get_string_size(text,HORIZONTAL_ALIGNMENT_LEFT,-1,15).x+30.
    hint=T.panel(main_layer,0,0,w,37,"0c1519f5","686044",5,4)
    hint.mouse_filter=Control.MOUSE_FILTER_IGNORE
    T.centre(hint,text,1,-1,w-2,37,15,col)
    position_hint()

func position_hint():
    if is_instance_valid(hint):
        hint.position=Vector2(clampf(hover_pos.x+17,7,edge()-hint.size.x-3),clampf(hover_pos.y-42,14,size.y-60))

func rebuild_tags():
    T.clear(labels)
    tips.clear()
    if not state:
        return
    for e in table.records.values():
        if not table.show_labels and (e.get("quiet",false) or e.kind not in ["player","npc","foe"]):
            continue
        var hostile=e.kind=="foe"
        var col=T.RED if hostile else (T.TEAL if e.kind=="player" else T.STRAW)
        var label=e.name+(" · 你" if e.id==state.me.id else "")
        var w=T.font().get_string_size(label,HORIZONTAL_ALIGNMENT_LEFT,-1,14).x+28
        var box=T.panel(labels,0,0,w,29,"0d171de8","954f40" if hostile else "7a6d5194",14,3)
        box.mouse_filter=Control.MOUSE_FILTER_IGNORE
        T.centre(box,label,0,0,w,29,14,col)
        tips[e.id]=box
    for e in table.records.values():
        if e.get("socket","")=="head" and tips.has(e.get("parent","")):
            tips[e.parent].set_meta("head_item",e.id)

func position_tags():
    var rects=[]
    for id in tips:
        var label=tips[id]
        var n=table.nodes.get(id)
        if not n:
            label.hide()
            continue
        var art=n.get_node("Art")
        var b:AABB=art.global_transform*n.get_meta("hit")
        var worn=table.nodes.get(label.get_meta("head_item",""))
        if worn:
            var accessory:AABB=worn.get_node("Art").global_transform*worn.get_meta("hit")
            b=b.merge(accessory)
        var p=table.cam.unproject_position(Vector3(b.get_center().x,b.end.y,b.get_center().z))
        var loc=Rect2(p-Vector2(label.size.x*.5,label.size.y+8),label.size)
        for taken in rects:
            if loc.intersects(taken):
                loc.position.y=taken.position.y-label.size.y-2
        rects.append(loc)
        label.position=loc.position
        label.visible=loc.position.x>2 and loc.end.x<edge() and loc.position.y>5 and loc.position.y<size.y-162 and hover_id!=id

func clear_toast():
    if is_instance_valid(notice):
        notice.hide()
        notice.queue_free()
    notice=null

func toast(text,col=T.STRAW,duration=2.35):
    clear_toast()
    var w=clampf(T.font().get_string_size(text,HORIZONTAL_ALIGNMENT_LEFT,-1,16).x+67.,195.,699.)
    var mid=edge()*.5 if state and not dialogs.kind else size.x*.5
    var y=163 if state else 53
    notice=T.panel(self,mid-w*.5,y,w,47,"0e181efc","927349",7,9)
    notice.mouse_filter=Control.MOUSE_FILTER_IGNORE
    Icon.add(notice,"star",15,15,17,col)
    T.label(notice,text,42,1,w-53,45,16,col)
    var tween=notice.create_tween()
    tween.tween_interval(duration)
    tween.tween_property(notice,"modulate:a",0.,.327)
    tween.tween_callback(notice.queue_free)

func dice_toast(event):
    if is_instance_valid(pending_roll):
        pending_roll.queue_free()
    var d=event.dice
    var sides=int(d.expr.to_lower().replace(" ","").get_slice("d",1).get_slice("+",0).get_slice("-",0))
    var faces=d.faces.duplicate()
    if sides==100 and faces.size()==1:
        var num=int(faces[0])%100
        faces=["%02d"%(num-num%10),str(num%10)]
        sides=10
    var count=mini(faces.size(),4)
    var w=354.+80*(count-1)
    var y=107
    pending_roll=T.panel(main_layer,edge()*.5-w*.5+42,y,w,97,"111e25f9","9b7f54",9,12)
    pending_roll.mouse_filter=Control.MOUSE_FILTER_IGNORE
    for i in count:
        var die=Die.new()
        die.sides=sides
        die.number=faces[i] if faces[i] is String else str(int(faces[i]))
        die.kept=not d.mode or i==faces.find(d.kept)
        die.reported=d.get("source","")=="reported"
        die.phase=i
        die.radius=40.
        T.put(die,pending_roll,5+80*i,2,88,92)
    var src="实体骰  " if d.get("source","")=="reported" else ""
    T.label(pending_roll,src+d.expr+("   优势" if d.mode==1 else ("   劣势" if d.mode==-1 else "")),w-246,9,176,35,16,T.STRAW)
    var parts=[]
    for face in d.faces:
        parts.append(str(int(face)))
    var value=(" / " if d.mode else " + ").join(parts)
    if d.faces.size()>4:
        value="共 %d 颗   合计 %d"%[d.faces.size(),d.kept]
    if d.mode:
        value+="  取 %d"%d.kept
    if d.mod:
        value+="  %+d"%d.mod
    T.label(pending_roll,value,w-246,48,165,35,14 if value.length()>15 else 16,T.MUTED)
    T.centre(pending_roll,str(int(d.total)),w-78,13,74,67,35 if d.total<1000 else 28,T.WHITE,true)
    var tween=pending_roll.create_tween()
    tween.tween_interval(2.32)
    tween.tween_property(pending_roll,"modulate:a",0.,.35)
    tween.tween_callback(pending_roll.queue_free)

func show_map():
    dialogs.map()
func show_help():
    dialogs.help()
func people_dialog():
    dialogs.people()
func switch_dialog():
    dialogs.switcher()
func show_journal():
    dialogs.journal()
func home():
    table.home()
func toggle_grid():
    table.grid=not table.grid
    table.stage.set_grid(table.grid)
    rail.draw_camera()
func toggle_pin():
    pinning=not pinning
    target_mode=""
    rail.draw_camera()
    rail.draw_intent()

func release_edit():
    var c=get_viewport().gui_get_focus_owner()
    if c:
        c.release_focus()

func _process(dt):
    if not state or not table:
        return
    rail.update_compass()
    if main_layer.visible:
        position_tags()
    if hover_delay>0.:
        hover_delay-=dt
        if hover_delay<=0 and hover_at and not hover_id and not dialogs.kind:
            net.request_preview({"at":hover_at.duplicate(),"room":hover_room})

func update_hover(pos):
    var r=table.pick(pos)
    hover_pos=pos
    if not r:
        hide_hint()
        return
    if r.id==hover_id and hover_at==r.at and hover_room==r.room:
        position_hint()
        return
    hide_hint()
    hover_stack=r.stack
    hover_room=r.room
    hover_at=r.at
    hover_id=r.id
    if target_mode=="cloud" and hover_at:
        table.preview_radius(hover_at,20.,hover_room)
        hint_at("云雾术    ·    半径 20 尺",T.BLUE)
    elif needs_point() and hover_at:
        table.preview(hover_at,[],hover_room)
        hint_at(quick_entry(target_mode).label+"   ·   选择位置",T.BLUE)
    elif hover_id and not pinning:
        var e=entity(hover_id)
        table.hover=e.id
        table.highlights()
        var count="  ·  %d 件"%r.stack.size() if r.stack.size()>1 else ""
        hint_at((e.room_name+" · " if e.has("room_name") else "")+e.name+"   ·   %d 尺"%e.feet+count,T.STRAW)
    elif hover_at and not dialogs.kind:
        table.preview(hover_at,[],hover_room)
        if not pinning and not target_mode:
            if str([hover_room,hover_at]) in preview_cache:
                display_path(preview_cache[str([hover_room,hover_at])])
            else:
                hover_delay=.105

func choose_target(id):
    if needs_point():
        var obj=entity(id)
        if obj.get("at"):
            draft({"verb":target_mode,"at":obj.at,"room":obj.get("room",state.room.id)})
        else:
            toast("请在地图上选择位置。")
    elif target_mode:
        draft({"verb":target_mode,"target":id})
    else:
        select(id)

func click(pos):
    choose_cell(table.pick(pos))

func choose_cell(r):
    if not r:
        return
    if needs_point():
        var point=r.at if r.at else entity(r.id).get("at",[])
        if point:
            draft({"verb":target_mode,"at":point,"room":r.room})
        return
    if pinning:
        if r.at:
            draft({"verb":"pin","at":r.at,"room":r.room})
        return
    if r.id:
        var id=r.id
        if selected in r.stack and r.stack.size()>1 and not target_mode:
            id=r.stack[(r.stack.find(selected)+1)%r.stack.size()]
        choose_target(id)
        return
    if target_mode:
        toast("请选择人物或可作用的物件。")
        return
    if r.at:
        deselect()
        draft({"verb":"move","at":r.at,"room":r.room})
    else:
        deselect()

func _input(ev):
    if drag and ev is InputEventMouseButton and not ev.pressed and ev.button_index==drag:
        drag=0
    if not dialogs or not state:
        return
    if ev is InputEventKey:
        if ev.keycode==KEY_ESCAPE and ev.pressed and dock.voice.active:
            dock.voice.cancel()
            get_viewport().set_input_as_handled()
        elif ev.keycode==KEY_F8 and not ev.echo:
            if ev.pressed and not dialogs.kind:
                dock.voice.start("key")
            elif not ev.pressed:
                dock.voice.finish("key",ev.ctrl_pressed and not ev.shift_pressed)
            get_viewport().set_input_as_handled()
    if ev is InputEventMouseMotion and not drag and is_instance_valid(hint):
        var hovered=get_viewport().gui_get_hovered_control()
        if hovered and hovered!=self:
            hide_hint()

func _unhandled_input(ev):
    if not state or not table.visible:
        return
    if ev is InputEventKey and ev.pressed and not ev.echo:
        var control=get_viewport().gui_get_focus_owner()
        if control==dock.editor:
            if ev.keycode==KEY_ESCAPE:
                release_edit()
            return
        if ev.keycode==KEY_ESCAPE:
            if dialogs.kind:
                if not dialogs.lock:
                    dialogs.close()
            elif target_mode or pinning:
                cancel_intent()
            else:
                deselect()
        elif dialogs.kind:
            return
        else:
            match ev.keycode:
                KEY_G: toggle_grid()
                KEY_M: show_map()
                KEY_N: dialogs.routes()
                KEY_P: toggle_pin()
                KEY_H: home()
                KEY_Q: table.aim_yaw-=PI/4
                KEY_E: table.aim_yaw+=PI/4
                KEY_X: set_page("explore" if quick_page=="combat" else "combat")
                KEY_B: action("bag")
                KEY_I: action("equipment")
                KEY_D: action("roll")
                KEY_R: action("rest")
                KEY_F: action("inspect")
                KEY_J: show_journal()
                KEY_F2: switch_dialog()
                KEY_TAB:
                    table.show_labels=not table.show_labels
                    rebuild_tags()
                KEY_SPACE: action("end")
                KEY_SLASH, KEY_QUESTION: show_help()
                KEY_ENTER, KEY_KP_ENTER:
                    dock.editor.grab_focus()
                _:
                    var i=ev.keycode-KEY_1
                    if i>=0 and i<rail.shortcuts.size():
                        action(rail.shortcuts[i])
        get_viewport().set_input_as_handled()
    if dialogs.kind and dialogs.kind!="detail":
        return
    if ev is InputEventMouseButton:
        if not ev.pressed:
            return
        match ev.button_index:
            MOUSE_BUTTON_RIGHT,MOUSE_BUTTON_MIDDLE:
                hide_hint()
                drag=ev.button_index
            MOUSE_BUTTON_WHEEL_UP: table.magnify(1.13)
            MOUSE_BUTTON_WHEEL_DOWN: table.magnify(.885)
            MOUSE_BUTTON_LEFT:
                release_edit()
                if not dialogs.kind:
                    click(ev.position)
    if ev is InputEventMouseMotion:
        if drag:
            if drag==MOUSE_BUTTON_RIGHT:
                table.orbit(ev.relative)
            else:
                table.pan(ev.relative)
        elif not dialogs.kind:
            update_hover(ev.position)
