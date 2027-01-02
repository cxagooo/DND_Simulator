extends RefCounted
## The dock and the paged transcript use the same selection for this seat.
const T=preload("res://ui/theme.gd")
const Icon=preload("res://ui/glyph.gd")
var host
var picked={}
var drafts={}
var retry={}

func _init(ui):
    host=ui

func clear():
    picked.clear()
    retry.clear()
    sync()

func sync():
    for button in host.get_tree().get_nodes_in_group("journal_pick"):
        if host.is_ancestor_of(button):
            button.set_pressed_no_signal(picked.has(button.get_meta("event")))
    for bar in host.get_tree().get_nodes_in_group("journal_bar"):
        if host.is_ancestor_of(bar):
            bar.get_child(0).text="已选 %d"%picked.size() if picked else "勾选消息可共享或加入笔记"
            for i in range(1,4):
                bar.get_child(i).visible=not picked.is_empty()

func toolbar(parent,y):
    var bar=T.group(parent,14,y,343,32)
    bar.add_to_group("journal_bar")
    T.label(bar,"",3,0,210,32,13,T.MUTED)
    T.button(bar,"共享",66,0,61,32,share,"teal",14)
    T.button(bar,"加入笔记",132,0,90,32,func():notebook(true),"flat",14)
    T.button(bar,"取消",226,0,52,32,clear,"bare",13)
    T.button(bar,"笔记",282,0,61,32,notebook,"flat",14,"个人笔记")
    sync()

func row(parent,ev,y,w):
    var player=ev.speaker=="player"
    var colour=T.TEAL if player else T.GOLD
    Icon.add(parent,"chat" if player else "crest",5,y+2,20,colour)
    var label=T.label(parent,host.dock.speaker(ev),35,y,w-67,26,15,colour,true)
    label.tooltip_text=label.text
    var n=int(ev.n)
    var pick=CheckBox.new()
    pick.tooltip_text="选择这条消息"
    pick.button_pressed=picked.has(n)
    pick.set_meta("event",n)
    pick.add_to_group("journal_pick")
    T.put(pick,parent,w-27,y-2,30,30)
    pick.toggled.connect(func(active):
        if not active:
            picked.erase(n)
        elif picked.size()<100:
            picked[n]=true
        else:
            host.toast("每次最多选择 100 条。")
        sync()
    )
    var body=T.flow(parent,ev.text,7,y+32,w-2,17,T.AQUA if player else T.LIGHT,5)
    return y+body.size.y+56

func request_body(extra):
    var ids=picked.keys()
    ids.sort()
    var body=extra.duplicate()
    body.ids=ids
    if retry.get("body",{})!=body:
        retry={"body":body,"uid":Crypto.new().generate_random_bytes(12).hex_encode()}
    return body.merged({"uid":retry.uid})

func current(p):
    return is_instance_valid(p) and host.dialogs.kind and host.dialogs.body==p

func share():
    var p=host.dialogs.present("share","共享团志",600,480,"party")
    var note=T.label(p,"共享 %d 条消息，保留原发言人。共享不会触发主持回复。"%picked.size(),0,0,550,32,15,T.MUTED)
    var scroll=T.scroll(p,0,45,550,243)
    var items=T.group(scroll)
    var targets=[]
    var chosen=T.button(p,"共享给已选玩家",334,311,208,46,Callable(),"teal")
    var team=T.button(p,"共享给所有人",115,311,204,46,Callable())
    chosen.disabled=true
    team.disabled=true
    var send=func(all_seats):
        chosen.disabled=true
        team.disabled=true
        scroll.mouse_behavior_recursive=Control.MOUSE_BEHAVIOR_DISABLED
        var body=request_body({"to":"team" if all_seats else targets.duplicate()})
        host.net.send_request("/journal/share",body,func(ok,data):
            if not current(p):
                return
            if ok:
                for n in body.ids:
                    picked.erase(n)
                retry.clear()
                sync()
                host.dialogs.close()
                host.toast("已向 %d 位玩家共享 %d 条消息。"%[data.recipients.size(),data.shared])
            else:
                host.toast(data)
                scroll.mouse_behavior_recursive=Control.MOUSE_BEHAVIOR_INHERITED
                chosen.disabled=targets.is_empty()
                team.disabled=false
        )
    chosen.pressed.connect(send.bind(false))
    team.pressed.connect(send.bind(true))
    host.net.send_request("/roles",{},func(ok,data):
        if not current(p):
            return
        if not ok:
            note.text=data
            return
        var y=0
        for role in data.roles:
            if not role.has("player") or role.player==host.state.me.id:
                continue
            var id=role.player
            var option=CheckBox.new()
            option.add_theme_font_override("font",T.font())
            option.text=role.name+"   ·   "+id
            T.put(option,items,5,y,515,40)
            option.toggled.connect(func(on):
                if on:
                    targets.append(id)
                else:
                    targets.erase(id)
                chosen.disabled=targets.is_empty()
            )
            y+=43
        items.custom_minimum_size=Vector2(523,y)
        team.disabled=y==0
        if y==0:
            note.text="还没有其他玩家入座。"
    )

func notebook(append=false):
    var seat=host.state.me.id
    var p=host.dialogs.present("notebook","个人笔记",740,640,"book")
    var status=T.label(p,"正在读取…",0,0,690,35,15,T.MUTED)
    var body=request_body({}) if append else {}
    if drafts.has(seat):
        if append:
            host.toast("请先保存草稿，再将所选消息加入笔记。")
        edit(p,seat,status,drafts[seat])
        return
    host.net.send_request("/notebook",body,func(ok,data):
        if not current(p):
            return
        if not ok:
            status.text=data
            return
        if append:
            for n in body.ids:
                picked.erase(n)
            retry.clear()
            sync()
        edit(p,seat,status,data,append)
    )

func edit(p,seat,status,book,added=false):
    var field=TextEdit.new()
    field.wrap_mode=TextEdit.LINE_WRAPPING_BOUNDARY
    field.add_theme_font_override("font",T.font())
    field.add_theme_font_size_override("font_size",17)
    field.add_theme_constant_override("line_spacing",4)
    field.placeholder_text="记录线索、约定或下一步计划…"
    field.text=book.text
    T.put(field,p,0,44,690,408)
    T.label(p,"同一角色共用，不发送给其他角色或 Agent。",0,466,335,46,14,T.MUTED)
    var reload_btn=T.button(p,"重新读取",345,466,155,46,Callable(),"bare")
    reload_btn.pressed.connect(func():
        if drafts.has(seat) and reload_btn.text=="重新读取":
            reload_btn.text="确认放弃草稿"
            return
        drafts.erase(seat)
        notebook()
    )
    var save=T.button(p,"保存笔记",514,466,176,46,Callable(),"teal")
    save.disabled=not drafts.has(seat)
    status.text="未保存" if not save.disabled else ("已加入笔记并保存" if added else "已保存")
    field.text_changed.connect(func():
        drafts[seat]={"text":field.text,"version":book.version}
        save.disabled=false
        reload_btn.text="重新读取"
        status.text="未保存"
    )
    save.pressed.connect(func():
        save.disabled=true
        field.editable=false
        reload_btn.disabled=true
        status.text="保存中…"
        host.net.send_request("/notebook",{"version":int(book.version),"text":field.text},func(ok,data):
            if ok:
                book.version=data.version
                if drafts.has(seat) and drafts[seat].text==data.text:
                    drafts.erase(seat)
            if not current(p):
                return
            field.editable=true
            reload_btn.disabled=false
            save.disabled=ok
            status.text="已保存" if ok else data
        )
    )
    field.grab_focus()
    if added:
        field.set_caret_line(field.get_line_count()-1)
        field.set_caret_column(field.get_line(field.get_caret_line()).length())
