extends Control
## A local owner's read-only transcript and per-agent effort settings.
const T=preload("res://ui/theme.gd")
const ROLES={"route":"行动分流","dm":"主 DM","roleplay":"角色扮演","engine":"引擎调整","dictation":"Codex 听写"}
const LEVELS=["low","medium","high","xhigh"]
const LABELS={"thread/start":"会话初始化","thread/resume":"恢复会话","turn/start":"输入","agentMessage":"输出",
    "item/tool/call":"调用工具","tool/result":"工具返回","session":"会话信息","turn/completed":"本轮结束","dispatch":"分流结果","incomplete":"未完成的输出","error":"错误"}
var client
var host
var levels={}
var choices={}
var calls=[]
var stack=[null]
var selected=0
var detail={}
var live={}
var follow=true
var reading=false
var saved_output=""
var previous
var older
var newer
var mode
var heading
var rows
var output=RichTextLabel.new()
var busy=false
var timer=0.

func setup(ui,net):
    host=ui
    client=net
    var body=host.dialogs.present("agents","Agent · 推理与调用",1060,778)
    T.put(self,body,0,0,1010,667)
    var x=0
    for role in ROLES:
        T.label(self,ROLES[role],x,0,180,24,15,T.MUTED)
        var field=OptionButton.new()
        choices[role]=field
        T.paint_button(field)
        for state in ["normal","hover","pressed","disabled"]:
            field.get_theme_stylebox(state).content_margin_left=9
        field.add_theme_font_override("font",T.font())
        field.get_popup().add_theme_font_override("font",T.font())
        for label in ["低 · low","中 · medium","高 · high","极高 · xhigh"]:
            field.add_item(label)
        field.disabled=true
        field.item_selected.connect(change_level.bind(role))
        T.put(field,self,x,29,190,36)
        x+=205
    T.label(self,"下一条宣告或新任务生效。仅桌主可见，含幕后资料。Codex 录音仅留到停服。记录引擎与 Codex 之间的原文，模型内部上下文与私有推理不可见。",0,68,1010,36,13,T.MUTED)
    T.label(self,"调用记录",0,110,96,35,16,T.GOLD)
    newer=T.button(self,"较新",100,110,63,34,page.bind(false),"flat",14)
    older=T.button(self,"较早",170,110,63,34,page.bind(true),"flat",14)
    rows=T.group(T.scroll(self,0,157,238,510))
    heading=T.label(self,"正在读取…",255,110,425,35,16,T.GOLD)
    previous=T.button(self,"同会话上次",686,110,125,34,go_previous,"flat",14)
    previous.hide()
    mode=T.button(self,"JSON",820,110,90,34,toggle,"flat",14)
    T.button(self,"复制",920,110,90,34,copy,"flat",14)
    T.panel(self,255,157,755,510,T.DARK)
    output.selection_enabled=true
    output.add_theme_font_override("normal_font",T.font())
    output.add_theme_font_size_override("normal_font_size",15)
    output.add_theme_color_override("default_color",Color(T.LIGHT))
    T.put(output,self,269,169,728,486)
    refresh()

func _process(delta):
    timer+=delta
    if timer>(.16 if live else .7) and not busy and not reading:
        refresh()

func change_level(index,role):
    var field=choices[role]
    field.disabled=true
    client.send_request("/effort",{"role":role,"effort":LEVELS[index]},changed_level.bind(role))

func changed_level(ok,data,role):
    var field=choices[role]
    if ok:
        levels[role]=data.effort
    else:
        host.toast(data)
    field.select(LEVELS.find(levels[role]))
    field.disabled=false

func page(back):
    if back:
        stack.append(calls.back().id)
    else:
        stack.pop_back()
    selected=0
    follow=stack.size()==1
    detail={}
    rows.get_parent().scroll_vertical=0
    refresh()

func refresh():
    timer=0
    busy=true
    older.disabled=true
    newer.disabled=true
    client.send_request("/agents",{"before":stack.back()},received_calls)

func received_calls(ok,data):
    busy=false
    if not ok:
        host.toast(data)
        return
    for role in choices:
        var field=choices[role]
        if not levels.has(role) or (not field.disabled and not field.get_popup().visible):
            levels[role]=data.levels[role]
            field.select(LEVELS.find(levels[role]))
            field.disabled=false
    older.disabled=not data.more
    newer.disabled=stack.size()==1
    live=data.get("live",{})
    if calls!=data.calls:
        calls=data.calls
        draw_list()
    if not calls:
        heading.text="还没有调用记录。"
    elif not selected or (follow and calls[0].id!=selected):
        select_call(calls[0].id)
    elif detail and detail.call.status=="running":
        if live.get(str(int(selected)),{}).get("count",-1)!=detail.events.size():
            select_call(selected)
        else:
            render_live()

func draw_list():
    T.clear(rows)
    rows.custom_minimum_size=Vector2(220,83*calls.size())
    var y=0
    for item in calls:
        var seconds=int(item.started/1000)+Time.get_time_zone_from_system().bias*60
        var duration="进行中" if item.status=="running" else "%.2f s"%(item.elapsed/1000.)
        if item.status=="error":
            duration="出错 · "+duration
        var summary=item.label.replace("\n"," ") if item.label else item.request
        var caption="#%d · %s · %s\n%s · %s\n%s"%[item.id,ROLES[item.role],item.effort,Time.get_time_string_from_unix_time(seconds),duration,summary]
        T.button(rows,caption,0,y,219,76,pin_call.bind(item.id),"teal" if selected==item.id else "flat",14,summary)
        y+=83

func pin_call(id):
    follow=false
    select_call(id)

func select_call(id):
    if selected!=id:
        selected=id
        detail={}
        output.text="正在读取…"
        draw_list()
    reading=true
    client.send_request("/agents/call",{"id":id},received_call.bind(id))

func received_call(ok,data,id):
    if selected!=id:
        return
    reading=false
    if not ok:
        output.text=data
    elif detail!=data:
        detail=data
        render()

func go_previous():
    if detail and detail.previous:
        pin_call(detail.previous)

func copy():
    if detail:
        DisplayServer.clipboard_set(JSON.stringify(detail,"  ",false))
        host.toast("已复制本次完整记录。")

func toggle():
    mode.text="原文" if mode.text=="JSON" else "JSON"
    if detail:
        render()

func render():
    var item=detail.call
    previous.visible=detail.previous!=null
    heading.text="#%d · %s · %s"%[item.id,ROLES[item.role],item.model if item.model else item.effort]
    if mode.text=="原文":
        output.text=JSON.stringify(detail,"  ",false)
        return
    var lines=[]
    for event in detail.events:
        var data=event.data
        lines.append("【"+LABELS.get(event.kind,event.kind)+"】 "+data.get("tool",""))
        match event.kind:
            "turn/start","tool/result":
                for part in (data.input if event.kind=="turn/start" else data.result.contentItems):
                    lines.append(part.text if part.has("text") else JSON.stringify(part))
            "agentMessage","incomplete":
                lines.append(data.text)
            "thread/start","thread/resume":
                lines.append(data.get("baseInstructions",""))
                lines.append(data.get("developerInstructions",""))
            _:
                lines.append(JSON.stringify(data,"  ",false))
        lines.append("")
    saved_output="\n".join(lines)
    output.text=saved_output
    render_live()

func render_live():
    if mode.text=="原文":
        return
    var partial=live.get(str(int(selected)),{}).get("text","")
    if partial and output.text!=saved_output+partial:
        var scroll=output.get_v_scroll_bar()
        var bottom=output.text==saved_output or scroll.max_value-scroll.page-scroll.value<45.
        output.text=saved_output+partial
        if bottom:
            output.scroll_to_line(output.get_line_count()-1)
