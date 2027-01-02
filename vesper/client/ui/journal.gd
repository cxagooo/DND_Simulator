extends Panel
## One editor. Only sending the editor itself can clear its contents.
const T=preload("res://ui/theme.gd")
const Icon=preload("res://ui/glyph.gd")
const WIDTH=371
const AgentDesk=preload("res://ui/agents.gd")
const INTERRUPTIONS={
    "protocol":"请核对 Codex 版本", "no_reply":"尚未提交答复",
    "ruling":"旧宣告未处理", "timeout":"Codex 超时", "network":"Codex 连接中断",
    "login":"Codex 需登录", "limit":"Codex 用量受限", "missing":"未找到 Codex",
    "cli":"Codex 运行失败", "format":"回复格式异常", "invalid":"主持处理出错",
    "stale":"现场已变化", "manual":"等待桌主接手", "legacy":"等待桌主接手",
    "internal":"主持服务异常"
}
var host
var client
var lamp
var banner
var scroller
var lines
var editor:TextEdit
var compose
var count
var agents
var source=OptionButton.new()
var voice=preload("res://ui/dictation.gd").new()
var mic
var mic_icon
var send_btn
var last_seq=-1
var live_row
var live_body
var saved_height=0.
var previous_text=null
var generated=""
var drafts={}
var actions

func setup(owner_ui,net):
    host=owner_ui
    client=net
    add_theme_stylebox_override("panel",T.box("101a1ff8","766145",10,1,0,14))
    T.rect(self,1,16,2,39,T.GOLD)
    var book=T.button(self,"团志",14,12,80,41,func():host.show_journal(),"bare",20,"完整团志")
    book.alignment=HORIZONTAL_ALIGNMENT_RIGHT
    Icon.add(book,"book",3,9,23,T.GOLD,1.29)
    lamp=T.rect(self,104,30,6,6,T.QUIET)
    banner=T.label(self,"正在连接",116,15,62,35,13,T.MUTED)
    source.add_item("Whisper")
    source.add_item("Codex")
    T.paint_button(source)
    source.fit_to_longest_item=false
    source.clip_text=true
    for state in ["normal","hover","pressed","disabled"]:
        var box=source.get_theme_stylebox(state)
        box.content_margin_left=5
        box.content_margin_right=3
    source.add_theme_font_override("font",T.font())
    source.add_theme_font_size_override("font_size",13)
    source.get_popup().add_theme_font_override("font",T.font())
    source.tooltip_text="语音输入来源 · Whisper 在桌主机转写，Codex 将录音发给 OpenAI，桌主可查看录音和转写，停服后清除"
    agents=T.button(self,"Agent",176,18,86,29,func():AgentDesk.new().setup(host,client),"flat",14,"推理等级与调用原文")
    T.put(source,self,269,18,86,29)
    T.rect(self,18,62,WIDTH-36,1,T.EDGE)
    actions=preload("res://ui/journal_actions.gd").new(host)
    actions.toolbar(self,69)
    scroller=T.scroll(self,14,110,WIDTH-30,330)
    lines=T.group(scroller)
    client.speech_changed.connect(show_speech)
    lines.custom_minimum_size.x=WIDTH-40
    compose=T.panel(self,13,0,WIDTH-26,156,T.DARK,"65553f",7)
    editor=TextEdit.new()
    editor.wrap_mode=TextEdit.LINE_WRAPPING_BOUNDARY
    editor.add_theme_font_override("font",T.font())
    editor.add_theme_font_size_override("font_size",17)
    editor.add_theme_constant_override("line_spacing",3)
    editor.add_theme_color_override("font_color",Color(T.WHITE))
    editor.add_theme_color_override("font_placeholder_color",Color(T.QUIET))
    editor.add_theme_color_override("selection_color",Color("275253"))
    editor.add_theme_color_override("caret_color",Color(T.GOLD))
    for k in ["normal","focus","read_only"]:
        editor.add_theme_stylebox_override(k,StyleBoxEmpty.new())
    T.put(editor,compose,13,13,WIDTH-52,83)
    editor.gui_input.connect(on_key)
    editor.focus_entered.connect(func():compose.add_theme_stylebox_override("panel",T.box(T.DARK,T.GOLD,7)))
    editor.focus_exited.connect(func():compose.add_theme_stylebox_override("panel",T.box(T.DARK,"65553f",7)))
    count=T.label(compose,"",14,107,184,34,12,T.QUIET)
    mic=T.button(compose,"",201,104,39,39,Callable(),"bare",16,"按住说话（F8），松开转写 · Ctrl 直发 · Esc 取消")
    mic_icon=Icon.add(mic,"mic",9,9,21,T.GOLD)
    add_child(voice)
    voice.dock=self
    mic.button_down.connect(func():voice.start("button"))
    mic.button_up.connect(func():voice.finish("button",Input.is_key_pressed(KEY_CTRL) and not Input.is_key_pressed(KEY_SHIFT)))
    send_btn=T.button(compose,"发送",WIDTH-123,103,84,41,send_message,"gold",16,"Enter 发送")
    editor.text_changed.connect(update_status)
    resized.connect(reflow)
    reflow()
    update_status()

func reflow():
    if compose:
        compose.position.y=size.y-169
        scroller.size.y=maxf(26.,size.y-294)

func clear_editor():
    editor.text=""
    editor.clear_undo_history()
    previous_text=null
    generated=""
    update_status()

func leave_seat():
    actions.clear()
    voice.cancel()
    drafts[host.seat]=[editor.text,generated]
    clear_editor()
    T.clear(lines)
    live_row=null
    live_body=null
    last_seq=-1

func can_retry():
    return client.online and client.bridge=="codex" and editor.text.strip_edges().is_empty() and host.state.get("interruption",{}).get("retry",false)

func update_status():
    if not banner:
        return
    var joining=host.state.is_empty()
    var active=client.online and not joining
    var manual=client.bridge!="codex"
    var stalled=host.state.get("handoff",false)
    lamp.color=Color(T.TEAL if active else T.BRONZE)
    source.visible=not joining
    source.disabled=voice.active!=""
    source.set_item_disabled(1,manual)
    mic.visible=not joining
    mic_icon.visible=not voice.working
    mic_icon.ink=Color(T.RED if voice.active else T.GOLD)
    mic_icon.queue_redraw()
    mic.text="…" if voice.working else ""
    agents.visible=not joining and client.agents
    banner.text="入桌" if joining else ("等待重连" if not active else ("本地主持" if manual else ("主持中断" if stalled else "Codex")))
    send_btn.text="连接" if joining else ("重试" if can_retry() else "发送")
    send_btn.tooltip_text="让 Codex 继续原发言，保留已结算的结果" if can_retry() else "Enter 发送"
    editor.placeholder_text="粘贴团桌网址" if joining else "描述行动，或点动作拟稿。Shift 追加，Ctrl 直发。"
    var waiting=int(host.state.get("waiting",0))
    var pending=waiting>0
    count.text="Enter 连接团桌" if joining else "Enter 发送  ·  Shift + Enter 换行"
    if not pending and client.activity=="designing":
        count.text="新外观制作中 · 可继续行动"
    if pending:
        count.text=("等待桌主接手" if stalled else "等待 DM 回复")+"  ·  %d 条"%waiting
        if not stalled and not manual:
            count.text={"routing":"正在判断行动","roleplay":"角色正在回应","thinking":"DM 正在考虑你的行动","reading":"DM 正在查阅资料","ruling":"DM 正在裁定","designing":"引擎 Agent 正在制作效果","narrating":"DM 正在叙述结果"}.get(client.activity,count.text)
    if pending and client.activity=="review":
        count.text="等待人类 DM 确认"
    if stalled and not manual:
        var info=host.state.get("interruption",{})
        count.text=INTERRUPTIONS.get(info.get("reason","manual"),"等待桌主接手")
        if info.get("retry",false):
            count.text+=" · 结果已存" if info.get("narration",false) else ""
            count.text+=" · 点重试继续" if can_retry() else " · 留空可重试"
        elif info.get("reason","")=="stale":
            count.text+=" · 等待桌主"
    if voice.active:
        count.text=source.text+" 听写中…" if voice.working else "录音中 · 松开转写 · Esc 取消"
    count.add_theme_color_override("font_color",Color(T.STRAW if pending or voice.active else T.QUIET))

func update_view(fresh=false):
    if fresh:
        actions.clear()
        clear_editor()
        if drafts.has(host.seat):
            editor.text=drafts[host.seat][0]
            generated=drafts[host.seat][1]
    update_status()
    var rows=host.state.dialogue
    var n=int(rows.back().n) if rows else -1
    if n==last_seq and not fresh:
        return
    last_seq=n
    var bar=scroller.get_v_scroll_bar()
    var bottom=bar.max_value-bar.page-bar.value<49.
    T.clear(lines)
    live_row=null
    live_body=null
    var w=WIDTH-51
    var y=5.
    for ev in rows:
        y=actions.row(lines,ev,y,w)
    saved_height=y+5
    lines.custom_minimum_size=Vector2(WIDTH-40,saved_height)
    if bottom or fresh:
        call_deferred("follow")

func show_speech(text:String):
    if not text:
        if live_row:
            live_row.queue_free()
            live_row=null
            live_body=null
            lines.custom_minimum_size.y=saved_height
        return
    var bar=scroller.get_v_scroll_bar()
    var bottom=bar.max_value-bar.page-bar.value<49.
    if not live_row:
        live_row=T.group(lines,0,saved_height-5,WIDTH-51,0)
        Icon.add(live_row,"crest",5,2,20,T.GOLD)
        T.label(live_row,"DM",35,0,120,26,15,T.GOLD,true)
        live_body=T.flow(live_row,"",7,32,WIDTH-53,17,T.LIGHT,5)
    if live_body.text==text:
        return
    live_body.text=text
    live_body.size.y=live_body.get_minimum_size().y
    lines.custom_minimum_size.y=saved_height+live_body.size.y+56
    if bottom:
        call_deferred("follow")

func speaker(row):
    var original="玩家 · "+row.name if row.speaker=="player" else "DM"
    return original+(" · "+row.shared_name+" 共享" if row.has("shared_name") else "")

func follow():
    if is_inside_tree():
        await get_tree().process_frame
        if is_inside_tree():
            scroller.scroll_vertical=9999999

func prefill(text,append=false):
    if not text:
        return
    # Undoing one Shift click restores a whole-line prefix of the generated draft.
    var empty=editor.text.strip_edges().is_empty()
    var pristine=empty or editor.text==generated or generated.begins_with(editor.text+"\n")
    editor.remove_secondary_carets()
    editor.deselect()
    if empty or (pristine and not append):
        editor.text=text
    else:
        move_to_end()
        editor.begin_complex_operation()
        editor.insert_text_at_caret(("" if editor.text.ends_with("\n") else "\n")+text)
        editor.end_complex_operation()
    generated=editor.text if pristine else ""
    editor.grab_focus()
    move_to_end()
    update_status()

func move_to_end():
    editor.set_caret_line(editor.get_line_count()-1)
    editor.set_caret_column(editor.get_line(editor.get_caret_line()).length())

func on_key(ev):
    if ev is InputEventKey and ev.pressed and not ev.echo:
        if ev.keycode in [KEY_ENTER,KEY_KP_ENTER] and not ev.shift_pressed:
            editor.accept_event()
            if not editor.text.strip_edges().is_empty():
                send_message()
        elif ev.keycode==KEY_ESCAPE:
            editor.accept_event()
            editor.release_focus()

func send_message():
    var msg=editor.text.strip_edges()
    if not msg:
        if can_retry():
            client.retry_dm()
            return
        editor.grab_focus()
        return
    if not host.state:
        if host.dialogs.kind=="join":
            host.dialogs.connect_address(msg)
        return
    submit(msg,true)

func submit(msg:String,from_editor=false,ticket=""):
    if msg.length()>1500 or client.sending or client.unconfirmed:
        host.toast("一次最多 1500 字。" if msg.length()>1500 else "正在核对上一次提交。")
        return
    previous_text=editor.text if from_editor else null
    if ticket:
        client.roll_check(ticket)
    else:
        client.declare(msg)

func accepted(_receipt):
    if previous_text!=null and previous_text==editor.text:
        clear_editor()
        editor.release_focus()
    previous_text=null
    follow()
