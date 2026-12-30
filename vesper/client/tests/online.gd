extends SceneTree
## Exercise the actual Godot boot, HTTP transport, controls and server-side effects.
const MainScene=preload("res://main.tscn")
var game
var ui
var net
var failed=false

func _initialize():
    call_deferred("run")

func check(ok,description):
    if not ok:
        failed=true
        push_error("online test failed · "+description)
        quit(1)
    else:
        print("ok · ",description)

func until(test,desc,limit=8000):
    var end=Time.get_ticks_msec()+limit
    while not test.call() and Time.get_ticks_msec()<end:
        await create_timer(.033).timeout
    check(test.call(),desc)

func button_under(node,caption):
    if node is Button and node.text==caption:
        return node
    for child in node.get_children():
        var hit=button_under(child,caption)
        if hit:
            return hit

func press(node,caption):
    var b=button_under(node,caption)
    check(b!=null,"button "+caption)
    if b:
        b.pressed.emit()

func mouse(pt,down):
    var e=InputEventMouseButton.new()
    e.ctrl_pressed=Input.is_key_pressed(KEY_CTRL)
    e.shift_pressed=Input.is_key_pressed(KEY_SHIFT)
    e.position=pt
    e.global_position=pt
    e.button_index=MOUSE_BUTTON_LEFT
    e.pressed=down
    root.push_input(e,true)

func click(pt):
    mouse(pt,true)
    mouse(pt,false)

func hold_modifier(key,down):
    var e=InputEventKey.new()
    e.keycode=key
    e.physical_keycode=key
    e.pressed=down
    e.ctrl_pressed=down if key==KEY_CTRL else Input.is_key_pressed(KEY_CTRL)
    e.shift_pressed=down if key==KEY_SHIFT else Input.is_key_pressed(KEY_SHIFT)
    Input.parse_input_event(e)
    Input.flush_buffered_events()
    check(Input.is_key_pressed(key)==down,OS.get_keycode_string(key)+(" down" if down else " up"))

func editors(node):
    var n=1 if node is TextEdit or node is LineEdit else 0
    for c in node.get_children():
        n+=editors(c)
    return n

func enter(shift=false):
    for down in [true,false]:
        var e=InputEventKey.new()
        e.keycode=KEY_ENTER
        e.shift_pressed=shift
        e.pressed=down
        root.push_input(e,true)

func finish(label,by_key=false):
    var before=ui.state.rev
    var words=ui.dock.editor.text.strip_edges()
    check(not words.is_empty(),label+" draft exists")
    if by_key:
        ui.dock.editor.grab_focus()
        enter()
    else:
        click(ui.dock.send_btn.get_global_rect().get_center())
    await until(func():return not net.sending and ui.state.rev>before and not ui.state.waiting,label+" DM replied")
    check(ui.dock.editor.text.is_empty(),label+" receipt clears sent draft")
    check(ui.state.dialogue[-2].text==words and ui.state.dialogue[-2].speaker=="player" and ui.state.dialogue[-1].speaker=="dm",label+" player and DM only")

func run():
    game=MainScene.instantiate()
    root.add_child(game)
    ui=game.ui
    net=game.client
    net.failed.connect(func(msg): print("REQUEST: ",msg))
    await until(func():return net.online and not ui.state.is_empty(),"joined")
    if failed:
        return
    check(ui.state.me.id=="p1" and ui.state.party.size()==2,"two local seats")
    check(ui.state.room.id=="bedroom","correct vignette")
    var scene=game.world
    var editor=ui.dock.editor
    var anchor=editor.get_global_rect()
    check(editors(ui)==1,"only one editor")
    var dialogue_size=ui.state.dialogue.size()
    # Feed the real muted recorder a tone on the dummy device, never an actual microphone.
    var sample=AudioStreamWAV.new()
    sample.mix_rate=16000
    sample.format=AudioStreamWAV.FORMAT_16_BITS
    var signal_data=PackedByteArray()
    signal_data.resize(32000)
    for i in 16000:
        signal_data.encode_s16(i*2,int(4000*sin(i*0.18)))
    sample.data=signal_data
    var buses=AudioServer.bus_count
    for i in 2:
        ui.dock.source.select(i)
        ui.dock.voice.start("test",sample)
        await create_timer(.55).timeout
        ui.dock.voice.finish("test",false)
        await until(func():return not ui.dock.voice.active,"dictation finished")
    check(editor.text=="我听一听。\n我只是在试试。" and ui.state.dialogue.size()==dialogue_size,"both sources draft, no DM turn")
    ui.dock.voice.start("test",sample)
    ui.dock.voice.cancel()
    check(AudioServer.bus_count==buses and not ui.dock.voice.active,"release recording on cancel")
    ui.dock.clear_editor()
    editor.text="我原地等一等。"
    check(ui.dock.agents.visible,"owner's agents button shown")
    ui.dock.agents.pressed.emit()
    var desk=ui.dialogs.body.get_child(0)
    await until(func():return desk.detail and "隐藏的调用原文 <raw>" in desk.output.text,"read raw trace")
    await until(func():return "进行中的原始输出" in desk.output.text,"only owner sees live agent output")
    check(desk.choices.dm.selected==3 and desk.choices.route.selected==0,"host effort shown")
    desk.toggle()
    check(JSON.parse_string(desk.output.text).events[0].kind=="turn/start","raw record is JSON")
    desk.choices.dm.item_selected.emit(0)
    await until(func():return desk.levels.dm=="low" and desk.choices.dm.selected==0,"switch DM effort")
    desk.refresh() # Exercise a response arriving after the panel is gone.
    ui.dialogs.close()
    check(editor.text=="我原地等一等。" and ui.state.dialogue.size()==dialogue_size,"effort keeps draft and journal")
    ui.dock.send_message()
    await until(func():return ui.state.handoff and not net.sending,"interruption received")
    check(ui.dock.banner.text=="主持中断" and "超时" in ui.dock.count.text and "点重试继续" in ui.dock.count.text,"show cause and action without a chat entry")
    check(ui.dock.send_btn.text=="重试" and editor.text.is_empty(),"retry uses the same button")
    editor.grab_focus()
    enter()
    check(not net.sending,"empty Enter does not accidentally retry")
    ui.dock.prefill("还没想好。")
    check(ui.dock.send_btn.text=="发送" and editor.text=="还没想好。","new draft can still be sent")
    ui.dock.clear_editor()
    click(ui.dock.send_btn.get_global_rect().get_center())
    editor.insert_text_at_caret("下一条草稿。")
    await until(func():return is_instance_valid(ui.dock.live_body) and ui.dock.live_body.text=="床帐","first stream fragment")
    await until(func():return is_instance_valid(ui.dock.live_body) and ui.dock.live_body.text=="床帐纹丝","next stream fragment")
    check(ui.state.dialogue.size()==dialogue_size+1,"no draft in journal")
    await until(func():return not net.sending and not ui.state.waiting,"button resumes original request")
    check(not ui.dock.live_row,"preview replaced on commit")
    check(ui.state.dialogue.size()==dialogue_size+2 and ui.state.dialogue[-1].text=="床帐纹丝不动。","retry does not duplicate player text")
    check(ui.dock.send_btn.text=="发送" and editor.text=="下一条草稿。","retry keeps unsent edits")
    ui.dock.clear_editor()
    editor.release_focus()
    var rev=ui.state.rev
    var pt=scene.cam.unproject_position(scene.house.at([4,3]))
    click(pt)
    await process_frame
    check(ui.state.rev==rev and not net.sending and "第 5 列第 4 行" in editor.text,"floor click only types")
    var movement=editor.text
    var roll="岚舟投掷 1d20。"
    hold_modifier(KEY_SHIFT,true)
    click(ui.rail.icons.roll.get_global_rect().get_center())
    click(pt)
    check(editor.text==movement+"\n"+roll+"\n"+movement,"Shift appends consecutive button and floor actions")
    hold_modifier(KEY_CTRL,true)
    click(pt)
    hold_modifier(KEY_CTRL,false)
    hold_modifier(KEY_SHIFT,false)
    check(editor.get_line_count()==4 and not net.sending and ui.state.rev==rev,"Shift prevents accidental Ctrl send")
    editor.undo()
    check(editor.text==movement+"\n"+roll+"\n"+movement,"undo removes only the last appended action")
    click(pt)
    check(editor.text==movement,"ordinary click still replaces unedited action drafts")
    editor.text="这段话暂时不发。\n"
    editor.select(0,0,0,2)
    hold_modifier(KEY_SHIFT,true)
    click(pt)
    hold_modifier(KEY_SHIFT,false)
    var saved_draft="这段话暂时不发。\n"+movement
    check(editor.text==saved_draft,"append preserves edits and an existing line break")
    click(pt)
    check(editor.text==saved_draft+"\n"+movement,"ordinary click still protects hand-written text")
    editor.undo()
    hold_modifier(KEY_CTRL,true)
    click(pt)
    hold_modifier(KEY_CTRL,false)
    check(net.sending and net.unconfirmed.get("text","")==movement,"Ctrl click sends the exact movement template")
    await until(func():return not net.sending and ui.state.rev>rev and not ui.state.waiting,"Ctrl move DM replied")
    check(editor.text==saved_draft and ui.state.dialogue[-2].text==movement,"Ctrl preserves draft and sends only the action")
    ui.dock.clear_editor()
    check(ui.state.me.at==[4.,3.],"walk only after send")
    await create_timer(.5).timeout
    var obj=scene.nodes.wardrobe
    var projected=scene.cam.unproject_position(obj.position+Vector3.UP*.98)
    click(projected)
    await process_frame
    check(ui.selected=="wardrobe","click wardrobe in 3D")
    ui.action("approach","wardrobe")
    var approach=editor.text
    hold_modifier(KEY_SHIFT,true)
    press(ui.context,"打开")
    hold_modifier(KEY_SHIFT,false)
    check(editor.text.begins_with(approach+"\n") and "打开木衣柜" in editor.text and not ui.entity("wardrobe").open,"combined draft stays editable until sent")
    editor.insert_text_at_caret("我会小心一点。")
    await finish("combined actions sent as one declaration")
    check(ui.entity("wardrobe").open,"opened and synced")
    ui.deselect()
    ui.rail.icons.bag.pressed.emit()
    check(ui.dialogs.kind=="bag" and editor.get_global_rect()==anchor and editors(ui)==1,"open inventory with fixed editor")
    ui.dialogs.bag_select("elder")
    press(ui.dialogs.info,"近看")
    check(ui.dialogs.kind=="detail" and scene.focus=="elder" and editor.is_visible_in_tree() and editor.get_global_rect()==anchor,"inspect stored portrait, same editor")
    ui.dialogs.close()
    ui.rail.icons.roll.pressed.emit()
    check("1d20" in editor.text and not ui.dialogs.kind,"roll also a draft")
    editor.text="岚舟投掷 2d6+2。"
    await finish("edited roll",true)
    check(ui.state.events.any(func(e):return e.has("dice") and e.dice.expr=="2d6+2"),"dice obey edited text")
    editor.grab_focus()
    editor.insert_text_at_caret("我想试着翻个跟头。")
    enter(true)
    check(not net.sending and editor.get_line_count()==2,"shift-enter only adds newline")
    editor.insert_text_at_caret("在地毯上。")
    await finish("free speech",true)
    check(ui.state.ticket.get("kind")=="check","host offered check")
    var ticket_id=ui.state.ticket.id
    var confirm=button_under(ui.rail.ticket,"确认投骰")
    check(confirm!=null,"DM check has instant confirmation")
    if failed:
        return
    editor.text="留着等会儿说。"
    dialogue_size=ui.state.dialogue.size()
    click(confirm.get_global_rect().get_center())
    check(net.sending and net.unconfirmed.get("ticket")==ticket_id and not net.unconfirmed.has("text"),"one click sends only the check ticket")
    await until(func():return not net.sending and not ui.state.ticket and not ui.state.waiting,"check and DM narration finished")
    check(ui.state.dialogue.size()==dialogue_size+2 and ui.state.dialogue[-1].speaker=="dm" and "失败" in ui.state.dialogue[-1].text,"one confirmation, one narrated result")
    check(editor.text=="留着等会儿说。" and not "留着等会儿说" in JSON.stringify(ui.state.dialogue),"confirmation preserves the draft")
    check(ui.state.events.any(func(e):return e.has("dice") and e.dice.expr=="1d20+1" and int(e.dice.total)==12),"server check dice reach the client")
    editor.text="这一句还没发。"
    ui.switch_dialog()
    ui.change_seat(1)
    await until(func():return ui.state and ui.state.me.id=="p2","seat handoff")
    check(ui.entity("wardrobe").open,"shared room")
    check(editor.text.is_empty() and "这一句" not in JSON.stringify(ui.state),"no leaked draft")
    check("翻个跟头" not in JSON.stringify(ui.state.dialogue),"same room does not expose private declarations")
    check("请投体操" not in JSON.stringify(ui.state.dialogue),"private ruling stays private")
    ui.action("open","bedroom_nursery")
    await finish("open door")
    check(ui.state.ticket.get("label")=="先攻","initiative requested")
    click(button_under(ui.rail.ticket,"确认投骰").get_global_rect().get_center())
    await until(func():return not net.sending and not ui.state.ticket and not ui.state.waiting,"second seat initiative")
    check(not ui.state.active,"DM has not marked a turn yet")
    ui.change_seat(0)
    await until(func():return ui.state and ui.state.ticket.get("label")=="先攻","first seat has own ticket")
    check(editor.text=="这一句还没发。","own draft preserved")
    editor.text=""
    click(button_under(ui.rail.ticket,"确认投骰").get_global_rect().get_center())
    await until(func():return not net.sending and not ui.state.ticket and not ui.state.waiting,"first seat initiative")
    check(ui.state.active=="p1","player turn")
    rev=ui.state.rev
    ui.rail.icons.attack.pressed.emit()
    check(ui.target_mode=="attack" and not editor.text,"melee awaits a target")
    var ghost=scene.nodes.shade
    click(scene.cam.unproject_position(ghost.position+Vector3.UP*.95))
    await process_frame
    check(editor.text=="岚舟用战锤近战攻击苍白的女子。" and not ui.dialogs.kind,"actual target click drafts named weapon and target")
    check(not net.sending and ui.state.rev==rev and ui.state.me.turn.action,"never attacked prematurely")
    editor.text="岚舟用战锤佯攻，先不动手。"
    await finish("feint",true)
    check(ui.state.me.turn.action and "她盯着战锤" in ui.state.dialogue[-1].text,"edited intent supersedes suggested attack")
    ui.rail.icons.flame.pressed.emit()
    ui.choose_target("shade")
    check("圣火术" in editor.text,"spell only prepares text")
    var spell=editor.text
    ui.dock.clear_editor()
    editor.release_focus()
    hold_modifier(KEY_SHIFT,true)
    click(ui.rail.icons.roll.get_global_rect().get_center())
    hold_modifier(KEY_SHIFT,false)
    check(editor.text==roll,"first Shift click has no leading newline")
    ui.rail.icons.flame.pressed.emit()
    hold_modifier(KEY_SHIFT,true)
    click(scene.cam.unproject_position(ghost.position+Vector3.UP*.95))
    hold_modifier(KEY_SHIFT,false)
    check(editor.text==roll+"\n"+spell and not net.sending,"Shift on final target appends a complete spell")
    ui.dock.clear_editor()
    editor.release_focus()
    rev=ui.state.rev
    hold_modifier(KEY_CTRL,true)
    ui.rail.icons.flame.pressed.emit()
    check(not net.sending and not editor.text and ui.target_mode=="flame","Ctrl waits for spell target")
    click(scene.cam.unproject_position(ghost.position+Vector3.UP*.95))
    hold_modifier(KEY_CTRL,false)
    check(net.sending and net.unconfirmed.get("text","")==spell,"Ctrl target sends named spell")
    await until(func():return not net.sending and ui.state.rev>rev and not ui.state.waiting,"Ctrl spell DM replied")
    check(not ui.state.me.turn.get("action",true),"sacred flame")
    ui.rail.icons.end.pressed.emit()
    check(ui.state.active=="p1","ending a turn also needs send")
    var end_turn=editor.text
    ui.dock.clear_editor()
    editor.release_focus()
    rev=ui.state.rev
    hold_modifier(KEY_CTRL,true)
    click(ui.rail.icons.end.get_global_rect().get_center())
    hold_modifier(KEY_CTRL,false)
    check(net.sending and net.unconfirmed.get("text","")==end_turn,"Ctrl toolbar button sends the normal wording")
    await until(func():return not net.sending and ui.state.rev>rev and not ui.state.waiting,"end turn DM replied")
    check(ui.state.active=="p2","round handoff")
    ui.show_journal()
    await until(func():return ui.dialogs.journal_rows.size()>0,"journal received")
    check(ui.dialogs.journal_rows==ui.state.dialogue and editors(ui)==1 and editor.get_global_rect()==anchor,"same two-voice journal and fixed input")
    ui.dialogs.close()
    await create_timer(.2).timeout
    print("ONLINE TEST PASSED")
    quit(0 if not failed else 1)
